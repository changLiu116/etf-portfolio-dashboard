"""Generate the small Foliolo loading GIF without image dependencies."""

from math import pi, sin
from pathlib import Path
from struct import pack


WIDTH, HEIGHT, FRAMES = 240, 68, 24  # 2x the displayed size for smooth edges
BACKGROUND = (255, 253, 250)
FOREGROUND = (64, 46, 37)  # one espresso color for all three dots
COLORS = bytes(channel for level in range(16) for channel in
               (round(BACKGROUND[i] + (FOREGROUND[i] - BACKGROUND[i]) * level / 15)
                for i in range(3)))
OUTPUT = Path(__file__).resolve().parents[1] / "frontend/src/assets/foliolo-loading.gif"


def gif_blocks(data: bytes) -> bytes:
    return b"".join(bytes((len(data[i:i + 255]),)) + data[i:i + 255]
                    for i in range(0, len(data), 255)) + b"\x00"


def literal_lzw(pixels: list[int]) -> bytes:
    # A clear code before each pixel keeps the code width fixed at five bits.
    # This tiny asset is simpler to reproduce than a full LZW implementation.
    codes = [code for pixel in pixels for code in (16, pixel)] + [17]
    result = bytearray()
    bits = 0
    count = 0
    for code in codes:
        bits |= code << count
        count += 5
        if count >= 8:
            result.append(bits & 255)
            bits >>= 8
            count -= 8
    if count:
        result.append(bits & 255)
    return bytes(result)


def frame_pixels(frame: int) -> list[int]:
    pixels = [0] * (WIDTH * HEIGHT)
    for index in range(3):
        phase = frame / FRAMES * 2 * pi - index * 0.75
        center_x = (34 + index * 26) * 2
        center_y = 36 - (sin(phase) + 1) * 6
        radius = 8.4 + (sin(phase) + 1) * 2
        for y in range(max(0, int(center_y - radius - 1)), min(HEIGHT, int(center_y + radius + 2))):
            for x in range(max(0, int(center_x - radius - 1)), min(WIDTH, int(center_x + radius + 2))):
                distance = ((x + 0.5 - center_x) ** 2 + (y + 0.5 - center_y) ** 2) ** 0.5
                coverage = max(0.0, min(1.0, radius + 0.5 - distance))
                pixels[y * WIDTH + x] = max(pixels[y * WIDTH + x], round(coverage * 15))
    return pixels


def main() -> None:
    gif = bytearray(b"GIF89a")
    gif += pack("<HHBBB", WIDTH, HEIGHT, 0xF3, 0, 0) + COLORS
    gif += b"\x21\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"
    for frame in range(FRAMES):
        gif += b"\x21\xf9\x04\x00" + pack("<H", 7) + b"\x00\x00"
        gif += b"\x2c" + pack("<HHHHB", 0, 0, WIDTH, HEIGHT, 0)
        gif += b"\x04" + gif_blocks(literal_lzw(frame_pixels(frame)))
    gif += b"\x3b"
    OUTPUT.write_bytes(gif)
    print(f"Wrote {OUTPUT} ({len(gif)} bytes, {FRAMES} frames)")


if __name__ == "__main__":
    main()
