"""How wide text is, so code can choose a size that fits before Word or PowerPoint opens. AREA 5.

Letters are measured in thousandths of the font size. Arial, Times New Roman and Georgia come
from free fonts with the same widths, Arial Black is close. It is only used to lay things out.
"""
from __future__ import annotations

import unicodedata
from functools import cache

# (font, bold): the widths of the characters from space to ~, in order.
_WIDTHS = {
    ("Arial", False): """
        278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556
        278 278 584 584 584 556 1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778 667 778 722 667
        611 722 667 944 667 667 611 278 278 278 469 556 333 556 556 500 556 556 278 556 556 222 222 500 222 833
        556 556 556 556 333 500 278 556 500 722 500 500 500 334 260 334 584
    """,
    ("Arial", True): """
        278 333 474 556 556 889 722 238 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556
        333 333 584 584 584 611 975 722 722 722 722 667 611 778 722 278 556 722 611 833 722 778 667 778 722 667
        611 722 667 944 667 667 611 333 278 333 584 556 333 556 611 556 611 556 333 611 611 278 278 556 278 889
        611 611 611 611 389 556 333 611 556 778 556 556 500 389 280 389 584
    """,
    ("Times New Roman", False): """
        250 333 408 500 500 833 778 180 333 333 500 564 250 333 250 278 500 500 500 500 500 500 500 500 500 500
        278 278 564 564 564 444 921 722 667 667 722 611 556 722 722 333 389 722 611 889 722 722 556 722 667 556
        611 722 722 944 722 722 611 333 278 333 469 500 333 444 500 444 500 444 333 500 500 278 278 500 278 778
        500 500 500 500 333 389 278 500 500 722 500 500 444 480 200 480 541
    """,
    ("Times New Roman", True): """
        250 333 555 500 500 1000 833 278 333 333 500 570 250 333 250 278 500 500 500 500 500 500 500 500 500 500
        333 333 570 570 570 500 930 722 667 722 722 667 611 778 778 389 500 778 667 944 722 778 611 778 722 556
        667 722 722 1000 722 722 667 333 278 333 581 500 333 500 556 444 556 444 333 500 556 278 333 556 278 833
        556 500 556 556 444 389 333 556 500 722 500 500 444 394 220 394 520
    """,
    ("Georgia", False): """
        241 331 412 643 610 817 710 215 375 375 472 643 270 374 270 469 614 430 559 552 565 528 566 502 596 566
        312 312 643 643 643 479 929 671 654 642 749 653 599 725 815 390 518 694 604 927 767 744 610 744 702 561
        619 756 667 976 710 615 602 375 469 375 643 643 500 504 560 454 574 483 325 509 582 293 292 536 286 881
        591 539 571 560 410 432 345 575 497 737 505 492 444 430 375 430 643
    """,
    ("Georgia", True): """
        254 376 510 703 641 879 799 269 447 447 482 703 328 379 328 472 701 490 626 625 649 599 648 554 676 648
        367 367 703 703 703 548 967 758 757 715 834 721 671 807 913 446 595 817 686 1023 839 820 701 820 797 649
        684 833 762 1126 809 732 689 447 472 447 703 703 500 596 646 531 663 572 393 577 680 354 346 632 344
        1016 690 636 658 648 520 513 397 677 567 863 588 562 525 500 388 500 703
    """,
    ("Arial Black", True): """
        333 333 667 667 667 667 667 333 333 333 667 667 333 333 333 333 667 667 667 667 667 667 667 667 667 667
        333 333 667 667 667 667 667 778 778 778 833 722 667 833 833 389 667 833 667 944 833 833 722 833 778 722
        722 833 778 1000 778 778 722 333 667 333 667 667 667 667 667 667 667 667 389 667 667 333 333 667 333
        1000 667 667 667 667 444 611 444 667 611 944 667 611 556 667 333 667 667
    """,
}
_FIXED = {"Courier New": 600}


@cache
def _letters(font: str, bold: bool) -> tuple[int, ...]:
    found = _WIDTHS.get((font, bold)) or _WIDTHS.get((font, not bold)) or _WIDTHS["Arial", bold]
    return tuple(int(n) for n in found.split())


def text_width(text: str, size: float, font: str = "Arial", bold: bool = False, track: float = 0) -> float:
    """Inches on one line. size and track (extra space after each letter) are in points."""
    letters = _letters(font, bold)
    total = 0
    for letter in text:
        code = ord(letter)
        if 32 <= code < 127:
            total += _FIXED.get(font) or letters[code - 32]
        elif unicodedata.east_asian_width(letter) in "WF":
            total += 1000
        elif not unicodedata.combining(letter):
            total += _FIXED.get(font, 560)
    return (total * size / 1000 + len(text) * track) / 72


def count_lines(text: str, width: float, size: float, font: str = "Arial", bold: bool = False, track: float = 0) -> int:
    """How many lines the text takes in a box of this width, in inches."""
    lines, used = 1, 0.0
    space = text_width(" ", size, font, bold, track)
    for word in text.split():
        length = text_width(word, size, font, bold, track)
        if used and used + space + length <= width:
            used += space + length
            continue
        lines += 1 if used else 0
        if length > width:  # Chinese, or one long word, breaks anywhere
            lines += int(length / width)
            length %= width
        used = length
    return lines


def fit_size(
    text: str, width: float, lines: int, size: float, smallest: float = 9, font: str = "Arial", bold: bool = False,
    track: float = 0,
) -> float:
    """The largest size, from size down to smallest, at which the text fits in this many lines."""
    while size > smallest and count_lines(text, width, size, font, bold, track) > lines:
        size = max(smallest, size - (1 if size <= 40 else 2))
    return size
