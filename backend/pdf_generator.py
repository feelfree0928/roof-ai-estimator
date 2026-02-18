"""
Generate PDF report: WeasyPrint (HTML/CSS) when system libs available;
otherwise ReportLab fallback (no Cairo/Pango, works on Windows).
"""
import io
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = PROJECT_ROOT / "templates" / "report_template.html"

# Max width/height for embedded images in PDF (points; ~1/72 inch)
_IMG_MAX = 280


class WeasyPrintNotAvailable(Exception):
    """Raised when WeasyPrint cannot load (missing system libs e.g. on Windows)."""


def _import_weasyprint():
    """Import WeasyPrint; return (HTML, FontConfiguration). Raise WeasyPrintNotAvailable if system libs are missing."""
    try:
        from weasyprint import HTML
        from weasyprint.text.fonts import FontConfiguration
        return HTML, FontConfiguration
    except (ImportError, OSError) as e:
        raise WeasyPrintNotAvailable(
            "PDF generation requires WeasyPrint system libraries (Cairo, Pango, GObject). "
            "On Windows, run with Docker, or install GTK3 runtime. "
            "See: https://doc.courtbouillon.org/weasyprint/stable/first_steps.html"
        ) from e


def _load_template() -> str:
    with open(TEMPLATE_PATH, encoding="utf-8") as f:
        return f.read()


def _cost_rows_html(cost_rows: list[tuple[str, str]]) -> str:
    return "\n".join(
        f"<tr><td>{label}</td><td>{amount}</td></tr>" for label, amount in cost_rows
    )


def _escape(s: str) -> str:
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _fmt_sqft(val: Any) -> str:
    """Format square footage for display; never return empty for numeric values."""
    if val is None:
        return "—"
    try:
        return f"{float(val):,.1f}"
    except (TypeError, ValueError):
        return str(val) if val != "" else "—"


def _fmt_squares(val: Any) -> str:
    """Format squares for display."""
    if val is None:
        return "—"
    try:
        return f"{float(val):,.2f}"
    except (TypeError, ValueError):
        return str(val) if val != "" else "—"


