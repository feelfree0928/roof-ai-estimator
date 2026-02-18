"""
Mapbox geocoding + static satellite image fetch.
Ground resolution (m/px), entropy check, and 24h image cache.
"""
import hashlib
import math
import os
import time
from pathlib import Path

import requests

# Cache TTL: 24 hours (Mapbox TOS compliance)
IMAGE_CACHE_TTL_SEC = 24 * 60 * 60
GEOCODE_TIMEOUT = 10
IMAGE_TIMEOUT = 30
GEOCODE_URL = "https://api.mapbox.com/geocoding/v5/mapbox.places/{address}.json"
STATIC_STYLE = "mapbox/satellite-v9"
STATIC_SIZE = "1280x1280@2x"
ZOOM = 19
SCALE = 2  # @2x

# Earth circumference at equator (meters)
EARTH_CIRCUMFERENCE_M = 40075016.686


def _cache_dir() -> Path:
    d = Path(__file__).resolve().parent / "cache"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _image_cache_key(lng: float, lat: float) -> str:
    return hashlib.sha256(f"{lng:.6f}_{lat:.6f}_{ZOOM}_{STATIC_SIZE}".encode()).hexdigest()[:16]


def _purge_expired_cache(cache_dir: Path, ttl_sec: int = IMAGE_CACHE_TTL_SEC) -> None:
    """Remove cached image files older than ttl_sec."""
    now = time.time()
    for f in cache_dir.glob("img_*.jpg"):
        try:
            if now - f.stat().st_mtime > ttl_sec:
                f.unlink()
        except OSError:
            pass


def geocode(address: str, token: str) -> tuple[float, float]:
    """
    Geocode address to (lng, lat). Raises ValueError if not found.
    Suggests ZIP+street format on failure.
    """
    url = GEOCODE_URL.format(address=requests.utils.quote(address))
    resp = requests.get(
        url,
        params={"access_token": token, "limit": 1},
        timeout=GEOCODE_TIMEOUT,
    )
    resp.raise_for_status()
    data = resp.json()
    features = data.get("features") or []
    if not features:
        raise ValueError(
            "Address not found. Try full street address with ZIP (e.g. 123 Main St, City, ST 12345)."
        )
    coords = features[0].get("geometry", {}).get("coordinates")
    if not coords or len(coords) < 2:
        raise ValueError("Address not found. Try full street address with ZIP.")
    return float(coords[0]), float(coords[1])


def ground_resolution_m_per_px(lat: float, zoom: int = ZOOM, scale: int = SCALE) -> float:
    """
    Ground resolution in meters per pixel for Web Mercator at given latitude.
    Formula: (cos(lat) * Earth_circumference) / (256 * 2^zoom) / scale.
    """
    lat_rad = math.radians(lat)
    meters_per_256px = math.cos(lat_rad) * EARTH_CIRCUMFERENCE_M
    pixels_at_zoom = 256 * (2 ** zoom) * scale
    return meters_per_256px / pixels_at_zoom


def image_entropy(image_bytes: bytes) -> float:
    """
    Simple entropy of image (grayscale histogram). Reject if < 3.0 (blurry/tree-covered).
    """
    try:
        import numpy as np
        from PIL import Image
        import io
    except ImportError:
        return 4.0  # Skip check if deps missing
    img = Image.open(io.BytesIO(image_bytes)).convert("L")
    arr = np.array(img)
    hist, _ = np.histogram(arr.flatten(), bins=256, range=(0, 256))
    hist = hist.astype(float) / hist.sum()
    hist = hist[hist > 0]
    return float(-np.sum(hist * np.log2(hist)))


def fetch_static_image(
    lng: float,
    lat: float,
    token: str,
    use_cache: bool = True,
) -> tuple[bytes, float]:
    """
    Fetch 1280x1280@2x satellite image at (lng, lat), zoom 19.
    Returns (image_bytes, ground_resolution_m_per_px).
    Validates entropy >= 3.0; otherwise raises ValueError.
    """
    cache_dir = _cache_dir()
    if use_cache:
        _purge_expired_cache(cache_dir)
        key = _image_cache_key(lng, lat)
        cached = cache_dir / f"img_{key}.jpg"
        if cached.exists():
            data = cached.read_bytes()
            ent = image_entropy(data)
            if ent < 3.0:
                raise ValueError(
                    "Image quality too low (blurry or heavily obscured). Try a different location or winter imagery."
                )
            res = ground_resolution_m_per_px(lat)
            return data, res

    url = (
        f"https://api.mapbox.com/styles/v1/{STATIC_STYLE}/static/"
        f"{lng},{lat},{ZOOM},0/{STATIC_SIZE}"
    )
    resp = requests.get(
        url,
        params={"access_token": token, "attribution": "true"},
        timeout=IMAGE_TIMEOUT,
    )
    if resp.status_code != 200:
        if resp.status_code == 404:
            raise ValueError("Address not found or imagery unavailable.")
        raise ValueError(f"Mapbox image request failed: {resp.status_code}")
    data = resp.content
    ent = image_entropy(data)
    if ent < 3.0:
        raise ValueError(
            "Image quality too low (blurry or heavily obscured). Try a different location or winter imagery."
        )

    if use_cache:
        key = _image_cache_key(lng, lat)
        (cache_dir / f"img_{key}.jpg").write_bytes(data)

    res = ground_resolution_m_per_px(lat)
    return data, res
