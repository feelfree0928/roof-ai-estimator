"""
Structure/roof segmentation: Keras Hub DeepLabV3+ when tensorflow-text is available
(Linux/macOS/Docker); otherwise OpenCV-based fallback (Windows-friendly).
Building proxy = largest connected component. Reject if < 50 pixels.
"""
import io
import logging
import os

import numpy as np

# Use TensorFlow backend for Keras (set before any keras import)
os.environ.setdefault("KERAS_BACKEND", "tensorflow")

_model = None
_use_cv_fallback = None  # True = OpenCV path, False = Keras Hub path
_MIN_BUILDING_PIXELS = 50
_INPUT_SIZE = 513

logger = logging.getLogger(__name__)


def _load_keras_model():
    """Load Keras Hub DeepLabV3+. Returns model or None if tensorflow-text missing (e.g. Windows)."""
    import keras_hub
    try:
        return keras_hub.models.DeepLabV3ImageSegmenter.from_preset(
            "deeplab_v3_plus_resnet50_pascalvoc",
            load_weights=True,
        )
    except (TypeError, ImportError) as e:
        if "tensorflow-text" in str(e).lower() or "tensorflow_text" in str(e).lower():
            logger.info(
                "Keras Hub DeepLab requires tensorflow-text (no Windows wheel). Using OpenCV fallback."
            )
            return None
        raise


def _load_model():
    global _model, _use_cv_fallback
    if _model is not None or _use_cv_fallback is True:
        return _model
    _model = _load_keras_model()
    if _model is None:
        _use_cv_fallback = True
        return None
    _use_cv_fallback = False
    return _model


def _largest_component(mask: np.ndarray) -> np.ndarray:
    """Binary mask of the largest connected component."""
    from scipy import ndimage
    binary = (mask > 0).astype(np.uint8)
    if binary.sum() == 0:
        return binary
    labeled, num_features = ndimage.label(binary)
    if num_features == 0:
        return binary
    sizes = ndimage.sum(binary, labeled, range(1, num_features + 1))
    largest_label = 1 + int(np.argmax(sizes))
    return (labeled == largest_label).astype(np.uint8)


def _segment_with_opencv(image_bytes: bytes) -> np.ndarray:
    """OpenCV-based structure mask: grayscale -> threshold -> largest component (works without tensorflow-text)."""
    import cv2
    from PIL import Image
    arr = np.array(Image.open(io.BytesIO(image_bytes)).convert("RGB"))
    gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
    gray = cv2.medianBlur(gray, 15)
    # Adaptive threshold to separate structure from background; then take largest component as roof proxy
    thresh = cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, 21, 10
    )
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    thresh = cv2.morphologyEx(thresh, cv2.MORPH_CLOSE, kernel)
    return _largest_component(thresh).astype(np.uint8)


def _preprocess(image_bytes: bytes, target_size: int = _INPUT_SIZE) -> np.ndarray:
    from PIL import Image
    img = Image.open(io.BytesIO(image_bytes))
    img = img.convert("RGB")
    img = img.resize((target_size, target_size), Image.Resampling.BILINEAR)
    arr = np.array(img, dtype=np.float32)
    arr = arr[None, ...]
    return arr


def segment_building(image_bytes: bytes) -> tuple[int, bytes]:
    """
    Segment structure/roof: use Keras Hub DeepLab if available, else OpenCV fallback.
    Returns (building_pixel_count_at_original_resolution, overlay_png_bytes).
    Raises ValueError if building_pixels < 50.
    """
    model = _load_model()

    if model is None:
        # OpenCV fallback (e.g. Windows without tensorflow-text)
        from PIL import Image
        building_mask_small = _segment_with_opencv(image_bytes)
        orig = Image.open(io.BytesIO(image_bytes))
        w_orig, h_orig = orig.size
        from PIL import Image as PILImage
        mask_pil = PILImage.fromarray(building_mask_small * 255)
        mask_pil = mask_pil.resize((w_orig, h_orig), PILImage.NEAREST)
        mask_full = np.array(mask_pil) > 127
    else:
        # Keras Hub DeepLab path
        img_batch = _preprocess(image_bytes)
        predictions = model.predict(img_batch, verbose=0)
        if predictions.ndim == 4:
            mask = np.argmax(predictions[0], axis=-1)
        else:
            mask = predictions[0] if predictions.shape[0] == 1 else predictions
        mask = np.squeeze(mask).astype(np.int32)
        building_mask_small = _largest_component((mask > 0).astype(np.uint8))
        from PIL import Image
        orig = Image.open(io.BytesIO(image_bytes))
        w_orig, h_orig = orig.size
        from PIL import Image as PILImage
        mask_pil = PILImage.fromarray(building_mask_small.astype(np.uint8) * 255)
        mask_pil = mask_pil.resize((w_orig, h_orig), PILImage.NEAREST)
        mask_full = np.array(mask_pil) > 127

    building_pixels = int(np.sum(mask_full))

    if building_pixels < _MIN_BUILDING_PIXELS:
        raise ValueError(
            "Roof/building not visible (too few structure pixels detected). "
            "Try a different address or ensure roof is not obscured by trees."
        )

    overlay_bytes = _make_overlay(image_bytes, mask_full)
    return building_pixels, overlay_bytes


def _make_overlay(original_bytes: bytes, building_mask: np.ndarray) -> bytes:
    """Produce PNG: original image with semi-transparent building mask overlay (orange)."""
    from PIL import Image
    orig = Image.open(io.BytesIO(original_bytes)).convert("RGB")
    orig_arr = np.array(orig)
    mask_bool = building_mask if building_mask.shape == orig_arr.shape[:2] else np.array(
        Image.fromarray(building_mask.astype(np.uint8) * 255).resize(
            (orig_arr.shape[1], orig_arr.shape[0]), Image.NEAREST
        ) > 127
    )
    overlay = orig_arr.copy()
    overlay[mask_bool, 0] = np.clip(overlay[mask_bool, 0] * 0.5 + 255 * 0.5, 0, 255)
    overlay[mask_bool, 1] = np.clip(overlay[mask_bool, 1] * 0.5 + 152 * 0.5, 0, 255)
    overlay[mask_bool, 2] = np.clip(overlay[mask_bool, 2] * 0.5 + 0 * 0.5, 0, 255)
    out = Image.fromarray(overlay.astype(np.uint8))
    buf = io.BytesIO()
    out.save(buf, format="PNG")
    return buf.getvalue()
