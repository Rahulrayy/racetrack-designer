"""steering window started by scripts/steer.py .. pick a start then edit or steer one step at a time

header ... the app name .. the car .... and the step you are on
trail .... the steps so far like Monza -> more G -> more G -> more hairpins ...... click any step to go back to it
left ..... the current track drawn as a road with its marks ...... drag the green points to edit it
  ..... re-driven in about 1 s
middle ... its numbers ...... the five you can steer marked .. with the change from the step before
right .... an Explore button and its progress bar .. and per axis a more and a less button .... Explore runs a
  small MAP-Elites search around the current track for about 20 s in coconut/steer.py .... one search
  answers all ten buttons and each button then shows how many styles moved its way like more G 42
bottom .. a buttons options 4 at a time with < > to page through all of them ..... every style that moved
  that way with the least change elsewhere first .... each with what changed ...... click one to take it and
  it becomes the next step ... explore again from there when you like
status bar .... what just happened and what to do next
save trail writes the trail to data/steer/ .. a .json with every step and a picture
open ...... a saved trail or an exported track to carry on from .... coconut/track_io.py
export track writes the current track to data/steer/ as a centreline csv .... x y every 5 m and the width
  each side in the TUM racetrack-database format ..... its 10 control points ... and a Speed Dreams
  track folder that goes straight into Speed Dreams if it is installed in the project folder
"""
import re
import textwrap
import time
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.widgets import Button
from coconut import config, draw_window, simulate, speed_dreams, steer, track_io, tracks, validity, view
from coconut.view import THEME

BUDGET_S = 20
GRAB_PX = 15
SHORT = {"braking_zones": "Zones", "peak_g": "Peak G", "near_peak_g": "Near peak", "straights": "Straights",
         "hairpins": "Hairpins"}
NAMES = {"braking_zones": "Braking zones", "peak_g": "Peak G", "near_peak_g": "Near peak G",
         "straights": "Straights", "hairpins": "Hairpins"}


def fmt(k, v):
    # eg peak_g 1.949 -> 1.95 .. near_peak_g 0.021 -> 2.1% ..... hairpins 2 -> 2
    if k == "peak_g":
        return f"{v:.2f}"
    if k == "near_peak_g":
        return f"{v:.1%}"
    return f"{v:.0f}"


def change_rows(f0, f, key):
    # the asked axis first then any other that changed by half a unit or more .. eg peak G 1.95 2.07 True
    rows = []
    for k in [key] + [k for k in SHORT if k != key]:
        if k == key or abs(f[k] - f0[k]) >= steer.units()[k] / 2:
            rows.append((SHORT[k], fmt(k, f0[k]), fmt(k, f[k]), k == key))
    return rows + [("Quality", f"{f0['quality']:.0f}", f"{f['quality']:.0f}", False)]


def changes(f0, f, key):
    # the same as text .. eg peak G    1.95 -> 2.07
    return "\n".join(f"{a:<9} {b} -> {c}" for a, b, c, _ in change_rows(f0, f, key))


def paint(b, face, text, edge=None):
    # recolour a matplotlib Button ...... no hover change so the colours stay plain
    b.color = b.hovercolor = face
    b.ax.set_facecolor(face)
    b.label.set_color(text)
    for sp in b.ax.spines.values():
        sp.set_color(edge or THEME["line"])


def make_button(fig, rect, label, size=8.5):
    b = Button(fig.add_axes(rect), label)
    b.label.set_fontsize(size)
    paint(b, THEME["white"], THEME["ink"])
    return b


def cursor(fig, hand):
    # a pointing hand over things you can click .... silently nothing on backends without cursors
    try:
        from matplotlib.backend_tools import Cursors
        fig.canvas.set_cursor(Cursors.HAND if hand else Cursors.POINTER)
    except Exception:
        pass


def title(fig, text):
    try:
        fig.canvas.manager.set_window_title(text)
    except Exception:
        pass


def shape_check(genome):
    # the 10 points as dragged ... not yet 4 km -> ok and why and the problem spots in the same coordinates
    # as the points so the window can ring them
    g = tracks.normalise(genome)
    line = tracks.centreline(g)
    ok, why, where = validity.explain(line)
    m = genome.mean(axis=0)
    k = np.linalg.norm(g) / max(np.linalg.norm(genome - m), 1e-9)  # normalise scaled by k around the middle
    return ok, why, (line[where] / k + m) if where else np.empty((0, 2))


def furthest_valid(genome, i, start, steps=8):
    # point i moved from start to where it is now ...... the share of the way it can go and stay valid
    # 1 all the way .. 0 not at all ...... a binary search along the drag
    end, lo, hi = genome[i].copy(), 0.0, 1.0
    g = genome.copy()
    for _ in range(steps):
        mid = (lo + hi) / 2
        g[i] = start + (end - start) * mid
        lo, hi = (mid, hi) if shape_check(g)[0] else (lo, mid)
    return lo


def drive_steps(steps):
    # loaded steps -> a trail driven with the car in use ...... stops at the first step that doesnt drive
    trail = []
    for k, st in enumerate(steps):
        f, why = steer.drive(st["genome"])
        if f is None:
            return trail, f"step {k + 1} ({st['how']}) doesn't drive with this car: {why}"
        trail.append({"genome": st["genome"], "feel": f, "how": st["how"]})
    return trail, ""


