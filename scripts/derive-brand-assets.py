#!/usr/bin/env python3
"""Derive deterministic Crypto Harness icons and mark from `assets/crypto-logo-white.jpg`.

Examples:
    python3 scripts/derive-brand-assets.py
    python3 scripts/derive-brand-assets.py --check
"""

from __future__ import annotations

import argparse
import hashlib
import io
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
LOGO_SOURCE = ROOT / "assets" / "crypto-logo-white.jpg"
OUTPUT_DIR = ROOT / "assets" / "brand"

EXPECTED_SOURCE_SHA256 = {
    LOGO_SOURCE: "840a4b5a5cff366aa1bf540e055e0d82f7e42dff1c97be5b74b344c01b5f7f0e",
}

BACKGROUND = (254, 254, 254)
CONTENT_THRESHOLD = 20
CROP_MARGIN_RATIO = 1.14
MASKABLE_ICON_SIZE = 512
MASKABLE_INNER_RATIO = 448 / 512


def file_sha256(path: Path) -> str:
    """Return the SHA-256 digest of a source file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_sources() -> None:
    """Require the supplied logo source to match the reviewed file."""
    failures: list[str] = []
    for path, expected in EXPECTED_SOURCE_SHA256.items():
        if not path.is_file():
            failures.append(f"missing source: {path.relative_to(ROOT)}")
            continue
        actual = file_sha256(path)
        if actual != expected:
            failures.append(
                f"source changed: {path.relative_to(ROOT)} "
                f"(expected {expected}, got {actual})"
            )
    if failures:
        raise RuntimeError("\n".join(failures))


def content_crop(source: Image.Image) -> Image.Image:
    """Crop a centered square around the visible logo with small breathing room."""
    width, height = source.size
    inset = 2
    inner = source.crop((inset, inset, width - inset, height - inset))
    difference = ImageChops.difference(inner, Image.new("RGB", inner.size, BACKGROUND))
    mask = difference.convert("L").point(lambda value: 255 if value > CONTENT_THRESHOLD else 0)
    box = mask.getbbox()
    if box is None:
        raise RuntimeError("logo source has no visible content")
    left, top, right, bottom = (box[0] + inset, box[1] + inset, box[2] + inset, box[3] + inset)
    center_x = (left + right) / 2
    center_y = (top + bottom) / 2
    half = math.ceil(max(right - left, bottom - top) * CROP_MARGIN_RATIO / 2)
    crop_box = (
        int(round(center_x - half)),
        int(round(center_y - half)),
        int(round(center_x + half)),
        int(round(center_y + half)),
    )
    if crop_box[0] < 0 or crop_box[1] < 0 or crop_box[2] > width or crop_box[3] > height:
        raise RuntimeError(f"logo crop leaves the source image: {crop_box}")
    return source.crop(crop_box)


def resize(source: Image.Image, size: int) -> Image.Image:
    """Resize the cropped logo with smooth interpolation."""
    return source.resize((size, size), Image.Resampling.LANCZOS).convert("RGBA")


def maskable_icon(crop: Image.Image) -> Image.Image:
    """Center the cropped logo inside the maskable safe zone on a brand-colored canvas."""
    inner_size = int(MASKABLE_ICON_SIZE * MASKABLE_INNER_RATIO)
    canvas = Image.new("RGBA", (MASKABLE_ICON_SIZE, MASKABLE_ICON_SIZE), (*BACKGROUND, 255))
    offset = (MASKABLE_ICON_SIZE - inner_size) // 2
    canvas.alpha_composite(resize(crop, inner_size), (offset, offset))
    return canvas


def expected_outputs() -> dict[str, Image.Image]:
    """Render every derived asset in memory."""
    with Image.open(LOGO_SOURCE) as raw:
        source = raw.convert("RGB")
    crop = content_crop(source)
    return {
        "mark.png": resize(crop, 512),
        "favicon-32.png": resize(crop, 32),
        "favicon-48.png": resize(crop, 48),
        "icon-192.png": resize(crop, 192),
        "icon-512.png": resize(crop, 512),
        "icon-maskable-512.png": maskable_icon(crop),
        "apple-touch-icon.png": resize(crop, 180),
    }


def png_bytes(image: Image.Image) -> bytes:
    """Encode an image as deterministic, compressed PNG bytes."""
    buffer = io.BytesIO()
    image.save(buffer, format="PNG", optimize=True, compress_level=9)
    return buffer.getvalue()


def main(argv: list[str]) -> int:
    """Write or verify the derived brand assets."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify that every derived file matches the source without writing files",
    )
    args = parser.parse_args(argv)

    try:
        verify_sources()
        outputs = expected_outputs()
    except RuntimeError as error:
        print(f"derive-brand-assets: {error}", file=sys.stderr)
        return 1

    if args.check:
        failures: list[str] = []
        for name, image in outputs.items():
            path = OUTPUT_DIR / name
            expected = png_bytes(image)
            if not path.is_file():
                failures.append(f"missing {path.relative_to(ROOT)}")
                continue
            if path.read_bytes() != expected:
                failures.append(f"stale {path.relative_to(ROOT)}")
        if failures:
            for failure in failures:
                print(f"derive-brand-assets: {failure}", file=sys.stderr)
            return 1
        print(
            f"derive-brand-assets: {len(outputs)} derived assets match "
            f"{LOGO_SOURCE.relative_to(ROOT)}."
        )
        return 0

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, image in outputs.items():
        (OUTPUT_DIR / name).write_bytes(png_bytes(image))
    print(
        f"derive-brand-assets: wrote {len(outputs)} files to "
        f"{OUTPUT_DIR.relative_to(ROOT)}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
