"""draw your own start ... click 10 points in order and they close into a track ...... or start from a random one

the canvas ..... click to place the next point ...... 1 to 10 in driving order .. drag any placed point to move it
after 10 the spline through them is drawn and checked the same way every track is ..... scaled to 4 km so
  only the shape matters ...... crossing itself or corners too tight or sections too close say so
undo takes the last point back ... clear starts again ..... random makes a new random 10 sided polygon
  that passes the checks ...... the random track generator opens with one already made
start designing drives it once with the chosen car and hands the 10 points to on_done
"""
import textwrap
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Button
from coconut import config, steer, tracks, validity, view
from coconut.view import THEME

N = config.N_CONTROL_POINTS
SIZE = 100.0        # the canvas runs 0 to 100 both ways
GRAB = 3.0          # how near a click must be to grab a point .. canvas units
MIN_GAP = 2.0       # two points closer than this are as good as one


def check_shape(points):
    # 10 canvas points -> genome scaled to 4 km and "" or None and why not ..... eg None and crosses itself
    p = np.asarray(points, float)
    if len(p) != N:
        return None, f"place {N - len(p)} more point{'s' if N - len(p) != 1 else ''}"
    d = np.hypot(*(p[:, None] - p[None]).transpose(2, 0, 1))
    d[np.diag_indices(N)] = np.inf
    if d.min() < MIN_GAP:
        i, j = np.unravel_index(np.argmin(d), d.shape)
        return None, f"points {i + 1} and {j + 1} are on top of each other"
    try:
        genome = tracks.normalise(p)
        ok, why = validity.check(tracks.centreline(genome))
    except Exception:
        return None, "the points don't make a smooth loop"
    return (genome, "") if ok else (None, why)


def random_shape(rng, tries=300):
    # a random 10 sided polygon on the canvas that makes a valid track .... wilder than the explore start
    # ...... each corner jittered around a circle in angle and radius ..... the circle if nothing passes
    n = N
    spacing = 2 * np.pi / n
    for _ in range(tries):
        a = np.arange(n) * spacing + rng.uniform(-0.45, 0.45, n) * spacing
        r = np.clip(1.0 + 0.35 * rng.standard_normal(n), 0.35, 1.8)
        p = np.column_stack((r * np.cos(a), r * np.sin(a)))
        p = (p - (p.max(axis=0) + p.min(axis=0)) / 2) / np.ptp(p, axis=0).max() * 76 + SIZE / 2
        if check_shape(p)[0] is not None:
            return p
    a = np.arange(n) * spacing
    return np.column_stack((np.cos(a), np.sin(a))) * 35 + SIZE / 2


TEXT = {
    "draw": ("Draw your own track", "How to draw",
             "1. Click 10 points around the track, in the\n   order you want to drive them.\n"
             "2. After the 10th it closes into a smooth loop.\n"
             "3. Drag any point to adjust the shape.\n"
             "4. Click Start designing when it's valid.\n\n"
             "Size doesn't matter: the track is scaled\nto 4 km, so only the shape counts.\n"
             "Random gives you a random shape instead."),
    "random": ("Random track generator", "How it works",
               "A random 10-sided polygon, smoothed into a\nclosed track that passes every check.\n\n"
               "1. Click Random for another one.\n"
               "2. Drag any point to adjust the shape.\n"
               "3. Click Start designing when you like it.\n\n"
               "Clear empties the canvas so you can\ndraw your own instead."),
}