def open_file(path):
    # a file -> name and steps or None and why .... for the start screen and the Open button
    try:
        return track_io.load(path), ""
    except ValueError as e:
        return None, f"Couldn't open {Path(path).name}: {e}."


CARS = {"FE": ("Formula E", "Electric, 225 km/h", "Up to ~2 G"),
        "F1": ("Formula 1", "~300 km/h", "5-6 G in corners"),
        "STOCK": ("Stock car", "Petrol, ~220 km/h", "~1.8 G"),
        "SD360": ("Cavallo 360", "Speed Dreams car, ~280 km/h", "~1.6 G")}


def sketch(a, points, closed_line=True, numbers=False):
    # a 10 sided polygon dashed with its smooth track over it ...... for the custom and random cards
    p = np.asarray(points, float)
    poly = np.vstack((p, p[:1]))
    a.plot(poly[:, 0], poly[:, 1], color=THEME["muted"], lw=1, ls=(0, (3, 3)), zorder=1)
    if closed_line:
        line, _ = tracks.dense_spline(p)
        a.plot(line[:, 0], line[:, 1], color=THEME["ink"], lw=1.8, zorder=2)
    a.scatter(p[:, 0], p[:, 1], s=70 if numbers else 30, color=THEME["green"], ec=THEME["white"], lw=1, zorder=3)
    if numbers:
        for k, (x, y) in enumerate(p):
            a.text(x, y, str(k + 1), fontsize=6, color=THEME["white"], ha="center", va="center", zorder=4)


