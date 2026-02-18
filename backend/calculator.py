"""
Roof area calculation from roof pixel count and ground resolution.
Pitch multipliers and 10% waste factor; outputs in squares (100 sq ft).
"""
from typing import Any

# Pitch ratio -> multiplier for sloped surface area (typical roofing)
PITCH_MULTIPLIERS = {
    "3:12": 1.03,
    "4:12": 1.06,
    "5:12": 1.08,
    "6:12": 1.12,
    "7:12": 1.16,
    "8:12": 1.20,
    "9:12": 1.25,
    "10:12": 1.30,
    "12:12": 1.41,
}
SQFT_PER_SQ_M = 10.764
WASTE_FACTOR = 1.10


def calculate_roof_area(
    roof_pixels: int,
    ground_res_m: float,
    pitch_ratio: str,
) -> dict[str, Any]:
    """
    flat_sq_m = roof_pixels * ground_res_m^2
    actual_sq_ft = flat_sq_m * 10.764 * pitch_mult
    flat_squares = flat_sq_m * 0.10764 (m² to squares)
    actual_squares = actual_sq_ft / 100
    waste_adjusted_squares = (actual_sq_ft * 1.10) / 100
    """
    pitch_mult = PITCH_MULTIPLIERS.get(pitch_ratio, 1.12)
    flat_sq_m = roof_pixels * (ground_res_m ** 2)
    flat_sq_ft = flat_sq_m * SQFT_PER_SQ_M
    actual_sq_ft = flat_sq_ft * pitch_mult
    waste_adjusted_sq_ft = actual_sq_ft * WASTE_FACTOR
    return {
        "ground_resolution_m": round(ground_res_m, 4),
        "roof_pixels": roof_pixels,
        "pitch_ratio": pitch_ratio,
        "flat_sq_ft": round(flat_sq_ft, 1),
        "actual_sq_ft": round(actual_sq_ft, 1),
        "waste_adjusted_sq_ft": round(waste_adjusted_sq_ft, 1),
        "flat_squares": round(flat_sq_m * 0.10764, 2),
        "actual_squares": round(actual_sq_ft / 100, 2),
        "waste_adjusted_squares": round(waste_adjusted_sq_ft / 100, 2),
    }