def open_draw(on_done, car=None, log=print, mode="draw", rng=None, back="Back to start screen"):
    # on_done gets the genome .. 10 points scaled to 4 km ...... car is a function giving the car to drive it with
    # mode draw starts empty .... random starts from a random polygon ...... rng for tests
    # back labels the button that closes the window ..... Close when no start screen is behind it
    view.use_font()
    rng = rng or np.random.default_rng()
    s = {"pts": [list(p) for p in random_shape(rng)] if mode == "random" else [], "grab": None, "genome": None,
         "msg": "", "tone": "info"}
    heading, how_title, how_text = TEXT[mode]
    fig = plt.figure(figsize=(15, 9), facecolor=THEME["white2"])
    try:
        fig.canvas.manager.set_window_title(f"Racetrack Co-designer - {heading.lower()}")
    except Exception:
        pass
    ax = fig.add_axes([0.015, 0.03, 0.6, 0.88])
    view.style_card(ax)
    ax.set_aspect("equal", adjustable="box")
    fig.text(0.015, 0.963, "Racetrack Co-designer", fontsize=12, fontweight="bold", color=THEME["green"],
             va="center")
    fig.text(0.985, 0.963, heading, fontsize=9, color=THEME["muted"], va="center", ha="right")
    side = fig.add_axes([0.64, 0.4, 0.345, 0.51])
    view.style_card(side)
    side.set_aspect("auto")

    def draw():
        ax.clear()
        view.style_card(ax)
        ax.set_aspect("equal", adjustable="box")
        ax.set_xlim(0, SIZE)
        ax.set_ylim(0, SIZE)
        for v in np.arange(10, SIZE, 10):
            ax.axvline(v, color=THEME["white2"], lw=1, zorder=0)
            ax.axhline(v, color=THEME["white2"], lw=1, zorder=0)
        p = np.array(s["pts"]).reshape(-1, 2)
        if len(p) == N:
            closed = np.vstack((p, p[:1]))
            ax.plot(closed[:, 0], closed[:, 1], color=THEME["muted"], lw=1, ls=(0, (4, 4)), zorder=1)
            try:
                line, _ = tracks.dense_spline(p)
                ok = s["genome"] is not None
                ax.plot(line[:, 0], line[:, 1], color=THEME["ink"] if ok else THEME["muted"], lw=2.5, zorder=2)
            except Exception:
                pass
        elif len(p) > 1:
            ax.plot(p[:, 0], p[:, 1], color=THEME["muted"], lw=1, ls="--", zorder=1)
        if len(p):
            s["dots"] = ax.scatter(p[:, 0], p[:, 1], s=190, color=THEME["green"], ec=THEME["white"], lw=1.5, zorder=5)
            for k, (x, y) in enumerate(p):
                ax.text(x, y, str(k + 1), fontsize=7.5, color=THEME["white"], ha="center", va="center",
                        fontweight="bold", zorder=6)
            ax.annotate("Start", p[0], xytext=(0, 14), textcoords="offset points", fontsize=7.5, ha="center",
                        color=THEME["green"], zorder=6)
        ax.text(0.015, 0.985, f"Points: {len(p)} / {N}", transform=ax.transAxes, fontsize=9, fontweight="bold",
                va="top")

        side.clear()
        view.style_card(side)
        side.set_aspect("auto")
        side.set_xlim(0, 1)
        side.set_ylim(0, 1)
        side.text(0.05, 0.94, how_title, fontsize=10, fontweight="bold", va="top")
        side.text(0.05, 0.84, how_text, fontsize=8.5, va="top", linespacing=1.5)
        side.text(0.05, 0.22, "Check", fontsize=9, fontweight="bold", va="top")
        side.text(0.05, 0.16, textwrap.fill(s["msg"], 46), fontsize=8.5, va="top", linespacing=1.4,
                  color=THEME["green"] if s["tone"] == "good" else THEME["ink"],
                  fontweight="bold" if s["tone"] == "bad" else "normal")
        ready = s["genome"] is not None
        if ready:
            done_b.color = done_b.hovercolor = THEME["green"]
            done_b.ax.set_facecolor(THEME["green"])
            done_b.label.set_color(THEME["white"])
        else:
            done_b.color = done_b.hovercolor = THEME["white2"]
            done_b.ax.set_facecolor(THEME["white2"])
            done_b.label.set_color(THEME["muted"])
        fig.canvas.draw_idle()

    def recheck():
        if len(s["pts"]) < N:
            s["genome"] = None
            left = N - len(s["pts"])
            s["msg"], s["tone"] = f"Place {left} more point{'s' if left != 1 else ''}.", "info"
            return
        s["genome"], why = check_shape(s["pts"])
        if s["genome"] is None:
            s["msg"], s["tone"] = f"Not valid yet: {why}. Drag points to fix it.", "bad"
        else:
            s["msg"], s["tone"] = "Valid track. Click Start designing.", "good"

    def nearest(event):
        if not s["pts"] or event.xdata is None:
            return None
        d = np.hypot(*(np.array(s["pts"]) - (event.xdata, event.ydata)).T)
        return int(np.argmin(d)) if d.min() < GRAB else None

    def press(event):
        if event.inaxes is not ax or event.button != 1:
            return
        k = nearest(event)
        if k is not None:
            s["grab"] = k
            return
        if len(s["pts"]) < N:
            s["pts"].append([event.xdata, event.ydata])
            recheck()
            draw()

    def move(event):
        if s["grab"] is None or event.inaxes is not ax:
            return
        s["pts"][s["grab"]] = [event.xdata, event.ydata]
        s["genome"] = None
        draw()

    def release(event):
        if s["grab"] is None:
            return
        s["grab"] = None
        recheck()
        draw()

    def undo(event):
        if s["pts"]:
            s["pts"].pop()
            recheck()
            draw()

    def clear(event):
        s["pts"].clear()
        recheck()
        draw()

    def done(event):
        if s["genome"] is None:
            s["msg"], s["tone"] = (s["msg"] if len(s["pts"]) == N else f"Place all {N} points first."), "bad"
            return draw()
        if car is not None:
            config.CAR = car()
        f, why = steer.drive(s["genome"])
        if f is None:
            s["msg"], s["tone"] = f"The car can't drive this one ({why}). Adjust a point and try again.", "bad"
            return draw()
        log(f"Starting from a {'random' if mode == 'random' else 'drawn'} track.")
        plt.close(fig)
        on_done(s["genome"])

    def make(rect, label):
        b = Button(fig.add_axes(rect), label, color=THEME["white"], hovercolor=THEME["white2"])
        b.label.set_fontsize(9)
        for sp in b.ax.spines.values():
            sp.set_color(THEME["line"])
        return b

    def shuffle(event):
        s["pts"] = [list(p) for p in random_shape(rng)]
        recheck()
        draw()

    done_b = make([0.64, 0.31, 0.345, 0.06], "Start designing")
    done_b.label.set_fontweight("bold")
    undo_b = make([0.64, 0.235, 0.112, 0.05], "Undo point")
    random_b = make([0.7565, 0.235, 0.112, 0.05], "Random")
    clear_b = make([0.873, 0.235, 0.112, 0.05], "Clear")
    back_b = make([0.64, 0.17, 0.345, 0.05], back)
    done_b.on_clicked(done)
    undo_b.on_clicked(undo)
    random_b.on_clicked(shuffle)
    clear_b.on_clicked(clear)
    back_b.on_clicked(lambda e: plt.close(fig))
    fig._keep = [done_b, undo_b, random_b, clear_b, back_b]
    fig._draw = s                      # for tests
    for ev, fn in [("button_press_event", press), ("motion_notify_event", move), ("button_release_event", release)]:
        fig.canvas.mpl_connect(ev, fn)
    recheck()
    draw()
    return fig
