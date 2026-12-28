"""How a memo draws a comparison and a warning sign: bars, squares, circles, peaks. AREA 5.

A design picks one of each by name, so its memo shows figures the same way as its slides. The figure is
always printed as text too, so nothing depends on a picture.
"""
from __future__ import annotations

from io import BytesIO
from math import ceil, sqrt
from typing import Any

from fineprint.contract import Citation
from fineprint.outputs.case import split_result, to_number
from fineprint.outputs.memo_kit import Memo
from fineprint.outputs.photos import circle, drawing
from fineprint.outputs.story import Gauge, capital, signed
from fineprint.outputs.widths import fit_size

BLANK = "FFFFFF"


class Visuals(Memo):
    versus = "none"  # what is drawn under two figures that differ: none, bars, squares, circles, columns, peaks
    chart = "bars"  # how far each ratio is past its level: bars, middle, dots, columns, peaks, depth, circles, tiles, none
    colors = ("B3261E", "111111")  # the figure of the application, the figure of the accounts
    letters: tuple[str, str] = ("", "")  # the same two for words, if a colour is too light to read
    track = ""  # the part of a bar that is not filled
    tile_colors: dict[str, tuple[str, str]] = {}  # severity: (ground, letters)
    bar_height = 0.2
    charted = 7  # ratios

    def large(self) -> dict[str, Any]:
        """The look of large figures: as a heading, without its line."""
        return {**{k: v for k, v in self.heading.items() if k in ("bold", "italic", "track")}, "font": self.light}

    def picture(self, into, data: bytes, width: float, height: float, **style: Any):
        from docx.shared import Cm

        paragraph = self.text(into, "", **{"size": 1, **style})
        shape = paragraph.add_run().add_picture(BytesIO(data), Cm(width), Cm(height))
        shape._inline.docPr.set("descr", "")  # the figure is next to it as text
        return paragraph

    # Two figures that differ

    def compare(self, into, width: float, quotes: list[Citation], values: list[str]) -> None:
        """The two figures next to each other, each with the place where it is printed."""
        gap = 0.4
        numbers = [abs(to_number(v) or 0) for v in values]
        top = max(numbers) or 1
        looks = [dict(getattr(self, "quote_look", {})), dict(getattr(self, "other_look", {}) or getattr(self, "quote_look", {}))]
        cells = self.row(self.grid(into, [(width - gap) / 2, gap, (width - gap) / 2]), looks[0], {}, looks[1])
        for cell, look, cited, value, number, color, ink, style in zip(
            (cells[0], cells[2]), looks, quotes, values, numbers, self.colors, self.letters, ({}, getattr(self, "other_style", {}))
        ):
            pad = look.get("pad", (0, 0, 0, 0))
            room = (width - gap) / 2 - pad[1] - pad[3] - 0.1
            soft = {"color": style["color"]} if style else {}
            self.source(cell, cited, after=1, **soft)
            size = fit_size(value, room / 2.54, 1, self.figure_size - 6, 11, self.light, bool(self.heading.get("bold")))
            self.text(cell, value, line=0.95, **{**self.large(), "size": size, "color": ink or color, **soft})
            self.under(cell, room, number / top, number, top, soft.get("color", color), look.get("fill", BLANK))
            self.small(cell, f"“{cited.quote}”", before=2, **soft)

    def under(self, cell, room: float, share: float, number: float, top: float, color: str, ground: str) -> None:
        if self.versus == "bars":
            self.gap(cell, 3)
            self.bar(cell, share, room, self.bar_height, color, self.track)
        elif self.versus == "squares":
            from fineprint.outputs.designs.common import unit_size

            many = 24
            step, each = room / 12, unit_size(top, many)
            count = ceil(number / each) if each else 0
            rows = ceil(many / 12)
            shapes = [(color, _box((n % 12) * step, (n // 12) * step, step - 0.06, step - 0.06)) for n in range(count)]
            if shapes:
                self.picture(cell, drawing(room, rows * step, ground, *shapes), room, rows * step, before=2)
                self.small(cell, f"One square is {each:,.10g}.", color=color if ground != BLANK else self.grey)
        elif self.versus == "circles":
            size = 2.4 * sqrt(share)
            self.picture(cell, drawing(2.4, 2.4, ground, (color, circle(1.2, 2.4 - size / 2, size / 2 - 0.02))), 2.4, 2.4, before=2)
        elif self.versus in ("columns", "peaks"):
            high = 2.2 * share
            wide = 2.4
            shape = _box(0, 2.2 - high, wide, high) if self.versus == "columns" else ((0, 2.2), (wide / 2, 2.2 - high), (wide, 2.2))
            self.picture(cell, drawing(wide, 2.2, ground, (color, shape)), wide, 2.2, before=2)

    # Warning signs

    def ranked(self) -> list[Gauge]:
        """High severity first, then the furthest past its level."""
        return sorted(self.story.gauges, key=lambda g: (g.severity != "high", -abs(g.past)))[: self.charted]

    def signs_chart(self, into, width: float) -> None:
        if self.chart == "none":
            return
        if self.chart == "tiles":
            self.tiles(into, width)
            return
        shown = self.ranked()
        if len(shown) < 2:
            return
        total = len(self.story.calculated)
        self.text(into, "How far each ratio is past its warning level", **self.large(), size=12.5, after=1, keep=True)
        some = f"The {len(shown)} ratios out of {total} signs that fit on one scale. " if total > len(shown) else ""
        self.small(into, f"{some}The table below has every sign.", after=6, keep=True)
        rows = {"bars": self._bars, "middle": self._middle, "dots": self._dots}
        rows.get(self.chart, self._pictures)(into, width, shown)
        self.gap(into, 12)

    def _tone(self, gauge: Gauge, words: bool = False) -> str:
        which = int(gauge.severity != "high")
        return (self.letters[which] if words else "") or self.colors[which]

    def _label(self, cell, gauge: Gauge, **style: Any) -> None:
        self.text(cell, gauge.title, bold=True, keep=True, **{"size": 9.5, **style})
        self.small(cell, f"{gauge.result}, flagged {gauge.limit}", keep=True, **style)

    def _bars(self, into, width: float, shown: list[Gauge]) -> None:
        left, end = 5.6, 1.7
        middle = width - left - end
        table, top = self.grid(into, [left, middle, end]), max(abs(g.past) for g in shown)
        for g in shown:
            cells = self.row(table, *[{"pad": (0.08, 0, 0.1, 0), "valign": "center"}] * 3)
            self._label(cells[0], g)
            self.bar(cells[1], abs(g.past) / top, middle - 0.3, self.bar_height * 1.6, self._tone(g), self.track)
            self._percent(cells[2], g)
        self.keep_together(table)

    def _percent(self, cell, g: Gauge, sign: bool = False, align: str = "r", size: float = 13) -> None:
        words = signed(g.past) if sign else signed(abs(g.past)).removeprefix("+")
        self.text(cell, words, align=align, keep=True, **{**self.large(), "size": size, "color": self._tone(g, words=True)})

    def _middle(self, into, width: float, shown: list[Gauge]) -> None:
        """Below the level goes left, above it goes right."""
        left, end = 5.4, 1.8
        half = (width - left - end) / 2
        table, top = self.grid(into, [left, half, half, end]), max(abs(g.past) for g in shown)
        for g in shown:
            line = (self.text_style["color"], 8)
            pad = {"pad": (0.08, 0, 0.1, 0), "valign": "center"}
            cells = self.row(table, pad, {**pad, "right": line}, pad, pad)
            self._label(cells[0], g)
            size = max(0.05, abs(g.past) / top * (half - 0.2))
            if g.past < 0:
                self.row(self.grid(cells[1], [half - size, size]), {}, {"fill": self._tone(g)}, height=self.bar_height * 1.6, exact=True)
            else:
                self.row(self.grid(cells[2], [size, half - size]), {"fill": self._tone(g)}, {}, height=self.bar_height * 1.6, exact=True)
            self._percent(cells[3], g, sign=True)
        self.keep_together(table)

    def _dots(self, into, width: float, shown: list[Gauge]) -> None:
        """A thin line that ends in a dot."""
        left, end = 5.6, 1.7
        middle = width - left - end
        table, top = self.grid(into, [left, middle, end]), max(abs(g.past) for g in shown)
        for g in shown:
            cells = self.row(table, *[{"pad": (0.08, 0, 0.1, 0), "valign": "center"}] * 3)
            self._label(cells[0], g)
            size = max(0.4, abs(g.past) / top * (middle - 0.5))
            shapes = (self._tone(g), _box(0, 0.17, size, 0.06)), (self._tone(g), circle(size, 0.2, 0.19))
            self.picture(cells[1], drawing(middle - 0.2, 0.4, BLANK, *shapes), middle - 0.2, 0.4, keep=True)
            self._percent(cells[2], g)
        self.keep_together(table)

    def _pictures(self, into, width: float, shown: list[Gauge]) -> None:
        """One shape for each ratio, side by side, on one line. Under water for depth."""
        each, top, tall = width / len(shown), max(abs(g.past) for g in shown), 3.4
        table = self.grid(into, [each] * len(shown))
        line = (self.text_style["color"], 6)
        down = self.chart == "depth"
        names = [{"pad": (0.12, 0.08, 0.1, 0.08), "valign": "bottom" if down else "top"}] * len(shown)
        if down:
            self._names(self.row(table, *names), shown)
        cells = self.row(table, *[{("top" if down else "bottom"): line, "valign": "top" if down else "bottom"}] * len(shown))
        for cell, g in zip(cells, shown):
            share = abs(g.past) / top
            if not down:
                self._percent(cell, g, align="ctr")
            if self.chart == "circles":
                size = min(each - 0.1, 2.3) * sqrt(share)
                high, shape = size, circle(each / 2, size / 2, size / 2 - 0.02)
            else:
                high = max(0.08, tall * share)
                side = each * (0.04 if self.chart == "peaks" else 0.24)
                shape = ((side, high), (each / 2, 0), (each - side, high)) if self.chart == "peaks" else _box(side, 0, each - 2 * side, high)
            self.picture(cell, drawing(each, high, BLANK, (self._tone(g), shape)), each, high, keep=True)
            if down:
                self._percent(cell, g, align="ctr")
        if not down:
            self._names(self.row(table, *names), shown)
        self.keep_together(table)

    def _names(self, cells, shown: list[Gauge]) -> None:
        for cell, g in zip(cells, shown):
            self.text(cell, g.title, bold=True, size=8.5, align="ctr", line=0.98, keep=True)
            self.small(cell, f"{g.result}, flagged {g.limit}", align="ctr", keep=True)

    def tiles(self, into, width: float) -> None:
        """Every sign is a square with its result. The colour says how serious it is."""
        rows = [(n, f, r) for n, f in self.story.calculated if (r := split_result(f.explanation))]
        gap, across = 0.15, 4
        each = (width - gap * (across - 1)) / across
        table = self.grid(into, [w for n in range(across) for w in ((each, gap) if n < across - 1 else (each,))])
        for start in range(0, len(rows), across):
            part = rows[start : start + across]
            fills = [self.tile_colors[f.severity] for _, f, _ in part]
            looks = [x for ground, _ in fills for x in ({"fill": ground, "pad": (0.16, 0.2, 0.14, 0.15)}, {})]
            cells = self.row(table, *looks[:-1], height=1.75)[::2]
            for cell, (number, _, result), (_, ink) in zip(cells, part, fills):
                title = capital(result.title.rpartition(" change in ")[2] or result.title)
                self.text(cell, f"{number}  {title}", size=8.5, color=ink, line=0.98)
                value = result.result.partition(" (")[0]
                size = fit_size(value, (each - 0.45) / 2.54, 1, 15, 9, self.light, bool(self.heading.get("bold")))
                self.text(cell, value, **{**self.large(), "size": size, "color": ink})
                self.text(cell, f"flagged {result.limit}", size=8, color=ink)
            self.gap(self.row(table)[0], 4)
        self.gap(into, 6)

    def round_badge(self, cell, number: int, ground: str, letters: str = BLANK, size: float = 0.95) -> None:
        """The number of a finding in a circle."""
        from docx.shared import Cm

        anchor = self.text(cell, "", size=1)  # it holds the picture, and puts the number in the middle
        anchor.paragraph_format.line_spacing = Cm(size * 0.24)
        self.backdrop(anchor, drawing(size, size, BLANK, (ground, circle(size / 2, size / 2, size / 2 - 0.01))), 0, 0, size, size)
        mark = self.text(cell, str(number), bold=True, size=12 if number < 100 else 9, color=letters, align="ctr", line=1.0)
        mark.paragraph_format.right_indent = Cm(1.5 - size)


def _box(x: float, y: float, w: float, h: float) -> tuple[tuple[float, float], ...]:
    return (x, y), (x + w, y), (x + w, y + h), (x, y + h)