def choose_start(on_pick, car=None, ask=None):
    # the start screen .... a grid of circuits on the left .. make your own on the right ...... the car below
    # clicking a circuit calls on_pick with the name and the car .... eg Monza and F1
    # Custom track and Random track generator open the drawing window ...... it calls on_pick with Custom or
    # Random the car and one step ..... Open a saved track calls it with the files name the car and its steps
    # ask picks the file .. a file dialog unless a test passes its own
    view.use_font()
    names = steer.starts()
    fig = plt.figure(figsize=(15, 9), facecolor=THEME["white2"])
    title(fig, "Racetrack Co-designer")
    fig.text(0.015, 0.955, "Racetrack Co-designer", fontsize=13, fontweight="bold", color=THEME["green"],
             va="center")
    fig.text(0.015, 0.92, "Choose a car at the bottom, then pick a circuit or make your own track. "
             "Every track is 10 points and 4 km.", fontsize=9, color=THEME["muted"], va="center")
    sel = {"car": car or config.CAR}
    hot = {"ax": None}

    # circuits ...... as many columns as keep the cards near square
    fig.text(0.015, 0.875, "Start from a circuit", fontsize=10, fontweight="bold", va="center")
    cols = 3 if len(names) <= 9 else 4 if len(names) <= 16 else 5 if len(names) <= 20 else 6
    rows = int(np.ceil(len(names) / cols))
    gap, x0, y0, w_all, h_all = 0.008, 0.015, 0.31, 0.67, 0.545
    w, h = (w_all - gap * (cols - 1)) / cols, (h_all - gap * (rows - 1)) / rows
    spot = {}
    for k, name in enumerate(names):
        r, c = divmod(k, cols)
        a = fig.add_axes([x0 + c * (w + gap), y0 + h_all - (r + 1) * h - r * gap, w, h])
        view.style_card(a)
        a.set_aspect("auto")  # equal by hand ...... the card keeps its size and the track fills it
        half = 0.65 * (w * fig.get_figwidth()) / (h * fig.get_figheight())
        a.set_xlim(-half, half)
        a.set_ylim(-0.66, 0.64)
        line = tracks.centreline(steer.start_genome(name))
        line = line - (line.max(axis=0) + line.min(axis=0)) / 2
        span = np.ptp(line, axis=0)
        line = line * min(1.7 * half / span[0], 0.98 / span[1]) + (0, 0.1)  # room for the name below
        closed = np.vstack((line, line[:1]))
        a.plot(closed[:, 0], closed[:, 1], color=THEME["ink"], lw=1.4, solid_capstyle="round")
        a.set_title(name, fontsize=8.5 if rows <= 3 else 7.5, y=0.0, pad=4, color=THEME["ink"])
        spot[a] = name

    # make your own ...... three cards stacked in a narrow column .. a small sketch and a title each
    fig.text(0.7, 0.875, "Or make your own", fontsize=10, fontweight="bold", va="center")
    cards, owner = {}, {}
    for key, rect, head in [("custom", [0.7, 0.655, 0.285, 0.2], "Custom track"),
                            ("random", [0.7, 0.445, 0.285, 0.2], "Random track\ngenerator"),
                            ("open", [0.7, 0.31, 0.285, 0.125], "Open a saved\ntrack...")]:
        a = fig.add_axes(rect)
        view.style_card(a)
        a.set_aspect("auto")
        a.set_xlim(0, 1)
        a.set_ylim(0, 1)
        a.text(0.42, 0.5, head, fontsize=10, fontweight="bold", va="center", linespacing=1.3)
        cards[key] = a
        # the sketch in its own square axes on the left ...... clicks on it count as the card
        x, y, w, h = rect
        sk = fig.add_axes([x + 0.006, y + 0.012, 0.106, h - 0.024])
        sk.axis("off")
        sk.set_xlim(0, 100)
        sk.set_ylim(0, 100)
        sk.set_aspect("equal", adjustable="box")
        owner[sk] = a
        if key == "custom":
            t = np.arange(draw_window.N) * 2 * np.pi / draw_window.N
            hand = np.column_stack((50 + 38 * np.cos(t) * [1, 1.1, .8, 1, 1.2, 1, .9, .7, 1, 1.1],
                                    50 + 36 * np.sin(t) * [1, .9, 1.2, 1, .8, 1, 1.1, 1, .9, 1]))
            sketch(sk, hand[:7], closed_line=False, numbers=True)  # half drawn ....... 7 of 10 placed
        elif key == "random":
            sketch(sk, draw_window.random_shape(np.random.default_rng(7)))
        else:
            sk.add_patch(Rectangle((22, 12), 56, 76, fc=THEME["white"], ec=THEME["muted"], lw=1.2))
            for yy in (68, 54, 40):
                sk.plot([32, 68], [yy, yy], color=THEME["line"], lw=2)

    err = fig.text(0.985, 0.298, "", fontsize=7.5, ha="right", va="top")  # why a file didnt open

    # cars ...... four cards ... the chosen one filled green
    fig.text(0.015, 0.255, "Car", fontsize=10, fontweight="bold", va="center")
    fig.text(0.06, 0.255, "Drives every lap and sets what the numbers mean", fontsize=8, color=THEME["muted"],
             va="center")
    cars = {}
    cw = (0.97 - 3 * 0.012) / 4
    for k, key in enumerate(CARS):
        a = fig.add_axes([0.015 + k * (cw + 0.012), 0.03, cw, 0.195])
        a.set_xlim(0, 1)
        a.set_ylim(0, 1)
        cars[a] = key

    def paint_cars():
        for a, key in cars.items():
            on = key == sel["car"]
            a.clear()
            a.set_xlim(0, 1)
            a.set_ylim(0, 1)
            view.style_card(a, face=THEME["green"] if on else (THEME["green2"] if a is hot["ax"] else None),
                            edge=THEME["green"] if on or a is hot["ax"] else None)
            a.set_aspect("auto")
            ink, soft = (THEME["white"], THEME["white"]) if on else (THEME["ink"], THEME["muted"])
            name, line1, line2 = CARS[key]
            a.text(0.07, 0.72, name, fontsize=12, fontweight="bold", color=ink, va="center")
            a.text(0.07, 0.42, line1, fontsize=8, color=soft, va="center")
            a.text(0.07, 0.24, line2, fontsize=8, color=soft, va="center")
            a.text(0.93, 0.72, "Selected" if on else "Select", fontsize=7.5, color=soft, va="center", ha="right",
                   fontweight="bold" if on else "normal")
            circle_x, circle_y = 0.93, 0.24
            a.plot([circle_x], [circle_y], "o", ms=11, mfc=THEME["white"] if on else "none",
                   mec=THEME["white"] if on else THEME["muted"], mew=1.3)
            if on:
                a.plot([circle_x], [circle_y], "o", ms=5, color=THEME["green"])

    def open_saved():
        path = (ask or (lambda: track_io.ask_path(fig)))()
        if not path:
            return
        got, why = open_file(path)
        if got is None:
            err.set_text(textwrap.fill(textwrap.shorten(why, 140, placeholder=" ..."), 48))
            return fig.canvas.draw_idle()
        shut_drawing()
        on_pick(got[0], sel["car"], got[1])

    def shut_drawing():
        # a drawing window left open would start a second steering window ...... and could switch the car under it
        if getattr(fig, "_drawing", None) is not None:
            plt.close(fig._drawing)
            fig._drawing = None

    def make_own(mode):
        name = "Custom" if mode == "draw" else "Random"
        shut_drawing()  # one drawing window at a time
        fig._drawing = draw_window.open_draw(
            lambda g: on_pick(name, sel["car"], [{"how": name, "genome": g}]), car=lambda: sel["car"], mode=mode)
        maximise(fig._drawing)
        try:
            fig._drawing.show()
        except Exception:
            pass

    def click(event):
        a = owner.get(event.inaxes, event.inaxes)
        if a in spot:
            shut_drawing()
            on_pick(spot[a], sel["car"])
        elif a in cars:
            sel["car"] = cars[a]
            paint_cars()
            fig.canvas.draw_idle()
        elif a is cards["custom"]:
            make_own("draw")
        elif a is cards["random"]:
            make_own("random")
        elif a is cards["open"]:
            open_saved()

    clickable = set(spot) | set(cards.values())

    def hover(event):
        a = owner.get(event.inaxes, event.inaxes)
        a = a if (a in clickable or a in cars) else None
        if a is hot["ax"]:
            return
        was, hot["ax"] = hot["ax"], a
        for b in (was, a):
            if b in clickable:
                view.style_card(b, face=THEME["green2"] if b is a else None, edge=THEME["green"] if b is a else None)
                b.set_aspect("auto")
        if was in cars or a in cars:
            paint_cars()
        cursor(fig, a is not None)
        fig.canvas.draw_idle()

    paint_cars()
    fig.canvas.mpl_connect("button_press_event", click)
    fig.canvas.mpl_connect("motion_notify_event", hover)
    fig._cars = {key: a for a, key in cars.items()}  # for tests
    fig._cards = cards
    fig._car = lambda: sel["car"]
    return fig


