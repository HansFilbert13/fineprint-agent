"""Prepares the photos behind the slides and the memo: cut to size, with a shade so the words can be read. AREA 5.

The photos are in photos/, apart from the layout. A design only names one, so another picture
can take its place without a change to the design.
"""
from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from pathlib import Path

FOLDER = Path(__file__).parent / "photos"
WIDEST = 1440  # pixels

# (direction, colour, stops). direction: "down" or "across". Each stop is (where, how solid), both from 0 to 1.
Shade = tuple[str, str, tuple[tuple[float, float], ...]]
Shape = tuple[str, tuple[tuple[float, float], ...]]  # (colour, points)


@lru_cache(maxsize=64)
def photo(name: str, wide: float = 16, high: float = 9, middle: tuple[float, float] = (0.5, 0.5), shades: tuple[Shade, ...] = (),
          shapes: tuple[Shape, ...] = ()) -> bytes:
    """A photo with the shape wide:high. middle: which part to keep if it has another shape, as in CSS object-position.

    shapes: flat colour on top of it, such as a slanted edge. Their points go from 0 to 1.
    """
    from PIL import Image, ImageDraw

    with Image.open(FOLDER / f"{name}.jpg") as opened:
        picture = opened.convert("RGB")
    scale = min(picture.width / wide, picture.height / high)
    w, h = round(wide * scale), round(high * scale)
    left, top = round((picture.width - w) * middle[0]), round((picture.height - h) * middle[1])
    picture = picture.crop((left, top, left + w, top + h))
    if w > WIDEST:
        picture = picture.resize((WIDEST, round(h * WIDEST / w)))
    for direction, color, stops in shades:
        length = picture.height if direction == "down" else picture.width
        line = Image.new("L", (1, length))
        line.putdata([round(255 * _between(stops, n / max(1, length - 1))) for n in range(length)])
        mask = (line if direction == "down" else line.rotate(90, expand=True)).resize(picture.size)
        picture.paste(Image.new("RGB", picture.size, f"#{color}"), mask=mask)
    if shapes:
        large = picture.resize((picture.width * 2, picture.height * 2))  # so slanted edges are smooth
        draw = ImageDraw.Draw(large)
        for color, points in shapes:
            draw.polygon([(x * large.width, y * large.height) for x, y in points], fill=f"#{color}")
        picture = large.resize(picture.size, Image.LANCZOS)
    file = BytesIO()
    picture.save(file, format="JPEG", quality=78)
    return file.getvalue()


def _between(stops: tuple[tuple[float, float], ...], at: float) -> float:
    """How solid a shade is at this place, in a straight line from one stop to the next."""
    before = stops[0]
    for stop in stops:
        if at <= stop[0]:
            share = (at - before[0]) / (stop[0] - before[0]) if stop[0] > before[0] else 1
            return before[1] + share * (stop[1] - before[1])
        before = stop
    return before[1]


@lru_cache(maxsize=128)
def drawing(wide: float, high: float, color: str, *shapes: Shape) -> bytes:
    """Flat shapes on one colour, with sizes and points in cm, for a memo that needs more than Word tables can draw."""
    from PIL import Image, ImageDraw

    dots = 118 if shapes else 10  # per cm. 118 is 300 dots per inch
    smooth = 3 if shapes else 1  # drawn larger first, so round edges are smooth
    size = max(1, round(wide * dots)), max(1, round(high * dots))
    picture = Image.new("RGB", (size[0] * smooth, size[1] * smooth), f"#{color}")
    draw = ImageDraw.Draw(picture)
    for fill, points in shapes:
        draw.polygon([(x * dots * smooth, y * dots * smooth) for x, y in points], fill=f"#{fill}")
    file = BytesIO()
    picture.resize(size, Image.LANCZOS).save(file, format="PNG")
    return file.getvalue()


def circle(x: float, y: float, radius: float) -> tuple[tuple[float, float], ...]:
    """The points of a circle, for drawing()."""
    from math import cos, pi, sin

    return tuple((x + radius * cos(n * pi / 90), y + radius * sin(n * pi / 90)) for n in range(180))
