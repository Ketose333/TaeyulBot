"""팔레트 추출·렌더링 엔진과 /팔레트 명령·하트 연동 버튼 테스트."""
from __future__ import annotations

from io import BytesIO
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from PIL import Image

from app.commands.palette import PaletteCog, PaletteHeartView
from app.utils.palette_engine import extract_palette, render_palette_card


def _make_striped_png(colors: list[tuple[int, int, int]], *, transparent_half: bool = False) -> bytes:
    w, h = 120, 60
    mode = "RGBA" if transparent_half else "RGB"
    img = Image.new(mode, (w, h), (0, 0, 0, 0) if transparent_half else (0, 0, 0))
    px = img.load()
    band = w // len(colors)
    for x in range(w):
        rgb = colors[min(x // band, len(colors) - 1)]
        for y in range(h):
            if transparent_half and y >= h // 2:
                px[x, y] = (0, 0, 0, 0)
            else:
                px[x, y] = (*rgb, 255) if transparent_half else rgb
    buf = BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_extract_palette_returns_dominant_colors_and_ignores_transparency():
    raw = _make_striped_png([(220, 20, 40), (20, 120, 220), (30, 200, 80)], transparent_half=True)
    colors = extract_palette(raw, count=3)
    assert len(colors) == 3
    hexes = {c for c, _ in colors}
    assert "#DC1428" in hexes
    assert "#1478DC" in hexes
    assert "#1EC850" in hexes
    # 투명 배경(0,0,0,0)이 검정으로 포함되지 않아야 한다
    assert "#000000" not in hexes


def test_extract_palette_rejects_invalid_bytes():
    with pytest.raises(ValueError):
        extract_palette(b"not-an-image", count=5)
    with pytest.raises(ValueError):
        extract_palette(b"", count=5)


def test_render_palette_card_produces_png():
    buf = render_palette_card([("#FF3366", 50.0), ("#112233", 30.0), ("#EEEEEE", 20.0)])
    img = Image.open(buf)
    assert img.format == "PNG"
    assert img.size == (960, 260)


@pytest.mark.asyncio
async def test_palette_command_uses_user_avatar_by_default():
    png_bytes = _make_striped_png([(255, 0, 0), (0, 255, 0), (0, 0, 255)])
    avatar = SimpleNamespace(
        with_format=lambda _fmt: SimpleNamespace(
            with_size=lambda _sz: SimpleNamespace(read=AsyncMock(return_value=png_bytes))
        )
    )
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=1, display_avatar=avatar),
        response=SimpleNamespace(defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    cog = PaletteCog(MagicMock())

    await cog.extract_color_palette.callback(cog, interaction, None, None, "", 3)

    interaction.response.defer.assert_awaited_once_with(thinking=True)
    interaction.followup.send.assert_awaited_once()
    args, kwargs = interaction.followup.send.await_args
    assert "팔레트" in args[0]
    assert kwargs["file"].filename == "palette.png"
    assert isinstance(kwargs["view"], PaletteHeartView)


@pytest.mark.asyncio
async def test_palette_command_rejects_oversized_attachment():
    big_attachment = SimpleNamespace(size=12_000_000, read=AsyncMock())
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=1),
        response=SimpleNamespace(defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    cog = PaletteCog(MagicMock())

    await cog.extract_color_palette.callback(cog, interaction, big_attachment, None, "", 5)

    big_attachment.read.assert_not_called()
    assert "10MB" in interaction.followup.send.await_args.args[0]


@pytest.mark.asyncio
async def test_palette_command_blocks_non_image_url():
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=1),
        response=SimpleNamespace(defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    cog = PaletteCog(MagicMock())

    with patch("app.commands.palette.safe_fetch_bytes", AsyncMock(return_value=("https://example.com", "text/html", b"<html>"))):
        await cog.extract_color_palette.callback(cog, interaction, None, None, "https://example.com", 5)

    assert "이미지 URL" in interaction.followup.send.await_args.args[0]


@pytest.mark.asyncio
async def test_palette_heart_button_renders_heart_png():
    view = PaletteHeartView(["#112233", "#AABBCC"])
    btn = view.children[0]
    interaction = SimpleNamespace(
        user=SimpleNamespace(id=1),
        response=SimpleNamespace(defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock()),
    )
    fake_buf = BytesIO(b"\x89PNG\r\n\x1a\n")
    with patch("app.commands.palette.render_heart", return_value=fake_buf) as mock_heart:
        await btn.callback(interaction)

    mock_heart.assert_called_once_with("#112233")
    args, kwargs = interaction.followup.send.await_args
    assert "112233_heart" in args[0]
    assert kwargs["file"].filename == "112233_heart.png"


@pytest.mark.asyncio
async def test_palette_heart_view_matches_extracted_color_count():
    colors8 = [f"#{i:02X}{i:02X}{i:02X}" for i in range(10, 90, 10)]
    view8 = PaletteHeartView(colors8)
    assert len(view8.children) == 8
    assert [b.row for b in view8.children] == [0, 0, 0, 0, 1, 1, 1, 1]

    view6 = PaletteHeartView(colors8[:6])
    assert len(view6.children) == 6
    assert [b.row for b in view6.children] == [0, 0, 0, 1, 1, 1]

    view3 = PaletteHeartView(colors8[:3])
    assert len(view3.children) == 3
    assert [b.row for b in view3.children] == [0, 0, 0]
