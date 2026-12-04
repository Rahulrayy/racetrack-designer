"""drawing helpers for the steering window

THEME .. white and green .... one variation of each ..... plus near-black ink and a grey for quiet text
use_font ...... Google Sans Code if it is installed or in fonts/ ...... else the nearest monospaced font
style_card ..... an axes turned into a white card with a thin border and no ticks
draw_track .. a tracks outline scaled to fit a box ...... for the trail and the options and the start chooser
draw_road ..... the current track with a start square and an arrow for the driving direction
draw_marks ..... where the feel comes from drawn on the track ...... flat-out straights and braking points
  and hairpins and the hardest corner
feel_lines .. the numbers block shown next to a track
feel_rows ...... the same numbers as label value key rows for the stats card
"""
from pathlib import Path
import numpy as np
import matplotlib
from matplotlib import font_manager
from coconut import tracks

THEME = {
    "white": "#ffffff", "white2": "#f3f4f3",   # cards .. background and anything switched off
    "green": "#1f7a4a", "green2": "#dcefe4",   # accents ..... and their light fill
    "ink": "#1b1f1d", "muted": "#7a807c", "line": "#d9ddda",
}
FONT = "Google Sans Code"
FALLBACK = ["DejaVu Sans Mono", "Consolas", "Menlo", "monospace"]


def use_font():
    # Google Sans Code from the system or from a fonts/ folder in the project ...... returns the name in use
    have = {f.name for f in font_manager.fontManager.ttflist}
    if FONT not in have:
        here = Path(__file__).resolve().parent.parent / "fonts"
        files = [str(p) for p in here.glob("*.[ot]tf")] + font_manager.findSystemFonts()
        for p in files:
            if "googlesanscode" in Path(p).stem.lower().replace("-", "").replace("_", ""):
                try:
                    font_manager.fontManager.addfont(p)
                except Exception:
                    pass
        have = {f.name for f in font_manager.fontManager.ttflist}
    matplotlib.rcParams["font.family"] = "monospace"
    matplotlib.rcParams["font.monospace"] = ([FONT] if FONT in have else []) + FALLBACK
    matplotlib.rcParams["text.color"] = THEME["ink"]
    return FONT if FONT in have else FALLBACK[0]


def style_card(ax, face=None, edge=None):
    # a white card ..... no ticks and a thin border ...... the axes keeps its box whatever is drawn in it
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_facecolor(face or THEME["white"])
    for sp in ax.spines.values():
        sp.set_color(edge or THEME["line"])
        sp.set_linewidth(1)
        sp.set_linestyle("-")
    ax.set_aspect("equal", adjustable="datalim")


def draw_track(ax, genome, x, y, size, color, lw=1.2, zorder=2):
    # outline centred on x y with its longest half-width size / 2 .... returns the drawn points
    line = tracks.centreline(genome)
    line = (line - line.mean(axis=0)) / np.abs(line - line.mean(axis=0)).max() * size / 2 + (x, y)
    closed = np.vstack((line, line[:1]))
    ax.plot(closed[:, 0], closed[:, 1], color=color, lw=lw, solid_capstyle="round", zorder=zorder)
    return line


def draw_road(ax, line, lw=2.5):
    # the track line ...... a white start square and an arrow for the direction
    closed = np.vstack((line, line[:1]))
    road, = ax.plot(closed[:, 0], closed[:, 1], color=THEME["ink"], lw=lw, solid_capstyle="round", zorder=2)
    ax.plot([line[0, 0]], [line[0, 1]], marker="s", ms=9, color=THEME["white"], mec=THEME["ink"], mew=1.5, zorder=7)
    ax.annotate("", xy=line[14], xytext=line[3], zorder=7,
                arrowprops=dict(arrowstyle="-|>", color=THEME["ink"], lw=1.5, mutation_scale=14))
    return road


def draw_marks(ax, line, f, legend=True):
    # where the feel comes from like the pitch picture ... line is the tracks centreline as drawn
    m, n, drawn = f["marks"], len(line), []
    for k, (a, b) in enumerate(m["straights"]):
        idx = np.arange(a, b + 1 if b >= a else b + n + 1) % n  # eg 790 to 20 wraps over the start line
        drawn += ax.plot(line[idx, 0], line[idx, 1], color=THEME["green2"], lw=11, solid_capstyle="round",
                         zorder=1, label="flat out" if k == 0 else None)
    if m["brake"]:
        drawn.append(ax.scatter(line[m["brake"], 0], line[m["brake"], 1], s=28, color=THEME["ink"], zorder=4,
                                label=f"braking ({len(m['brake'])})"))
    if m["hairpins"]:
        drawn.append(ax.scatter(line[m["hairpins"], 0], line[m["hairpins"], 1], s=90, marker="v",
                                color=THEME["white"], ec=THEME["ink"], lw=1.2, zorder=4,
                                label=f"hairpin ({len(m['hairpins'])})"))
    drawn.append(ax.scatter(*line[m["peak_g"]], s=170, marker="*", color=THEME["green"], ec=THEME["white"], lw=0.6,
                            zorder=5, label=f"hardest corner ({f['peak_g']:.2f} G)"))
    named = [a for a in drawn if not a.get_label().startswith("_")]
    if legend:
        ax.legend(handles=named, fontsize=7.5, loc="lower center", ncol=len(named), frameon=False,
                  handletextpad=0.3, columnspacing=1.0, borderaxespad=0.4)
    return named


def feel_lines(f):
    # the numbers block shown next to a track
    return "\n".join([
        f"lap time      {f['lap_time_s']:.2f} s",
        f"avg speed     {f['avg_kmh']:.0f} km/h",
        f"flow          {f['flow']:.0%} (avg / top speed)",
        f"braking zones {f['braking_zones']}",
        f"peak G        {f['peak_g']:.2f}",
        f"corner G      {f['corner_g_mean']:.2f} (mean in corners)",
        f"near peak G   {f['near_peak_g']:.1%} of the lap",
        f"straights     {f['straights']} flat out",
        f"hairpins      {f['hairpins']}",
        f"handedness    {f['handed']:.0%} (0 = left and right evenly)",
        f"quality       {f['quality']:.1f}  (speed spread, km/h)",
    ])


def feel_rows(f):
    # the stats card ...... label value key ..... key names the steerable axis or None ...... None rows split groups
    return [("lap time", f"{f['lap_time_s']:.2f} s", None),
            ("avg speed", f"{f['avg_kmh']:.0f} km/h", None),
            ("flow", f"{f['flow']:.0%}", None),
            None,
            ("braking zones", f"{f['braking_zones']}", "braking_zones"),
            ("peak G", f"{f['peak_g']:.2f}", "peak_g"),
            ("near peak G", f"{f['near_peak_g']:.1%}", "near_peak_g"),
            ("straights", f"{f['straights']}", "straights"),
            ("hairpins", f"{f['hairpins']}", "hairpins"),
            None,
            ("corner G", f"{f['corner_g_mean']:.2f}", None),
            ("handedness", f"{f['handed']:.0%}", None),
            ("quality", f"{f['quality']:.1f}", None)]