def _generate_pdf_reportlab(
    address: str,
    original_image_bytes: bytes,
    overlay_image_bytes: bytes,
    area_result: dict[str, Any],
    cost_result: dict[str, Any],
) -> bytes:
    """Build the same report using ReportLab (no system libs). Used when WeasyPrint is not available."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table

    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter,
        rightMargin=50, leftMargin=50, topMargin=50, bottomMargin=50,
    )
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph("RoofScope AI Analysis Report", styles["Title"]))
    story.append(Spacer(1, 12))
    story.append(Paragraph(f"<b>Address:</b> {_escape(address)}", styles["Normal"]))
    story.append(Paragraph(
        f"<b>Generated:</b> {datetime.now(tz=timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}",
        styles["Normal"],
    ))
    actual_sq_ft_top = _fmt_sqft(area_result.get("actual_sq_ft"))
    actual_squares_top = _fmt_squares(area_result.get("actual_squares"))
    waste_sq_ft_top = _fmt_sqft(area_result.get("waste_adjusted_sq_ft"))
    story.append(Paragraph(
        f"<b>Estimated roof area:</b> {actual_sq_ft_top} sq ft ({actual_squares_top} squares). With 10% waste: {waste_sq_ft_top} sq ft.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 16))

    story.append(Paragraph("Imagery", styles["Heading2"]))
    # Scale images so longest side is _IMG_MAX points; keep aspect ratio
    from PIL import Image as PILImage
    orig_pil = PILImage.open(io.BytesIO(original_image_bytes))
    ov_pil = PILImage.open(io.BytesIO(overlay_image_bytes))
    w1, h1 = orig_pil.size
    w2, h2 = ov_pil.size
    scale = _IMG_MAX / max(w1, h1, w2, h2)
    iw1, ih1 = w1 * scale, h1 * scale
    iw2, ih2 = w2 * scale, h2 * scale
    img1 = RLImage(io.BytesIO(original_image_bytes), width=iw1, height=ih1)
    img2 = RLImage(io.BytesIO(overlay_image_bytes), width=iw2, height=ih2)
    story.append(Table([[img1, img2]], colWidths=[iw1, iw2]))
    story.append(Paragraph("Left: Satellite (Mapbox). Right: Structure overlay.", styles["Normal"]))
    story.append(Spacer(1, 16))

    story.append(Paragraph("Area calculation", styles["Heading2"]))
    area_data = [
        ["Metric", "Value"],
        ["Ground resolution", f"{area_result.get('ground_resolution_m', '')} m/px"],
        ["Roof (building) pixels", str(area_result.get("roof_pixels", ""))],
        ["Pitch", str(area_result.get("pitch_ratio", ""))],
        ["Flat area (sq ft)", _fmt_sqft(area_result.get("flat_sq_ft"))],
        ["Pitch-adjusted (sq ft)", _fmt_sqft(area_result.get("actual_sq_ft"))],
        ["Waste-adjusted (sq ft)", _fmt_sqft(area_result.get("waste_adjusted_sq_ft"))],
        ["Flat area (squares)", _fmt_squares(area_result.get("flat_squares"))],
        ["Pitch-adjusted (squares)", _fmt_squares(area_result.get("actual_squares"))],
        ["Waste-adjusted (squares)", _fmt_squares(area_result.get("waste_adjusted_squares"))],
    ]
    t_area = Table(area_data, colWidths=[200, 120])
    t_area.setStyle([("BACKGROUND", (0, 0), (-1, 0), colors.lightblue)])
    story.append(t_area)
    actual_sq_ft = _fmt_sqft(area_result.get("actual_sq_ft"))
    actual_squares = _fmt_squares(area_result.get("actual_squares"))
    waste_sq_ft = _fmt_sqft(area_result.get("waste_adjusted_sq_ft"))
    story.append(Paragraph(
        f"<b>Estimated roof area:</b> {actual_sq_ft} sq ft ({actual_squares} squares). With 10% waste: {waste_sq_ft} sq ft.",
        styles["Normal"],
    ))
    story.append(Spacer(1, 16))

    story.append(Paragraph("Cost estimate (RSMeans 2026; regional multipliers)", styles["Heading2"]))
    cost_rows = cost_result.get("cost_rows") or []
    cost_data = [["Item", "Amount"]] + list(cost_rows)
    cost_data.append(["<b>Total estimate</b>", f"${cost_result.get('total', 0):,.2f}"])
    t_cost = Table(cost_data, colWidths=[200, 120])
    t_cost.setStyle([("BACKGROUND", (0, 0), (-1, 0), colors.lightblue)])
    story.append(t_cost)
    story.append(Spacer(1, 16))

    story.append(Paragraph(
        "<b>AI estimate for planning only. On-site inspection required for final quote.</b>",
        styles["Normal"],
    ))
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "Imagery © Mapbox. Analysis performed per Mapbox TOS Section 4.2",
        styles["Normal"],
    ))

    doc.build(story)
    return buf.getvalue()


def generate_report_pdf(
    address: str,
    original_image_bytes: bytes,
    overlay_image_bytes: bytes,
    area_result: dict[str, Any],
    cost_result: dict[str, Any],
) -> bytes:
    """
    Generate PDF: try WeasyPrint first; on Windows (no Cairo/Pango) use ReportLab fallback.
    """
    try:
        HTML, FontConfiguration = _import_weasyprint()
    except WeasyPrintNotAvailable:
        return _generate_pdf_reportlab(
            address, original_image_bytes, overlay_image_bytes, area_result, cost_result,
        )

    import base64
    template = _load_template()
    original_b64 = base64.b64encode(original_image_bytes).decode("ascii")
    overlay_b64 = base64.b64encode(overlay_image_bytes).decode("ascii")
    cost_rows = cost_result.get("cost_rows") or []
    total = cost_result.get("total", 0)

    html_content = template.replace("{{ address }}", _escape(address))
    html_content = html_content.replace(
        "{{ generated_at }}",
        datetime.now(tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
    )
    html_content = html_content.replace("{{ original_image_b64 }}", original_b64)
    html_content = html_content.replace("{{ overlay_image_b64 }}", overlay_b64)
    html_content = html_content.replace(
        "{{ ground_resolution_m }}",
        str(area_result.get("ground_resolution_m", "")),
    )
    html_content = html_content.replace(
        "{{ roof_pixels }}", str(area_result.get("roof_pixels", ""))
    )
    html_content = html_content.replace(
        "{{ pitch }}", str(area_result.get("pitch_ratio", ""))
    )
    html_content = html_content.replace(
        "{{ flat_sq_ft }}", _fmt_sqft(area_result.get("flat_sq_ft"))
    )
    html_content = html_content.replace(
        "{{ actual_sq_ft }}", _fmt_sqft(area_result.get("actual_sq_ft"))
    )
    html_content = html_content.replace(
        "{{ waste_adjusted_sq_ft }}",
        _fmt_sqft(area_result.get("waste_adjusted_sq_ft")),
    )
    html_content = html_content.replace(
        "{{ flat_squares }}", _fmt_squares(area_result.get("flat_squares"))
    )
    html_content = html_content.replace(
        "{{ actual_squares }}", _fmt_squares(area_result.get("actual_squares"))
    )
    html_content = html_content.replace(
        "{{ waste_adjusted_squares }}",
        _fmt_squares(area_result.get("waste_adjusted_squares")),
    )
    html_content = html_content.replace(
        "{{ cost_rows }}", _cost_rows_html(cost_rows)
    )
    html_content = html_content.replace(
        "{{ total_cost }}", f"${total:,.2f}"
    )

    font_config = FontConfiguration()
    html_doc = HTML(string=html_content, base_url=str(TEMPLATE_PATH.parent))
    return html_doc.write_pdf(font_config=font_config)
