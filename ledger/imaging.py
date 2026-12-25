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
    """1024-bit DCT hash of the printed ink, trimmed to the content area.

    A coarse whole-page hash sees every invoice on one template as identical.
    Thresholding the ink and keeping 32x32 frequencies separates different text
    while staying stable under noise, dimming and small shifts.
    """
    gray = cv2.cvtColor(decode(raw), cv2.COLOR_BGR2GRAY)
    ink = cv2.medianBlur(
        cv2.adaptiveThreshold(
            cv2.GaussianBlur(gray, (5, 5), 0),
            255,
            cv2.ADAPTIVE_THRESH_MEAN_C,
            cv2.THRESH_BINARY_INV,
            51,
            15,
        ),
        3,
    )
    rows, columns = np.where(ink > 0)
    if len(rows) >= 50:
        top, bottom = np.percentile(rows, [0.5, 99.5]).astype(int)
        left, right = np.percentile(columns, [0.5, 99.5]).astype(int)
        ink = ink[top : bottom + 1, left : right + 1]
    grid = cv2.resize(ink, (128, 128), interpolation=cv2.INTER_AREA)
    spectrum = cv2.dct(grid.astype(np.float64))[:32, :32]
    return np.packbits(spectrum > np.median(spectrum)).tobytes().hex()


def difference(first, second):
    """Return differing and total bits, or None for hashes of different formats."""
    if not first or not second or len(first) != len(second):
        return None
    return (int(first, 16) ^ int(second, 16)).bit_count(), len(first) * 4