def open_steering(name, pool, budget_s=BUDGET_S, save_dir=None, log=print, steps=None, ask=None):
    # pool is a worker pool made once by the caller ... making one per step would eat seconds of every 40
    # steps starts from an opened file instead of a named start .. each a how and a genome .. driven again here
    # ask picks a file for the Open button .... a file dialog unless a test passes its own
    view.use_font()
    opened = steps is not None
    if not opened:
        steps = [{"how": name, "genome": steer.start_genome(name)}]
    trail, why = drive_steps(steps)
    if not trail:
        raise ValueError(f"{name} doesn't drive: {why}")
    s = {"trail": trail, "genome": trail[-1]["genome"].copy(), "grab": None,
         "explore": None, "view": None, "picks": [], "page": 0, "tone": "info", "hot": None, "hot_pt": None,
         "msg": (f"Opened {name}: {len(trail)} step{'s' if len(trail) > 1 else ''}." if opened
                 else f"Started from {name}.")
         + (f" {why}, so the trail stops before it." if why else "")}

    fig = plt.figure(figsize=(15, 9), facecolor=THEME["white2"])
    title(fig, f"Racetrack Co-designer - {name}")
    # the first seven axes in this order .. tests find the track as axes[1] and the first option as axes[3]
    trail_ax = fig.add_axes([0.015, 0.8, 0.97, 0.13])
    ax = fig.add_axes([0.015, 0.31, 0.45, 0.475])
    info = fig.add_axes([0.475, 0.31, 0.19, 0.475])
    pick_axs = [fig.add_axes([0.015 + k * 0.2437, 0.075, 0.2363, 0.175]) for k in range(steer.N_PICKS)]
    thumbs = [fig.add_axes([0.02 + k * 0.2437, 0.085, 0.085, 0.155]) for k in range(steer.N_PICKS)]
    for a in [trail_ax, ax, info] + pick_axs:
        view.style_card(a)
    for a in [info] + pick_axs:
        a.set_aspect("auto")
    for a in thumbs:
        a.axis("off")
    status = fig.add_axes([0.015, 0.015, 0.97, 0.045])
    view.style_card(status)
    status.set_aspect("auto")
    prog = fig.add_axes([0.68, 0.7, 0.305, 0.006])
    prog.axis("off")
    fig.text(0.015, 0.963, "Racetrack Co-designer", fontsize=12, fontweight="bold", color=THEME["green"],
             va="center")
    head_r = fig.text(0.985, 0.963, "", fontsize=9, color=THEME["muted"], va="center", ha="right")
    opt_t = fig.text(0.015, 0.275, "", fontsize=9, va="center")
    opt_n = fig.text(0.893, 0.275, "", fontsize=8.5, color=THEME["muted"], va="center", ha="right")

    def now():
        return s["trail"][-1]

    def say(msg, tone="info"):
        s["msg"], s["tone"] = msg, tone

    def fit_x(a, x0, y0, y1):
        # equal aspect without the axes moving ...... x runs right from x0 as far as the box is wide
        bb = a.get_position()
        w, h = bb.width * fig.get_figwidth(), bb.height * fig.get_figheight()
        a.set_ylim(y0, y1)
        a.set_xlim(x0, x0 + (y1 - y0) * w / h)
        a.set_aspect("auto")

    def draw_trail():
        trail_ax.clear()
        view.style_card(trail_ax)
        n = len(s["trail"])
        fit_x(trail_ax, -0.6, -1.12, 0.62)
        for k, step in enumerate(s["trail"]):
            last = k == n - 1
            if last:
                trail_ax.add_patch(Rectangle((k - 0.47, -1.07), 0.94, 1.64, fc="none", ec=THEME["green"], lw=1.2))
            view.draw_track(trail_ax, step["genome"], k, 0.05, 0.7, THEME["ink"] if last else THEME["muted"],
                            lw=1.6 if last else 1)
            trail_ax.text(k, -0.42, textwrap.fill(textwrap.shorten(step["how"], 22, placeholder="..."), 12),
                          ha="center", va="top", fontsize=6.5, linespacing=1.1,
                          color=THEME["green"] if last else THEME["muted"], fontweight="bold" if last else "normal")
            if k:
                trail_ax.text(k - 0.5, 0.05, ">", ha="center", va="center", fontsize=8, color=THEME["muted"])
        trail_ax.text(0.995, 0.92, "Steps (click one to go back)", transform=trail_ax.transAxes, fontsize=7.5,
                      color=THEME["muted"], ha="right", va="top")

    def draw_main():
        ax.clear()
        view.style_card(ax)
        c = tracks.centreline(s["genome"])
        s["line"] = view.draw_road(ax, c)
        view.draw_marks(ax, c, now()["feel"])
        s["dots"] = ax.scatter(*s["genome"].T, s=60, color=THEME["green"], ec=THEME["white"], lw=1.2, zorder=8)
        s["ring"] = ax.scatter([], [], s=520, facecolor="none", edgecolor=THEME["ink"], lw=1.6, zorder=9)
        span = np.ptp(c, axis=0).max()
        ax.set_xlim(c[:, 0].min() - 0.1 * span, c[:, 0].max() + 0.1 * span)
        ax.set_ylim(c[:, 1].min() - 0.2 * span, c[:, 1].max() + 0.14 * span)  # room for the title and legend
        ax.text(0.02, 0.975, "Track", transform=ax.transAxes, fontsize=9, fontweight="bold", va="top")
        ax.text(0.98, 0.975, "Drag the green points to edit. Checked as you drag.", transform=ax.transAxes,
                fontsize=7.5,
                color=THEME["muted"], va="top", ha="right")

    def draw_info():
        info.clear()
        view.style_card(info)
        info.set_aspect("auto")
        info.set_xlim(0, 1)
        info.set_ylim(0, 1)
        f, prev = now()["feel"], (s["trail"][-2]["feel"] if len(s["trail"]) > 1 else None)
        info.text(0.07, 0.975, "Stats", fontsize=9, fontweight="bold", va="top")
        y = 0.88
        for row in view.feel_rows(f):
            if row is None:
                y -= 0.035
                continue
            label, value, key = row
            info.text(0.07, y, label, fontsize=8, va="center", color=THEME["ink"] if key else THEME["muted"])
            info.text(0.93, y, value, fontsize=8, va="center", ha="right",
                      color=THEME["green"] if key else THEME["ink"], fontweight="bold" if key else "normal")
            if key and prev is not None and abs(f[key] - prev[key]) > 1e-9:
                d = f[key] - prev[key]
                txt = f"{d:+.1%}" if key == "near_peak_g" else f"{d:+.2f}" if key == "peak_g" else f"{d:+.0f}"
                info.text(0.68, y, txt, fontsize=7, color=THEME["muted"], va="center", ha="right")
            y -= 0.06

    def draw_status():
        status.clear()
        view.style_card(status)
        status.set_aspect("auto")
        status.set_xlim(0, 1)
        status.set_ylim(0, 1)
        prefix = {"bad": "Error: ", "warn": "Note: "}.get(s["tone"], "")
        text = textwrap.shorten(prefix + " ".join(s["msg"].split()), 175, placeholder=" ...")
        status.text(0.01, 0.5, text, fontsize=8.5, va="center",
                    color=THEME["green"] if s["tone"] == "good" else THEME["ink"],
                    fontweight="bold" if s["tone"] == "bad" else "normal")

    def on_page():
        # the options on screen ..... 4 of the buttons whole list ... eg options 5-8 of 17
        n = steer.N_PICKS
        s["page"] = min(s["page"], max(len(s["picks"]) - 1, 0) // n)
        return s["picks"][s["page"] * n:(s["page"] + 1) * n]

    def draw_picks():
        shown, first = on_page(), s["page"] * steer.N_PICKS
        for k, (a, t) in enumerate(zip(pick_axs, thumbs)):
            a.clear()
            t.clear()
            t.axis("off")
            hot = s["hot"] == k
            view.style_card(a, edge=THEME["green"] if hot else None)
            a.set_aspect("auto")
            a.set_xlim(0, 1)
            a.set_ylim(0, 1)
            if k < len(shown):
                p = shown[k]
                view.draw_track(t, p["genome"], 0, 0, 1, THEME["green"] if hot else THEME["ink"], lw=1.4)
                t.set_xlim(-0.58, 0.58)
                t.set_ylim(-0.58, 0.58)
                t.set_aspect("equal", adjustable="box")
                a.text(0.40, 0.88, f"Option {first + k + 1}", fontsize=8.5, fontweight="bold", va="top")
                y = 0.7
                for label, before, after, main in change_rows(now()["feel"], p["feel"], s["view"][0])[:7]:
                    col = THEME["green"] if main else THEME["ink"] if label != "Quality" else THEME["muted"]
                    a.text(0.40, y, label, fontsize=7.5, color=col, va="center")
                    a.text(0.97, y, f"{before} > {after}", fontsize=7.5, color=col, va="center", ha="right",
                           fontweight="bold" if main else "normal")
                    y -= 0.105
            elif k == 0:
                a.text(0.5, 0.5, "Explore, then pick\na direction", fontsize=8, color=THEME["muted"],
                       ha="center", va="center")
        if s["picks"]:
            key, sign = s["view"]
            pages = (len(s["picks"]) - 1) // steer.N_PICKS + 1
            opt_t.set_text(f"Options: {steer.WORDS[key][0 if sign > 0 else 1]}   "
                           f"({first + 1}-{first + len(shown)} of {len(s['picks'])}, least change elsewhere first)")
            opt_n.set_text(f"Page {s['page'] + 1}/{pages}")
        else:
            opt_t.set_text("Options")
            opt_n.set_text("")
        opt_t.set_fontweight("bold")

    def page(step):
        def flip(event):
            if s["picks"]:
                pages = (len(s["picks"]) - 1) // steer.N_PICKS + 1
                s["page"] = (s["page"] + step) % pages  # wraps round ..... last page -> first
                draw_picks()
                fig.canvas.draw_idle()
        return flip

    def label_buttons():
        # counts only once this track has been explored or while it is being explored
        st = s["explore"]
        n = steer.counts(st) if st else {}
        for b, (key, sign) in zip(buttons, directions):
            word = steer.WORDS[key][0 if sign > 0 else 1]
            b.label.set_text(f"{word} ({n[(key, sign)]})" if st else word)
            if s["view"] == (key, sign):
                paint(b, THEME["green"], THEME["white"], THEME["green"])
            elif st is not None and n[(key, sign)] > 0:
                paint(b, THEME["green2"], THEME["ink"], THEME["green2"])
            else:
                paint(b, THEME["white2"], THEME["muted"])
        for t, a in zip(captions, config.axes()):
            t.set_text(f"{NAMES[a['key']]}  {fmt(a['key'], now()['feel'][a['key']])}")
        running = st is not None and not st["done"]
        go.label.set_text(f"Exploring ... {time.perf_counter() - st['t0']:.0f}/{budget_s} s" if running else
                          f"Explore again ({budget_s} s)" if st else f"Explore around this track ({budget_s} s)")
        prog.clear()
        prog.axis("off")
        prog.set_xlim(0, 1)
        prog.set_ylim(0, 1)
        prog.barh(0.5, 1, height=1, color=THEME["line"])
        if st is not None:
            prog.barh(0.5, 1.0 if st["done"] else min((time.perf_counter() - st["t0"]) / budget_s, 1.0),
                      height=1, color=THEME["green"])
        head_r.set_text(f"{simulate.CARS[config.CAR]['name']}  |  Step {len(s['trail'])}: {now()['how']}")

    def redraw():
        draw_trail()
        draw_main()
        draw_info()
        draw_picks()
        label_buttons()
        draw_status()
        fig.canvas.draw_idle()

    # exploring only when Explore is clicked ... a small MAP-Elites around the current track .... batches in
    # the pool polled by a timer so the window stays usable and the button counts grow as it goes
    def explore(event=None):
        if s["explore"] is not None and not s["explore"]["done"]:
            say("Already exploring.", "warn")
            return redraw()
        st = steer.begin(now()["genome"], now()["feel"])
        st.update(rng=np.random.default_rng(int(time.time())), t0=time.perf_counter(), done=False)
        now()["map"] = st
        s.update(explore=st, view=None, picks=[], page=0)
        submit(st)
        st["timer"] = fig.canvas.new_timer(interval=250)
        st["timer"].add_callback(poll)
        st["timer"].start()
        say("Exploring around this track ... the more / less buttons fill up as styles are found.")
        log(s["msg"])
        redraw()

    def stop():
        st = s["explore"]
        if st is not None and not st["done"] and "timer" in st:
            st["timer"].stop()
            st["stopped"] = True

    def arrive():
        # the current track changed ... stop any exploring ...... a step explored before keeps its map when going back
        stop()
        st = now().get("map")
        s.update(explore=st if st is not None and st["done"] else None, view=None, picks=[], page=0)

    def submit(st):
        st["job"] = pool.map_async(steer.evaluate, steer.jobs(st, st["rng"], config.N_WORKERS))
        st["sent"] = time.perf_counter()

    def poll():
        st = s["explore"]
        if st is None or st.get("stopped"):
            return
        if not st["job"].ready():
            # between batches ... just keep the clock on the Explore button ticking once a second
            sec = int(time.perf_counter() - st["t0"])
            if sec != st.get("shown"):
                st["shown"] = sec
                label_buttons()
                fig.canvas.draw_idle()
            return
        steer.apply(st, st["job"].get())
        now_t = time.perf_counter()
        took, batch = now_t - st["t0"], now_t - st["sent"]
        if took + batch <= budget_s:  # only start a batch that can finish inside the budget
            submit(st)
            say(f"Exploring {took:.0f}/{budget_s} s: {steer.report(st)}")
        else:
            st["timer"].stop()
            st["done"] = True
            say(f"Explored in {took:.0f} s: {steer.report(st)}. Press a more / less button to see its options.",
                "good")
        log(s["msg"])
        if s["view"]:  # options on screen grow with the map
            s["picks"] = steer.options(st, *s["view"], k=None)
        draw_picks()
        label_buttons()
        draw_status()
        fig.canvas.draw_idle()

    def show(key, sign):
        def pressed(event):
            st = s["explore"]
            word = steer.WORDS[key][0 if sign > 0 else 1]
            if st is None:
                say(f"Click Explore first: it finds the options for every button at once ({budget_s} s).", "warn")
                return redraw()
            s["view"], s["picks"], s["page"] = (key, sign), steer.options(st, key, sign, k=None), 0
            if not s["picks"]:
                say(f"Nothing found yet for \u201c{word}\u201d; still exploring." if not st["done"] else
                    f"Nothing moved that way (\u201c{word}\u201d). Try another button, edit, or explore again.", "warn")
            else:
                say(f"{len(s['picks'])} options for \u201c{word}\u201d. Click one to take it, or use < > to see more.")
            redraw()
        return pressed

    def take(genome, f, how):
        s["trail"].append({"genome": genome, "feel": f, "how": how})
        s["genome"] = genome.copy()
        arrive()
        say("Click Explore to find options from here, or edit it.")

    def pick_at(event):
        # which option card a mouse event is over ...... the card or its thumbnail
        for k, (a, t) in enumerate(zip(pick_axs, thumbs)):
            if event.inaxes is a or event.inaxes is t:
                return k
        return None

    # clicks .... the trail goes back ...... options take one .... handles start a drag
    def press(event):
        if event.inaxes is trail_ax and event.xdata is not None:
            k = int(round(event.xdata))
            if 0 <= k < len(s["trail"]) - 1:
                del s["trail"][k + 1:]
                s["genome"] = now()["genome"].copy()
                arrive()
                say(f"Back at step {k + 1}. " + (
                    f"Explored before: {steer.report(s['explore'])}." if s["explore"]
                    else "Click Explore to find options."))
                redraw()
            return
        k = pick_at(event)
        if k is not None and k < len(on_page()):
            p, (key, sign) = on_page()[k], s["view"]
            s["hot"] = None
            take(p["genome"], p["feel"], steer.WORDS[key][0 if sign > 0 else 1])
            return redraw()
        if event.inaxes is not ax or event.button != 1:
            return
        px = ax.transData.transform(s["genome"])
        d = np.hypot(*(px - (event.x, event.y)).T)
        s["grab"] = int(np.argmin(d)) if d.min() < GRAB_PX else None

    def hover(event):
        # highlight the option card or control point under the mouse ....... the hand cursor over anything clickable
        k = pick_at(event)
        k = k if k is not None and k < len(on_page()) else None
        if k != s["hot"]:
            s["hot"] = k
            draw_picks()
            fig.canvas.draw_idle()
        pt = None
        if event.inaxes is ax and "dots" in s:
            d = np.hypot(*(ax.transData.transform(s["genome"]) - (event.x, event.y)).T)
            pt = int(np.argmin(d)) if d.min() < GRAB_PX else None
        if pt != s["hot_pt"]:
            s["hot_pt"] = pt
            s["dots"].set_sizes([130 if i == pt else 60 for i in range(len(s["genome"]))])
            fig.canvas.draw_idle()
        trail_hit = event.inaxes is trail_ax and event.xdata is not None and \
            0 <= int(round(event.xdata)) < len(s["trail"]) - 1
        cursor(fig, k is not None or pt is not None or trail_hit)

    def move(event):
        if s["grab"] is None:
            return hover(event)
        if event.inaxes is not ax:
            return
        s["genome"][s["grab"]] = event.xdata, event.ydata
        pts = steer.spline(s["genome"])
        closed = np.vstack((pts, pts[:1]))
        s["line"].set_data(closed[:, 0], closed[:, 1])
        s["dots"].set_offsets(s["genome"])
        t = time.perf_counter()
        if t - s.get("checked", 0) > 0.06:  # the check takes ~10-20 ms .. not on every mouse move
            s["checked"] = t
            ok, why, spots = shape_check(s["genome"])
            s["line"].set_color(THEME["ink"] if ok else THEME["muted"])
            s["line"].set_linestyle("-" if ok else (0, (4, 3)))
            s["ring"].set_offsets(spots)
            say("Valid here. Release to re-drive it." if ok else
                f"Not valid here: {why} (ringed). Release and the point stops at the last valid spot.",
                "info" if ok else "warn")
            draw_status()
        fig.canvas.draw_idle()

    def release(event):
        if s["grab"] is None:
            return
        i, s["grab"] = s["grab"], None
        s["ring"].set_offsets(np.empty((0, 2)))
        if np.allclose(s["genome"], now()["genome"]):  # a click on a point with no drag
            return
        t = time.perf_counter()
        start = now()["genome"]
        ok, why, _ = shape_check(s["genome"])
        part = 1.0 if ok else furthest_valid(s["genome"], i, start[i])
        if part < 0.05:
            s["genome"] = now()["genome"].copy()
            say(f"That edit doesn't work ({why}), put back.", "bad")
            return redraw()
        s["genome"][i] = start[i] + (s["genome"][i] - start[i]) * part
        g = tracks.normalise(s["genome"])
        f, drove = steer.drive(g)
        if f is None:
            s["genome"] = now()["genome"].copy()
            say(f"That edit doesn't work ({drove}), put back.", "bad")
        else:
            took = time.perf_counter() - t
            take(g, f, "edit")
            say((f"Edited and re-driven in {took:.1f} s." if ok else
                 f"Moved {part:.0%} of the way: further was not valid ({why}). Re-driven in {took:.1f} s.")
                + " Click Explore to find options from here.", "good" if ok else "warn")
        redraw()

    def where():
        # data/steer/monza_20261203_164500 ...... the start name made safe for a file name
        out = Path(save_dir or config.DATA_DIR / "steer")
        out.mkdir(parents=True, exist_ok=True)
        safe = re.sub(r"[^a-z0-9]+", "-", s["trail"][0]["how"].lower()).strip("-") or "track"
        return out, out / f"{safe}_{time.strftime('%Y%m%d_%H%M%S')}"

    def guarded(fn):
        # a failing save or export says why in the status line instead of failing silently
        def run(event):
            try:
                fn(event)
            except Exception as e:
                say(f"{fn.__name__.capitalize()} failed: {type(e).__name__}: {e}", "bad")
                log(s["msg"])
                redraw()
        run.__name__ = fn.__name__
        return run

    @guarded
    def save(event):
        out, stem = where()
        path = track_io.save(s["trail"], stem)  # the steps only not their maps
        fig.savefig(stem.with_suffix(".png"), dpi=90, facecolor=fig.get_facecolor())
        say(f"Saved {len(s['trail'])} steps to {path.name} and .png in {out}. Open it later from the start "
            f"screen or with Open...", "good")
        redraw()

    @guarded
    def open_track(event):
        path = (ask or (lambda: track_io.ask_path(fig, save_dir)))()
        if not path:
            return
        got, why = open_file(path)
        if got is None:
            say(why, "bad")
            return redraw()
        trail, why = drive_steps(got[1])
        if not trail:
            say(f"Couldn't open {Path(path).name}: {why}.", "bad")
            return redraw()
        stop()
        s["trail"][:] = trail
        s["genome"] = now()["genome"].copy()
        arrive()
        say(f"Opened {Path(path).name}: {len(trail)} step{'s' if len(trail) > 1 else ''}"
            + (f". {why}, so the trail stops before it." if why else ". Edit it, or click Explore."),
            "warn" if why else "good")
        log(s["msg"])
        redraw()

    @guarded
    def export(event):
        out, stem = where()
        files = steer.export(now()["genome"], stem)
        sd_folder, _ = speed_dreams.write(now()["genome"], out, "coconut-" + stem.name.replace("_", "-"))
        # into the game too if its installed in the project folder .. not from tests which pass save_dir
        put = speed_dreams.install(sd_folder) if save_dir is None else None
        say("Exported this track: " + ", ".join(Path(f).name for f in files) + ", and "
            + (f"added it to Speed Dreams as {sd_folder.name}: building the 3D track (about 20 s), "
               f"then pick it in a race" if put else
               f"a Speed Dreams folder {sd_folder.name} (see HOW_TO.txt in it)"), "good")
        log(s["msg"])
        redraw()

    # the steering column ...... Explore at the top then a caption and a more and a less button per axis
    fig.text(0.68, 0.772, "Steer", fontsize=9, fontweight="bold", va="center")
    go = make_button(fig, [0.68, 0.712, 0.305, 0.05], "", size=9.5)
    paint(go, THEME["green"], THEME["white"], THEME["green"])
    go.label.set_fontweight("bold")
    go.on_clicked(explore)
    buttons, directions, captions = [], [], []
    for row, a in enumerate(config.axes()):
        top = 0.676 - row * 0.0605
        captions.append(fig.text(0.68, top, "", fontsize=7.5, color=THEME["muted"], va="center"))
        for col, sign in enumerate([1, -1]):
            b = make_button(fig, [0.68 + col * 0.1545, top - 0.0495, 0.1505, 0.038], steer.WORDS[a["key"]][col], size=8)
            b.on_clicked(show(a["key"], sign))
            buttons.append(b)
            directions.append((a["key"], sign))
    open_b = make_button(fig, [0.68, 0.31, 0.0985, 0.036], "Open...")
    open_b.on_clicked(open_track)
    save_b = make_button(fig, [0.7835, 0.31, 0.0985, 0.036], "Save trail")
    save_b.on_clicked(save)
    export_b = make_button(fig, [0.887, 0.31, 0.098, 0.036], "Export track")
    export_b.on_clicked(export)
    prev_b = make_button(fig, [0.905, 0.259, 0.038, 0.032], "<", size=10)
    next_b = make_button(fig, [0.947, 0.259, 0.038, 0.032], ">", size=10)
    prev_b.on_clicked(page(-1))
    next_b.on_clicked(page(1))
    fig._keep = buttons + [go, save_b, export_b, prev_b, next_b, open_b]  # matplotlib drops buttons nobody holds on to
    fig._steer = s                      # for tests

    fig.canvas.mpl_connect("close_event", lambda e: stop())
    fig.canvas.mpl_connect("resize_event", lambda e: (draw_trail(), fig.canvas.draw_idle()))
    for ev, fn in [("button_press_event", press), ("motion_notify_event", move), ("button_release_event", release)]:
        fig.canvas.mpl_connect(ev, fn)
    say(s["msg"] + " Drag a green point to edit it, or click Explore to find options for every button.")
    redraw()
    return fig


def maximise(fig):
    # open the window filling the screen so nothing falls off the right edge on a scaled display
    try:
        fig.canvas.manager.window.state("zoomed")  # Tk on Windows
    except Exception:
        try:
            fig.canvas.manager.window.showMaximized()  # Qt
        except Exception:
            pass
