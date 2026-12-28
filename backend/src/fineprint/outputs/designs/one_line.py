"""J. One Line: one sentence per slide in very large type, with one bold blue. AREA 5."""
from __future__ import annotations

from fineprint.outputs.case import shorten, to_number
from fineprint.outputs.designs.common import AnnualReport, FramedDeck, difference, gap_title, in_money, loan_line
from fineprint.outputs.photos import drawing
from fineprint.outputs.story import LIMITS, count, last_sentence, places
from fineprint.outputs.widths import count_lines, fit_size

BLUE, INK, SKY, PALE, MIST, GREY, BODY = "2036D6", "101426", "8A98FF", "E3E7FF", "CDD4FF", "4A5070", "3A4060"
FONT = "Century Gothic"


class SlideDeck(FramedDeck):
    background = "FFFFFF"
    text_style = {"font": FONT, "size": 13, "color": INK}
    high, grey = BLUE, GREY
    left, right, table_top, table_bottom = 0.667, 12.65, 1.95, 6.5
    table_head = {"bold": True, "size": 12, "color": BLUE}
    table_body = {"size": 13}
    table_lines = (INK, "D0D4E4")
    foot_style = {"size": 11}
    foot_color = mark_color = number_color = GREY

    def say(self, title, kicker: str, background: str = "FFFFFF", color: str = INK, accent: str = BLUE, lines: int = 2, size: float = 44) -> None:
        self.background = background
        self.head(title, 0.667, 1.12, 11.98, lines, size, 20, bold=True, color=color, line=0.98)
        self.place_title()
        self.background = type(self).background
        self.text(0.667, 0.56, 8, 0.3, kicker, size=15.5, bold=True, color=accent)

    def page(self, title, note="", kicker="", short=""):
        self.head(short or title, 0.667, 0.98, 12, 1, 38, 20, bold=True)
        self.place_title()
        self.text(0.667, 0.56, 8, 0.3, kicker, size=15.5, bold=True, color=BLUE)
        self.foot(note)

    def cover(self):
        story, (asks, answer) = self.story, loan_line(self.story)
        self.background = BLUE
        sentence = f"{asks} {answer}".strip().replace(" million", "\u00a0million").replace("do not", "do\u00a0not")
        self.head(sentence, 0.667, 1.95, 11.3, 4, 60, 28, bold=True, color="FFFFFF", line=1.0)
        self.background = type(self).background
        self.place_title()
        name = shorten(self.case.borrower, 90)
        self.text(0.667, 0.56, 9.3, 0.3, name, size=fit_size(name, 9.2, 1, 15.5, 9, FONT, True), bold=True, color="FFFFFF")
        self.text(9.65, 0.56, 3, 0.3, story.date, size=15.5, color=MIST, align="r")
        words = f"{' '.join(story.score())}." if story.total else "This does not mean that the borrower is safe."
        if words == answer:  # it is in the large sentence already
            words = f"{story.counts['medium']} are medium and {story.counts['low']} low."
        self.text(0.667, 5.8, 11.9, 0.45, words, size=20.5, color="FFFFFF")
        self.cover_foot(0.667, 6.95, 11.9, MIST, "FFFFFF")

    def figures(self):
        story, m = self.story, self.story.mismatches[0]
        off, title = difference(m), gap_title(story)
        money = in_money(abs(off), story.unit) if off is not None else ""
        self.say([(money, {"color": BLUE}), title.removeprefix(money), "."] if money and title.startswith(money) else f"{title}.", m.label)
        top = max((abs(to_number(v) or 0) for v in (m.claimed, m.actual)), default=0)
        for y, who, which, value in ((4.24, "Application", "claimed", m.claimed), (5.06, "Accounts", "actual", m.actual)):
            share = m.share(which, top)
            self.text(0.667, y, 1.8, 0.59, who, size=16.5, anchor="ctr")
            wide = 8.09 * (share or 0)
            if share is not None:
                same = 8.09 * min(m.share("claimed", top), m.share("actual", top))
                color = BLUE if which == "actual" else INK
                self.rect(2.51, y, max(0.02, same), 0.59, color)
                if wide > same:
                    self.rect(2.51 + same, y, wide - same, 0.59, SKY)
            self.text(2.51 + wide + 0.22, y, 2.6, 0.59, value, size=24, bold=True, anchor="ctr")
        if len(story.mismatches) > 1:
            other = story.mismatches[1]
            words = f"{other.label}: {other.claimed} in the application, {other.actual} in the accounts."
            self.text(0.667, 6.0, 12, 0.35, words, size=fit_size(words, 11.9, 1, 18, 11, FONT))
        self.foot(self.figures_note("Bars start at zero"))

    def evidence(self):
        first, others = self.story.pairs[0], self.story.pairs[1:4]
        quote = f"“{shorten(first.one.quote, 170)}”"
        lines = 2 if count_lines(quote, 11.7, 30, FONT, True) <= 2 else 3
        self.say(quote, f"Contradiction 1 of {len(self.story.pairs)}", INK, "FFFFFF", SKY, lines, 39)
        answer = shorten(last_sentence(first.finding.explanation), 170)
        self.text(0.667, 3.35, 11.98, 1.1, answer, size=fit_size(answer, 11.8, 2, 25, 14, FONT, True), bold=True, color=SKY)
        for n, pair in enumerate(others):
            x = 0.667 + 4.075 * n
            self.rect(x, 4.62, 3.83, 0.02, "4A5490")
            title = shorten(pair.finding.title, 80)
            size = fit_size(f"{pair.number}  {title}", 3.75, 2, 15.5, 10, FONT)
            self.text(x, 4.78, 3.83, 0.6, [(f"{pair.number}  ", {"bold": True, "color": SKY}), title], size=size, color="FFFFFF")
            for y, cited, color in ((5.36, pair.one, MIST), (6.02, pair.other, "FFFFFF")):
                words = f"“{shorten(cited.quote, 130)}”"
                self.text(x, y, 3.83, 0.62, words, size=fit_size(words, 3.75, 3, 12.5, 8, FONT), color=color)
        shown = [first, *others]
        self.foot(places([c for p in shown for c in (p.one, p.other)]), foot="A9B0D0", mark="A9B0D0", number="A9B0D0", note_y=6.74)

    def warnings(self):
        ranked = self.ranked(1)
        if not ranked:
            return self.plain_warnings()
        g, found = ranked[0], self.story.calculated
        level = g.limit.rpartition(" ")[2]
        rule = {"below": f"Anything below {level}", "above": f"Anything above {level}", "at least": f"{level} or more", "at most": f"{level} or less"}
        limit = rule.get(g.limit.rpartition(" ")[0], capital_limit(g.limit))
        self.say([f"{g.title}: ", (g.result, {"color": BLUE}), f". {limit} is a warning."], "Warning signs", PALE)
        value, flagged = abs(to_number(g.result) or 0), abs(to_number(level) or 0)
        top = max(value, flagged) or 1
        self.rect(0.68, 4.27, 11.95, 0.68, "FFFFFF")
        filled = max(0.03, 11.95 * value / top)
        self.rect(0.68, 4.27, filled, 0.68, BLUE)
        inside = filled > 6
        self.text(0.68 if inside else 0.68 + filled + 0.2, 4.27, filled - 0.2 if inside else 5, 0.68, f"{g.result} result", size=19,
                  bold=True, color="FFFFFF" if inside else INK, align="r" if inside else "l", anchor="ctr")
        mark = 0.68 + 11.95 * flagged / top
        if mark < 12.5:
            self.rect(mark - 0.015, 4.15, 0.03, 0.92, INK)
        self.text(max(0.68, mark - 3), 5.08, min(3, mark - 0.68) if mark > 3 else 3, 0.3, f"{level} warning level", size=15, align="r" if mark > 3 else "l")
        more, high = len(found) - 1, sum(f.severity == "high" for n, f in found if n != g.number)
        if more:
            some = f"{high} of them {'is' if high == 1 else 'are'} high severity." if high else "None of them is high severity." if more > 1 else "It is not high severity."
            self.text(0.667, 5.78, 12, 0.35, f"There {'is' if more == 1 else 'are'} {count(more, 'more warning sign')}. {some}", size=18)
        self.foot(f"The bar starts at zero. {LIMITS}")


