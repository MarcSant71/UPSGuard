"""Draws the tray icons (a coloured disc with a white lightning bolt) into upsguard/assets/*.ico.

Pure Python, no image library: each pixel is supersampled 4 x 4 for smooth edges, and the .ico
holds 32-bit BMP images at the sizes Windows asks for at 100-200 % display scaling.

    python tools/make_icons.py
"""

from __future__ import annotations

import struct
from pathlib import Path

ASSETS = Path(__file__).resolve().parent.parent / "upsguard" / "assets"
SIZES = (16, 20, 24, 32, 40, 48, 64)
SAMPLES = 4
COLOURS = {
    "online": (46, 158, 68),  # green: on line, all fine
    "battery": (224, 152, 0),  # amber: running on battery / alarm
    "alert": (208, 52, 44),  # red: shutting down
    "unknown": (128, 128, 128),  # grey: service stopped, no data or no UPS
}
# Lightning bolt, in units of the icon size.
BOLT = [(0.60, 0.10), (0.27, 0.56), (0.47, 0.56), (0.38, 0.90), (0.73, 0.42), (0.53, 0.42), (0.64, 0.10)]


def _inside(x: float, y: float, poly: list[tuple[float, float]]) -> bool:
    hit = False
    j = len(poly) - 1
    for i, (xi, yi) in enumerate(poly):
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            hit = not hit
        j = i
    return hit


def render(size: int, colour: tuple[int, int, int]) -> list[tuple[int, int, int, int]]:
    """Top-down RGBA pixels."""
    pixels = []
    radius = 0.47
    for py in range(size):
        for px in range(size):
            disc = bolt = 0
            for sy in range(SAMPLES):
                for sx in range(SAMPLES):
                    x = (px + (sx + 0.5) / SAMPLES) / size
                    y = (py + (sy + 0.5) / SAMPLES) / size
                    if (x - 0.5) ** 2 + (y - 0.5) ** 2 <= radius**2:
                        disc += 1
                        if _inside(x, y, BOLT):
                            bolt += 1
            n = SAMPLES * SAMPLES
            if disc == 0:
                pixels.append((0, 0, 0, 0))
                continue
            w = bolt / disc  # share of the disc covered by the bolt
            rgb = tuple(round(c * (1 - w) + 255 * w) for c in colour)
            pixels.append((*rgb, round(255 * disc / n)))  # type: ignore[arg-type]
    return pixels


def bmp_entry(size: int, pixels: list[tuple[int, int, int, int]]) -> bytes:
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, 0, 0, 0, 0, 0)
    rows = [pixels[y * size : (y + 1) * size] for y in range(size)]
    xor = b"".join(bytes((b, g, r, a)) for row in reversed(rows) for (r, g, b, a) in row)
    mask_row = ((size + 31) // 32) * 4
    and_mask = bytes(mask_row * size)  # alpha channel decides transparency
    return header + xor + and_mask


def write_ico(path: Path, colour: tuple[int, int, int]) -> None:
    images = [bmp_entry(s, render(s, colour)) for s in SIZES]
    offset = 6 + 16 * len(images)
    directory = b""
    for size, data in zip(SIZES, images):
        directory += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    path.write_bytes(struct.pack("<HHH", 0, 1, len(images)) + directory + b"".join(images))


def main() -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    for name, colour in COLOURS.items():
        target = ASSETS / f"{name}.ico"
        write_ico(target, colour)
        print(target, target.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
