"""The key figures chart, as a picture for the memo. AREA 5."""
from __future__ import annotations

from io import BytesIO

from fineprint.outputs.case import KeyFigure, to_number

CHART_ROWS = ("Revenue", "Gross profit", "Operating profit", "Profit for the year", "Total borrowings")


def chart_figures(figures: list[KeyFigure]) -> list[KeyFigure]:
    """The figures worth drawing together. Balance sheet totals would make the others too small."""
    return [f for f in figures if f.label in CHART_ROWS and to_number(f.current) is not None]


def chart_series(shown: list[KeyFigure]) -> list[tuple[str, str, list[str]]]:
    """(name, colour, printed figures). A figure is "" if there is none."""
    series = [
        (shown[0].prior_year, "light", [f.prior for f in shown]),
        (shown[0].current_year, "dark", [f.current for f in shown]),
    ]
    # Only a plain number is in the unit of the accounts. "212 million" is not drawn.
    claimed = [f.claimed.text if f.claimed and to_number(f.claimed.text) is not None else "" for f in shown]
    if any(claimed):
        series.append(("Application", "claimed", claimed))
    return [s for s in series if any(s[2])]


def draw_chart(figures: list[KeyFigure], colors: dict[str, str]) -> BytesIO | None:
    """The accounts next to the application. None if there is too little to compare."""
    shown = chart_figures(figures)
    if len(shown) < 2:
        return None
    try:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        from matplotlib.figure import Figure
    except ImportError:
        return None  # the table has the same figures

    fig = Figure(figsize=(6.7, 2.35), dpi=200)
    FigureCanvasAgg(fig)
    ax = fig.add_subplot()
    series = chart_series(shown)
    width = 0.8 / len(series)
    for n, (name, color, texts) in enumerate(series):
        places = [i + (n - (len(series) - 1) / 2) * width for i in range(len(shown))]
        bars = ax.bar(places, [to_number(t) or 0 for t in texts], width * 0.94, color="#" + colors[color], label=name)
        ax.bar_label(bars, labels=texts, fontsize=6.5, padding=2, color="#333333")
    ax.set_xticks(range(len(shown)), [f.label for f in shown], fontsize=8)
    ax.set_yticks([])
    ax.axhline(0, color="#888888", linewidth=0.8)
    ax.margins(x=0.02, y=0.14)
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0)
    fig.legend(frameon=False, fontsize=8, ncols=len(series), loc="upper center")
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    picture = BytesIO()
    fig.savefig(picture, format="png")
    picture.seek(0)
    return picture
