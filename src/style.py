from pathlib import Path

import matplotlib.pyplot as plt
from cycler import cycler
from matplotlib import font_manager

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"
FONT = "IBM Plex Sans"
DPI = 600

TEAL = "#21918c"
ORANGE = "#f4a259"
COLORS = [TEAL, ORANGE]

# Text, axis and gridline grays
INK = "#1f2430"
MUTED = "#5c6370"
GRID = "#e3e5e8"

FONT_LINK = (
    '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
    "family=IBM+Plex+Mono&family=IBM+Plex+Sans:ital,wght@0,400;0,600;1,400"
    '&display=swap">'
)
FONT_CSS = """<style>
.jp-RenderedMarkdown, .jp-RenderedHTMLCommon, .text_cell_render,
.rendered_html, .jp-OutputArea-output {
    font-family: 'IBM Plex Sans', sans-serif;
}
.jp-RenderedMarkdown code, .jp-InputArea-editor, .CodeMirror,
.cm-content, pre {
    font-family: 'IBM Plex Mono', monospace;
}
</style>"""


def register_fonts():
    for font_file in FONT_DIR.glob("*.ttf"):
        font_manager.fontManager.addfont(str(font_file))

    return any(f.name == FONT for f in font_manager.fontManager.ttflist)


def apply():
    if register_fonts():
        family = [FONT, "DejaVu Sans"]
    else:
        family = ["DejaVu Sans"]

    plt.rcParams.update({
        # Font
        "font.family": "sans-serif",
        "font.sans-serif": family,
        "font.size": 10,
        # Colors
        "axes.prop_cycle": cycler(color=COLORS),
        "text.color": INK,
        "axes.labelcolor": INK,
        "axes.edgecolor": MUTED,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "grid.color": GRID,
        # Titles: bold, left-aligned
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.titlelocation": "left",
        # Axes: no top or right spine, no default grid
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": False,
        "legend.frameon": False,
        # Screen and file resolution
        "figure.dpi": 110,
        "savefig.dpi": DPI,
        "savefig.bbox": "tight",
        "savefig.facecolor": "white",
    })


def save(fig, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor="white")
    return path


def notebook_fonts():
    from IPython.display import HTML

    return HTML(FONT_LINK + FONT_CSS)
