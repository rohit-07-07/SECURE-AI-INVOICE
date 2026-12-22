"""Bounded invoice rasterization helpers. Set decoder limits before loading OpenCV."""

import os

os.environ["OPENCV_IO_MAX_IMAGE_PIXELS"] = "16000000"
os.environ["OPENCV_IO_MAX_IMAGE_WIDTH"] = "16000"
os.environ["OPENCV_IO_MAX_IMAGE_HEIGHT"] = "16000"
import cv2
import numpy as np


def decode(raw):
    png = raw.startswith(b"\x89PNG\r\n\x1a\n")
    jpeg = raw.startswith(b"\xff\xd8\xff")
    if not (png or jpeg) or (png and b"acTL" in raw):
        raise OSError("Unsupported or animated image")
    if jpeg and not raw.rstrip().endswith(b"\xff\xd9"):
        raise OSError("Truncated JPEG")
    try:
        image = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
    except cv2.error as exc:
        raise ValueError("Invalid image") from exc
    if image is None or image.shape[0] * image.shape[1] > 16000000:
        raise ValueError("Invalid dimensions")
    return image


def jpeg(image, width=1900, height=2300, quality=92):
    scale = min(width / image.shape[1], height / image.shape[0], 1)
    if scale < 1:
        image = cv2.resize(
            image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA
        )
    ok, out = cv2.imencode(
        ".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality, cv2.IMWRITE_JPEG_OPTIMIZE, 1]
    )
    if not ok:
        raise ValueError("JPEG encoding failed")
    return out.tobytes()


def fingerprint(raw):
    gray = cv2.cvtColor(decode(raw), cv2.COLOR_BGR2GRAY)
    grid = cv2.resize(gray, (32, 32), interpolation=cv2.INTER_AREA)
    spectrum = cv2.dct(grid.astype(np.float64))[:8, :8]
    # Restore unnormalised DCT-II weights for compatibility with earlier hashes.
    spectrum[0, :] *= np.sqrt(2)
    spectrum[:, 0] *= np.sqrt(2)
    return np.packbits(spectrum > np.median(spectrum)).tobytes().hex()
