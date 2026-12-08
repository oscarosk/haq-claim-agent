"""Make a clean bill photo look like a real phone shot. Deterministic (fixed seeds), so the test can be rerun."""
from __future__ import annotations

import io
import random

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter


def _jpeg(im: Image.Image, q: int) -> Image.Image:
    b = io.BytesIO()
    im.save(b, "JPEG", quality=q)
    return Image.open(io.BytesIO(b.getvalue())).convert("RGB")


def _perspective(im: Image.Image, k: float, seed: int) -> Image.Image:
    """Shot from slightly off-axis: the page becomes a trapezoid on a darker table."""
    r = random.Random(seed)
    w, h = im.size
    pad = int(0.06 * w)
    bg = Image.new("RGB", (w + 2 * pad, h + 2 * pad), (88, 76, 64))
    bg.paste(im, (pad, pad))
    W, H = bg.size
    d = lambda: r.uniform(0.4, 1.0) * k * W
    # source corners for the output's upper-left, lower-left, lower-right, upper-right (PIL's QUAD order)
    quad = (-d(), -d() * 0.3, -d() * 0.2, H + d() * 0.6, W + d() * 0.5, H + d(), W + d(), -d())
    return bg.transform((W, H), Image.QUAD, quad, Image.BICUBIC)


def _shadow(im: Image.Image, strength: float) -> Image.Image:
    """A hand or phone shadow falling across one side of the page."""
    a = np.asarray(im).astype(np.float32)
    h, w = a.shape[:2]
    x = np.linspace(0, 1, w)[None, :]
    y = np.linspace(0, 1, h)[:, None]
    m = 1 - strength * np.clip(1.4 - 1.8 * x - 0.6 * y, 0, 1)
    return Image.fromarray(np.clip(a * m[..., None], 0, 255).astype(np.uint8))


def _noise(im: Image.Image, sigma: float, seed: int) -> Image.Image:
    a = np.asarray(im).astype(np.float32)
    a += np.random.default_rng(seed).normal(0, sigma, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


CONDITIONS = {
    "tilted_with_shadow": "Shot at an angle on a table, with a shadow across the page",
    "dim_and_grainy": "Ward lighting: dark, low contrast, sensor noise",
    "blurry_and_compressed": "Slight hand-shake blur, downscaled and sent through a messaging app's JPEG compression",
    "sideways": "Photographed in landscape, so the page is rotated 90 degrees",
}


def degrade(im: Image.Image, cond: str, seed: int = 0) -> Image.Image:
    im = im.convert("RGB")
    if cond == "tilted_with_shadow":
        im = _shadow(_perspective(im, 0.05, seed), 0.45)
        return _jpeg(im, 70)
    if cond == "dim_and_grainy":
        im = ImageEnhance.Brightness(im).enhance(0.55)
        im = ImageEnhance.Contrast(im).enhance(0.6)
        return _jpeg(_noise(im, 14, seed), 65)
    if cond == "blurry_and_compressed":
        im = im.filter(ImageFilter.GaussianBlur(1.6))
        w, h = im.size
        im = im.resize((int(w * 0.55), int(h * 0.55)), Image.BILINEAR)
        return _jpeg(im, 35)
    if cond == "sideways":
        return _jpeg(im.rotate(90, expand=True), 80)
    raise ValueError(cond)
