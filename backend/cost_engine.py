"""
Cost estimate from RSMeans 2026 CSV (user-provided) and regional multipliers.
Formula: (waste_adjusted × material_per_sq) + (waste_adjusted × labor_per_sq × regional_mult × complexity).
"""
import csv
import logging
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# Paths relative to project root (backend's parent)
PROJECT_ROOT = Path(__file__).resolve().parent.parent
RSMEANS_PATH = PROJECT_ROOT / "data" / "rsmeans_2026.csv"
REGIONAL_PATH = PROJECT_ROOT / "data" / "regional_multipliers.csv"

# Expected CSV columns (user's file may use different names; we try common ones)
RSMEANS_MATERIAL_COL = "material_type"
RSMEANS_RATE_COL = "rate_per_square"
RSMEANS_LABOR_COL = "labor_per_square"
REGION_ZIP_COL = "zip_prefix"
REGION_MULT_COL = "multiplier"

_default_rates = {
    "asphalt": {"material": 128.0, "labor": 185.0},
    "metal": {"material": 365.0, "labor": 185.0},
}

_rsmeans_loaded: dict[str, dict[str, float]] | None = None
_regional_loaded: dict[str, float] | None = None


def _load_rsmeans() -> dict[str, dict[str, float]]:
    """Load material_type -> { material_per_sq, labor_per_sq } from CSV. Fallback to defaults if missing."""
    global _rsmeans_loaded
    if _rsmeans_loaded is not None:
        return _rsmeans_loaded
    out: dict[str, dict[str, float]] = {}
    if not RSMEANS_PATH.exists():
        logger.warning("rsmeans_2026.csv not found; using built-in default rates (RSMeans 2026 style).")
        _rsmeans_loaded = _default_rates.copy()
        return _rsmeans_loaded
    try:
        with open(RSMEANS_PATH, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if not reader.fieldnames:
                _rsmeans_loaded = _default_rates.copy()
                return _rsmeans_loaded
            # Normalize column names (case-insensitive)
            fieldmap = {k.strip().lower(): k for k in reader.fieldnames}
            mat_col = fieldmap.get("material_type") or fieldmap.get("material") or next((reader.fieldnames[0],))
            rate_col = fieldmap.get("rate_per_square") or fieldmap.get("material_rate") or fieldmap.get("rate")
            labor_col = fieldmap.get("labor_per_square") or fieldmap.get("labor_rate") or fieldmap.get("labor")
            for row in reader:
                mat = (row.get(mat_col) or "").strip().lower() or "asphalt"
                try:
                    rate = float(row.get(rate_col) or row.get("rate_per_square") or 128)
                except (TypeError, ValueError):
                    rate = 128.0
                try:
                    labor = float(row.get(labor_col) or row.get("labor_per_square") or 185)
                except (TypeError, ValueError):
                    labor = 185.0
                out[mat] = {"material": rate, "labor": labor}
        if not out:
            out = _default_rates.copy()
    except Exception as e:
        logger.warning("Failed to load rsmeans_2026.csv: %s; using defaults.", e)
        out = _default_rates.copy()
    _rsmeans_loaded = out
    return _rsmeans_loaded


def _load_regional() -> dict[str, float]:
    """Load zip_prefix (first 2 digits or full 5) -> multiplier."""
    global _regional_loaded
    if _regional_loaded is not None:
        return _regional_loaded
    out: dict[str, float] = {"default": 1.0}
    if not REGIONAL_PATH.exists():
        _regional_loaded = out
        return _regional_loaded
    try:
        with open(REGIONAL_PATH, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                zip_pre = (row.get("zip_prefix") or "").strip()
                try:
                    mult = float(row.get("multiplier") or row.get("mult") or 1.0)
                except (TypeError, ValueError):
                    mult = 1.0
                if zip_pre:
                    out[zip_pre] = mult
    except Exception as e:
        logger.warning("Failed to load regional_multipliers.csv: %s", e)
    _regional_loaded = out
    return _regional_loaded


def get_regional_multiplier(zip_code: str) -> float:
    """Return multiplier for ZIP (try 2-digit prefix, then 3, then default)."""
    regional = _load_regional()
    zip_clean = "".join(c for c in zip_code if c.isdigit())[:5]
    if not zip_clean:
        return regional.get("default", 1.0)
    for prefix_len in (2, 3, 5):
        pre = zip_clean[:prefix_len]
        if pre in regional:
            return regional[pre]
    return regional.get("default", 1.0)


def estimate_cost(
    waste_adjusted_squares: float,
    material_type: str,
    zip_code: str,
    complexity: float = 1.0,
) -> dict[str, Any]:
    """
    Total cost = (waste_adjusted × material_per_sq) + (waste_adjusted × labor_per_sq × regional_mult × complexity).
    Returns dict with cost breakdown and total; suitable for PDF table.
    """
    rates = _load_rsmeans()
    mat_rates = rates.get(material_type.strip().lower()) or rates.get("asphalt", _default_rates["asphalt"])
    material_per_sq = mat_rates["material"]
    labor_per_sq = mat_rates["labor"]
    regional_mult = get_regional_multiplier(zip_code)

    material_total = waste_adjusted_squares * material_per_sq
    labor_total = waste_adjusted_squares * labor_per_sq * regional_mult * complexity

    total = material_total + labor_total
    rows = [
        ("Material (RSMeans 2026)", f"${material_total:,.2f}"),
        ("Labor (regional adj.)", f"${labor_total:,.2f}"),
    ]
    return {
        "material_total": material_total,
        "labor_total": labor_total,
        "total": total,
        "cost_rows": rows,
        "waste_adjusted_squares": waste_adjusted_squares,
        "material_type": material_type,
        "regional_multiplier": regional_mult,
        "complexity": complexity,
    }