def capital_limit(limit: str) -> str:
    return limit[:1].upper() + limit[1:]


class PageMemo(AnnualReport):
    text_style = {"font": FONT, "size": 9.5, "color": INK}
    high, grey, accent, body = BLUE, GREY, BLUE, BODY
    small_style = {"size": 7.5}
    subheading_style = {"bold": True, "size": 10.5, "color": BLUE}
    table_style = {"size": 8.5}
    table_lines = (INK, "D5D8E4")
    rule = "D0D4E4"
    section_size, finding_size = 14, 11
    quote_style = {"size": 9}
    quote_look = {"fill": "F1F3FF", "pad": (0.18, 0.25, 0.18, 0.2)}
    other_look = {"fill": PALE, "pad": (0.18, 0.25, 0.18, 0.2)}

    light, middle = FONT, SKY
    heading, group_style, title_look = {"bold": True, "track": -0.3}, {"size": 12, "bold": True}, {"size": 10.5}
    section_size, shade = 23.0, "F1F3FF"
    versus, chart, colors, track = "bars", "bars", (BLUE, INK), "D5DAF8"

    def first_page(self):
        doc, story = self.doc, self.story
        band = self.on_photo(drawing(21, 7.9, BLUE), 7.9)
        sample = "   SAMPLE" if self.case.is_sample else ""
        self.text(band, ("Credit memo", {"bold": True}), f"{sample}\t", (story.date, {"color": MIST}), size=9.5, color="FFFFFF", tab=17.4, after=14)
        asks, answer = loan_line(story)
        for sentence in filter(None, (asks, answer)):
            self.text(band, sentence, size=fit_size(sentence, 6.7, 1, 24, 14, FONT, True), bold=True, color="FFFFFF", line=1.1)
        words = f"{shorten(self.case.borrower, 130)}. {self.loan_words(220)}"
        score = f"{' '.join(story.score())}."
        words += "" if score == answer else f" {score}"
        self.text(band, words, size=fit_size(words, 6.7, 3, 10, 7, FONT), color="FFFFFF", before=34, line=1.15)
        self.gap(doc, 12)
        table = self.grid(doc, [1.35, 16.05])
        for number, finding, words in self.flags():
            left, cell = self.row(table, {}, {"pad": (0.04, 0, 0.27, 0)})
            self.text(left, str(number), size=17, bold=True, color=BLUE, line=0.95)
            self.text(cell, shorten(finding.title, 110), size=12, bold=True, after=1)
            self.text(cell, words, size=9.5, color=BODY)
        if more := self.more_flags():
            self.small(doc, more)
        self.key_figures(doc, 17.4, (7.41, 3.45, 3.24, 3.3), before=6, size=8.5)
        self.not_covered(doc, size=8)

    def head(self, header):
        """A blue band, with the words in white."""
        self.head_picture(header, (drawing(21, 1.45, BLUE), 0, 0, 21, 1.45))
        self.gap(header, 16)
        self.head_line(header, {"bold": True, "color": "FFFFFF"}, {"color": MIST})

    def signs_chart(self, into, width):
        """One sentence about the most serious ratio, as on the slide."""
        if worst := next(iter(self.ranked()), None):
            (cell,) = self.row(self.grid(into, [width]), {"fill": PALE, "pad": (0.5, 0.6, 0.5, 0.6)})
            words = f"{worst.title}: {worst.result}. It is flagged {worst.limit}."
            start, _, end = words.partition(worst.result)
            size = fit_size(words, (width - 1.4) / 2.54, 1, 18, 10, FONT, True)
            self.text(cell, start, (worst.result, {"color": BLUE}), end, size=size, bold=True, line=1.05)
            self.gap(into, 12)
        super().signs_chart(into, width)
