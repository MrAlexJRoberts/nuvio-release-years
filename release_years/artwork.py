"""Draws a decade as white lettering on a transparent canvas, for Nuvio to lay over its glass tile."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parent.parent / "assets" / "fonts"
# The shape of a landscape tile, since Android TV and mobile crop the image to fill it.
CANVAS_SIZE = (1280, 720)
LETTERING_WIDTH = 0.88
TRACKING = -0.02
# Every decade is set at the size that fits this one, so that the lettering matches across the row.
WIDEST_LABEL = "2000s"
OVERSAMPLING = 2


def _lettering(label: str, size: int) -> Image.Image:
    """The century in a light weight and the decade in a heavy one."""
    light = ImageFont.truetype(str(FONTS / "Outfit-Light.ttf"), size)
    heavy = ImageFont.truetype(str(FONTS / "Outfit-ExtraBold.ttf"), size)
    mask = Image.new("L", (size * 4, size * 2))
    position = size / 2
    for index, character in enumerate(label):
        font = light if index < 2 else heavy
        # Drawn on separate layers because the tracking is tight enough for neighbouring edges to overlap.
        layer = Image.new("L", mask.size)
        ImageDraw.Draw(layer).text((position, size * 1.4), character, font=font, fill=255, anchor="ls")
        mask = ImageChops.lighter(mask, layer)
        position += font.getlength(character) + size * TRACKING
    return mask.crop(mask.getbbox())


def render_wordmark(label: str) -> Image.Image:
    width, height = CANVAS_SIZE
    size = round(1000 * width * LETTERING_WIDTH / _lettering(WIDEST_LABEL, 1000).width)
    lettering = _lettering(label, size * OVERSAMPLING)
    lettering = lettering.resize(
        (lettering.width // OVERSAMPLING, lettering.height // OVERSAMPLING), Image.Resampling.LANCZOS
    )
    alpha = Image.new("L", CANVAS_SIZE)
    alpha.paste(lettering, ((width - lettering.width) // 2, (height - lettering.height) // 2))
    wordmark = Image.new("RGBA", CANVAS_SIZE, (255, 255, 255, 0))
    wordmark.putalpha(alpha)
    return wordmark
