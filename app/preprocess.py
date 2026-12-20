"""Image normalisation before the OCR engine sees it."""

from __future__ import annotations

import io
from typing import Tuple

from PIL import Image

MAX_SIDE = 2400


def _flatten(im: Image.Image) -> Image.Image:
    """Composite transparent / palette images onto a white background."""
    if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
        rgba = im.convert("RGBA")
        canvas = Image.new("RGB", rgba.size, (255, 255, 255))
        canvas.paste(rgba, mask=rgba.split()[-1])
        return canvas
    if im.mode != "RGB":
        return im.convert("RGB").copy()
    return im.copy()


def _rescale(im: Image.Image) -> Image.Image:
    width, height = im.size
    longest = max(width, height)
    if longest > MAX_SIDE:
        ratio = MAX_SIDE / float(longest)
        im = im.resize((max(1, int(width * ratio)), max(1, int(height * ratio))), Image.LANCZOS)
    return im


def preprocess_bytes(data: bytes) -> Tuple[Image.Image, Tuple[int, int]]:
    """Decode uploaded bytes into a clean RGB image plus its original size."""
    with Image.open(io.BytesIO(data)) as raw:
        original = raw.size
        im = _flatten(raw)
    im = _rescale(im)
    return im, (original[0], original[1])


def preprocess_image(im: Image.Image) -> Image.Image:
    return _rescale(_flatten(im))
