"""drawing helpers for the steering window

draw_track .. a tracks outline scaled to fit a box ...... for the trail and the options and the start chooser
draw_marks ..... where the feel comes from drawn on the track ...... flat-out straights and braking points
  and hairpins and the hardest corner
feel_lines .. the numbers block shown next to a track
"""
import numpy as np
from coconut import tracks


def draw_track(ax, genome, x, y, size, color, lw=1.2):
    # outline centred on x y with its longest half-width size / 2 .... returns the drawn points
    line = tracks.centreline(genome)
    line = (line - line.mean(axis=0)) / np.abs(line - line.mean(axis=0)).max() * size / 2 + (x, y)
    closed = np.vstack((line, line[:1]))
    ax.plot(closed[:, 0], closed[:, 1], color=color, lw=lw)
    return line


def draw_marks(ax, line, f):
    # where the feel comes from like the pitch picture ... line is the tracks centreline as drawn
    m, n, drawn = f["marks"], len(line), []
    for k, (a, b) in enumerate(m["straights"]):
        idx = np.arange(a, b + 1 if b >= a else b + n + 1) % n  # eg 790 to 20 wraps over the start line
        drawn += ax.plot(line[idx, 0], line[idx, 1], color="tab:green", lw=6, alpha=0.45, solid_capstyle="round",
                         zorder=1, label="flat out" if k == 0 else None)
    if m["brake"]:
        drawn.append(ax.scatter(line[m["brake"], 0], line[m["brake"], 1], s=45, color="tab:red", zorder=4,
                                label=f"braking ({len(m['brake'])})"))
    if m["hairpins"]:
        drawn.append(ax.scatter(line[m["hairpins"], 0], line[m["hairpins"], 1], s=110, marker="v", color="tab:brown",
                                ec="black", lw=0.6, zorder=4, label=f"hairpin ({len(m['hairpins'])})"))
    drawn.append(ax.scatter(*line[m["peak_g"]], s=160, marker="*", color="tab:purple", zorder=5,
                            label=f"hardest corner ({f['peak_g']:.2f} G)"))
    named = [a for a in drawn if not a.get_label().startswith("_")]
    ax.legend(handles=named, fontsize=8, framealpha=0.8, loc="best")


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
