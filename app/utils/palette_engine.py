"""이미지에서 지배색 팔레트를 추출하고 스와치 PNG 카드를 렌더링하는 순수 Pillow 엔진."""
from __future__ import annotations

import math
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

_MAX_PIXELS = 20_000_000
_THUMB_SIZE = 160
_MERGE_DISTANCE = 32.0
_MIN_ALPHA = 128

_FONT_CANDIDATES = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
    "C:/Windows/Fonts/malgunbd.ttf",
)


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return f"#{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}"


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    cleaned = hex_color.lstrip("#")
    return int(cleaned[0:2], 16), int(cleaned[2:4], 16), int(cleaned[4:6], 16)


def _color_distance(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def _contrast_text_color(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    # WCAG 상대 휘도 근사 (sRGB 가중치)
    lum = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
    return (18, 18, 22) if lum >= 150 else (248, 248, 250)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in _FONT_CANDIDATES:
        if Path(path).is_file():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def extract_palette(image_bytes: bytes, count: int = 5) -> list[tuple[str, float]]:
    """이미지 바이트에서 상위 지배색 (hex, 비율%) 목록을 추출한다."""
    if not image_bytes:
        raise ValueError("이미지 데이터가 비어 있습니다.")
    count = max(1, min(int(count), 12))

    prev_max = Image.MAX_IMAGE_PIXELS
    Image.MAX_IMAGE_PIXELS = _MAX_PIXELS
    try:
        try:
            img = Image.open(BytesIO(image_bytes))
            img.load()
        except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
            raise ValueError("올바른 이미지 파일이 아닙니다.") from exc
    finally:
        Image.MAX_IMAGE_PIXELS = prev_max

    rgba = img.convert("RGBA")
    rgba.thumbnail((_THUMB_SIZE, _THUMB_SIZE), Image.Resampling.BILINEAR)

    pixel_iter = getattr(rgba, "get_flattened_data", rgba.getdata)
    pixels = list(pixel_iter())
    opaque_pixels = [(r, g, b) for (r, g, b, a) in pixels if a >= _MIN_ALPHA]
    if not opaque_pixels:
        # 완전 투명 이미지인 경우 RGB 전체를 사용
        opaque_pixels = [(r, g, b) for (r, g, b, _a) in pixels]
    if not opaque_pixels:
        raise ValueError("색상을 추출할 픽셀이 없습니다.")

    side = max(1, int(math.ceil(math.sqrt(len(opaque_pixels)))))
    sample = Image.new("RGB", (side, side))
    padded = opaque_pixels + [opaque_pixels[-1]] * (side * side - len(opaque_pixels))
    sample.putdata(padded)

    palette_size = max(24, count * 4)
    quantized = sample.quantize(colors=palette_size, method=Image.Quantize.MEDIANCUT)
    raw_palette = quantized.getpalette() or []
    color_counts = quantized.getcolors(maxcolors=palette_size + 1) or []
    color_counts.sort(key=lambda item: item[0], reverse=True)

    merged: list[tuple[tuple[int, int, int], int]] = []
    for freq, idx in color_counts:
        base = idx * 3
        if base + 2 >= len(raw_palette):
            continue
        rgb = (raw_palette[base], raw_palette[base + 1], raw_palette[base + 2])
        placed = False
        for i, (m_rgb, m_freq) in enumerate(merged):
            if _color_distance(rgb, m_rgb) < _MERGE_DISTANCE:
                merged[i] = (m_rgb, m_freq + freq)
                placed = True
                break
        if not placed:
            merged.append((rgb, freq))

    # 병합 결과 개수가 모자라면 거리 제한 없이 원본 상위색으로 보충
    if len(merged) < count:
        existing = {rgb for rgb, _ in merged}
        for freq, idx in color_counts:
            base = idx * 3
            if base + 2 >= len(raw_palette):
                continue
            rgb = (raw_palette[base], raw_palette[base + 1], raw_palette[base + 2])
            if rgb in existing:
                continue
            merged.append((rgb, freq))
            existing.add(rgb)
            if len(merged) >= count:
                break

    merged.sort(key=lambda item: item[1], reverse=True)
    top = merged[:count]
    total = sum(freq for _, freq in top) or 1
    return [(_rgb_to_hex(rgb), round((freq / total) * 100.0, 1)) for rgb, freq in top]


def render_palette_card(colors: list[tuple[str, float]]) -> BytesIO:
    """지배색 목록을 가로 컬러 스와치 PNG 카드로 렌더링한다."""
    if not colors:
        raise ValueError("렌더링할 색상이 없습니다.")

    width = 960
    height = 260
    n = len(colors)
    canvas = Image.new("RGB", (width, height), (24, 24, 28))
    draw = ImageDraw.Draw(canvas)

    hex_font = _load_font(22 if n <= 6 else 18)
    pct_font = _load_font(16 if n <= 6 else 14)

    for i, (hex_code, pct) in enumerate(colors):
        x0 = round(i * width / n)
        x1 = round((i + 1) * width / n)
        rgb = _hex_to_rgb(hex_code)
        draw.rectangle([x0, 0, x1, height], fill=rgb)

        fg = _contrast_text_color(rgb)
        cx = (x0 + x1) // 2

        hex_bbox = draw.textbbox((0, 0), hex_code, font=hex_font)
        hex_w = hex_bbox[2] - hex_bbox[0]
        draw.text((cx - hex_w // 2, height - 68), hex_code, fill=fg, font=hex_font)

        pct_label = f"{pct:.0f}%"
        pct_bbox = draw.textbbox((0, 0), pct_label, font=pct_font)
        pct_w = pct_bbox[2] - pct_bbox[0]
        draw.text((cx - pct_w // 2, height - 38), pct_label, fill=fg, font=pct_font)

    buf = BytesIO()
    canvas.save(buf, format="PNG")
    buf.seek(0)
    return buf
