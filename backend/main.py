"""
FastAPI app: geocode -> fetch image -> AI segment -> area -> cost -> PDF.
Report generation runs in a thread pool so the server stays responsive during long runs.
"""
import asyncio
import os
import time
from pathlib import Path

from dotenv import load_dotenv

# Load .env from project root so MAPBOX_ACCESS_TOKEN is set when running uvicorn directly
_project_root = Path(__file__).resolve().parent.parent
load_dotenv(_project_root / ".env")

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from backend import mapbox_client, ai_engine, calculator, cost_engine, pdf_generator
from backend.pdf_generator import WeasyPrintNotAvailable

app = FastAPI(title="RoofScope AI Estimator")

_frontend = Path(__file__).resolve().parent.parent / "frontend"
if _frontend.exists():
    app.mount("/static", StaticFiles(directory=str(_frontend)), name="static")

CACHE_DIR = Path(__file__).resolve().parent / "cache"
PDF_CACHE_TTL_SEC = 72 * 60 * 60  # 72 hours


def _get_mapbox_token() -> str:
    token = os.environ.get("MAPBOX_ACCESS_TOKEN", "").strip()
    if not token:
        raise HTTPException(
            status_code=503,
            detail="Mapbox token not configured. Set MAPBOX_ACCESS_TOKEN in .env.",
        )
    return token


def _purge_old_pdfs() -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    now = time.time()
    for f in CACHE_DIR.glob("report_*.pdf"):
        try:
            if now - f.stat().st_mtime > PDF_CACHE_TTL_SEC:
                f.unlink()
        except OSError:
            pass


class GenerateReportRequest(BaseModel):
    address: str
    pitch: str
    zip_code: str
    material_type: str = "asphalt"
    complexity: float = 1.0


class _ReportError(Exception):
    """Carries HTTP status and detail for errors raised from the sync report worker."""
    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


def _generate_report_sync(req: GenerateReportRequest, token: str) -> bytes:
    """Run the full pipeline (blocking). Returns PDF bytes or raises _ReportError/ValueError."""
    _purge_old_pdfs()
    try:
        lng, lat = mapbox_client.geocode(req.address, token)
    except ValueError as e:
        raise _ReportError(400, str(e))

    try:
        image_bytes, ground_res_m = mapbox_client.fetch_static_image(lng, lat, token)
    except ValueError as e:
        raise _ReportError(400, str(e))

    try:
        roof_pixels, overlay_bytes = ai_engine.segment_building(image_bytes)
    except ValueError as e:
        raise _ReportError(400, str(e))

    area_result = calculator.calculate_roof_area(
        roof_pixels=roof_pixels,
        ground_res_m=ground_res_m,
        pitch_ratio=req.pitch,
    )

    waste_squares = area_result["waste_adjusted_squares"]
    cost_result = cost_engine.estimate_cost(
        waste_adjusted_squares=waste_squares,
        material_type=req.material_type,
        zip_code=req.zip_code,
        complexity=req.complexity,
    )

    try:
        pdf_bytes = pdf_generator.generate_report_pdf(
            address=req.address,
            original_image_bytes=image_bytes,
            overlay_image_bytes=overlay_bytes,
            area_result=area_result,
            cost_result=cost_result,
        )
    except WeasyPrintNotAvailable as e:
        raise _ReportError(503, str(e)) from e

    return pdf_bytes


@app.get("/health")
async def health():
    """Health check for load balancers or scripts."""
    return {"status": "ok"}


@app.get("/")
async def root():
    index = Path(__file__).resolve().parent.parent / "frontend" / "index.html"
    if index.exists():
        return FileResponse(index)
    return {"message": "RoofScope API. Use POST /generate-report or add frontend."}


@app.post("/generate-report", response_class=Response)
async def generate_report(request: Request):
    """Geocode -> fetch image -> segment -> area -> cost -> PDF. Accepts JSON or form."""
    ct = (request.headers.get("content-type") or "").lower()
    if "application/x-www-form-urlencoded" in ct or "multipart/form-data" in ct:
        form = await request.form()
        try:
            complexity_val = float(form.get("complexity") or 1.0)
        except (TypeError, ValueError):
            complexity_val = 1.0
        req = GenerateReportRequest(
            address=(form.get("address") or "").strip(),
            pitch=(form.get("pitch") or "6:12").strip(),
            zip_code=(form.get("zip_code") or "").strip(),
            material_type=(form.get("material_type") or "asphalt").strip(),
            complexity=complexity_val,
        )
    else:
        try:
            body = await request.json()
        except Exception:
            raise HTTPException(status_code=400, detail="Send JSON or form data.")
        req = GenerateReportRequest(**body)

    token = _get_mapbox_token()
    try:
        pdf_bytes = await asyncio.to_thread(_generate_report_sync, req, token)
    except _ReportError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": "attachment; filename=roofscope_report.pdf",
        },
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
