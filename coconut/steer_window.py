"""steering window started by scripts/steer.py .. pick a start then edit or steer one step at a time

top ... the trail so far like Monza -> more G -> more G -> more hairpins ...... click any step to go back to it
middle ..... the current track with its marks ...... drag the orange points to edit it ..... re-driven in about 1 s
right .... its numbers and an Explore button and two buttons per axis for more and less .. Explore runs a
  small MAP-Elites search around the current track for about 40 s in coconut/steer.py .... one search
  answers all ten buttons and each button then shows how many styles moved its way like more G 42
bottom .. a buttons options 4 at a time with < > to page through all of them ..... every style that moved
  that way with the least change elsewhere first .... each with what changed ...... click one to take it and
  it becomes the next step ... explore again from there when you like
save trail writes the trail to data/steer/ .. a .pkl with every step and a picture
export track writes the current track to data/steer/ as a centreline csv .... x y every 5 m and the width
  each side in the TUM racetrack-database format ..... its 10 control points ... and a Speed Dreams
  track folder that goes straight into Speed Dreams if it is installed in the project folder
"""
import pickle
import time
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.widgets import Button, RadioButtons
from coconut import config, simulate, speed_dreams, steer, tracks, view

BUDGET_S = 40
GRAB_PX = 15
SHORT = {"braking_zones": "zones", "peak_g": "peak G", "near_peak_g": "near peak", "straights": "straights",
         "hairpins": "hairpins"}


def fmt(k, v):
    # eg peak_g 1.949 -> 1.95 .. near_peak_g 0.021 -> 2.1% ..... hairpins 2 -> 2
    if k == "peak_g":
        return f"{v:.2f}"
    if k == "near_peak_g":
        return f"{v:.1%}"
    return f"{v:.0f}"


def changes(f0, f, key):
    # the asked axis first then any other that changed by half a unit or more .. eg peak G 1.95 -> 2.07
    rows = []
    for k in [key] + [k for k in SHORT if k != key]:
        if k == key or abs(f[k] - f0[k]) >= steer.units()[k] / 2:
            rows.append(f"{SHORT[k]:<9} {fmt(k, f0[k])} -> {fmt(k, f[k])}")
    return "\n".join(rows) + f"\nquality   {f0['quality']:.0f} -> {f['quality']:.0f}"


CAR_LABELS = {"FE": "Formula E  (225 km/h, up to ~2 G)", "F1": "Formula 1  (~300 km/h, 5-6 G)",
              "STOCK": "Stock car  (petrol, ~220 km/h, ~1.8 G)",
              "SD360": "Speed Dreams Cavallo 360  (~280 km/h, ~1.6 G)"}


def choose_start(on_pick, car=None):
    # a grid of everything you can start from and the car to drive it with ..... clicking a track calls
    # on_pick with the name and the car .... eg Monza and F1
    names = steer.starts()
    cols = 7
    rows = int(np.ceil(len(names) / cols))
    fig, axs = plt.subplots(rows, cols, figsize=(14, 2.3 * rows + 1.2))
    fig.subplots_adjust(bottom=0.2)
    fig.suptitle("Pick a car below, then a starting track (real circuits squeezed into 10 points and 4 km)",
                 fontsize=12)
    keys = list(CAR_LABELS)
    pick = RadioButtons(fig.add_axes([0.06, 0.02, 0.4, 0.15]), [CAR_LABELS[k] for k in keys],
                        active=keys.index(car or config.CAR))
    fig._keep = [pick]  # matplotlib drops widgets nobody holds on to
    spot = {}
    for a, name in zip(axs.flat, names + [None] * (rows * cols - len(names))):
        a.axis("off")
        if name is None:
            continue
        view.draw_track(a, steer.start_genome(name), 0, 0, 1, "black", lw=1.5)
        a.set_title(name, fontsize=10)
        a.set_aspect("equal")
        spot[a] = name

    def click(event):
        if event.inaxes in spot:
            on_pick(spot[event.inaxes], keys[[CAR_LABELS[k] for k in keys].index(pick.value_selected)])

    fig.canvas.mpl_connect("button_press_event", click)
    return fig


def open_steering(name, pool, budget_s=BUDGET_S, save_dir=None, log=print):
    # pool is a worker pool made once by the caller ... making one per step would eat seconds of every 40
    genome = steer.start_genome(name)
    f, msg = steer.drive(genome)
    assert f is not None, f"{name} doesn't drive: {msg}"
    s = {"trail": [{"genome": genome, "feel": f, "how": name}], "genome": genome.copy(), "grab": None,
         "explore": None, "view": None, "picks": [], "page": 0, "msg": f"Started from {name}."}

    fig = plt.figure(figsize=(14, 8.3))
    trail_ax = fig.add_axes([0.02, 0.82, 0.96, 0.15])
    ax = fig.add_axes([0.02, 0.27, 0.40, 0.53])
    info = fig.add_axes([0.44, 0.27, 0.25, 0.53])
    pick_axs = [fig.add_axes([0.02 + k * 0.245, 0.01, 0.235, 0.23]) for k in range(steer.N_PICKS)]
    info.axis("off")

    def now():
        return s["trail"][-1]

    def draw_trail():
        trail_ax.clear()
        for k, step in enumerate(s["trail"]):
            last = k == len(s["trail"]) - 1
            view.draw_track(trail_ax, step["genome"], k, 0, 0.8, "black" if last else "0.45", lw=2 if last else 1)
            trail_ax.text(k, -0.55, step["how"], ha="center", va="top", fontsize=8,
                          fontweight="bold" if last else "normal")
            if k:
                trail_ax.annotate("", xy=(k - 0.45, 0), xytext=(k - 0.55, 0), arrowprops=dict(arrowstyle="->"))
        trail_ax.set_xlim(-0.6, max(len(s["trail"]), 8) - 0.4)
        trail_ax.set_ylim(-0.8, 0.5)
        trail_ax.set_aspect("equal")
        trail_ax.axis("off")
        trail_ax.set_title("Your steps (click one to go back to it)", fontsize=9, loc="left")

    def draw_main():
        ax.clear()
        c = tracks.centreline(s["genome"])
        closed = np.vstack((c, c[:1]))
        s["line"], = ax.plot(closed[:, 0], closed[:, 1], color="black", lw=2)
        s["dots"] = ax.scatter(*s["genome"].T, s=80, color="tab:orange", ec="black", lw=0.5, zorder=6)
        view.draw_marks(ax, c, now()["feel"])
        ax.plot([c[0, 0]], [c[0, 1]], "s", color="tab:green", ms=8, zorder=7)
        pad = 0.12 * np.ptp(c, axis=0).max()
        ax.set_xlim(c[:, 0].min() - pad, c[:, 0].max() + pad)
        ax.set_ylim(c[:, 1].min() - pad, c[:, 1].max() + pad)
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_title("Drag the orange points to edit; green square = start line", fontsize=9)

    def draw_info():
        info.clear()
        info.axis("off")
        msg = s["msg"].replace(", ", "\n").replace(": ", ":\n", 1)  # one count per line so it fits the column
        car = simulate.CARS[config.CAR]["name"]
        info.text(0, 1, f"Now: {now()['how']}   ({car})\n\n" + view.feel_lines(now()["feel"]) + f"\n\n{msg}",
                  va="top", fontsize=9, family="monospace")

    def on_page():
        # the options on screen ..... 4 of the buttons whole list ... eg options 5-8 of 17
        n = steer.N_PICKS
        s["page"] = min(s["page"], max(len(s["picks"]) - 1, 0) // n)
        return s["picks"][s["page"] * n:(s["page"] + 1) * n]

    def draw_picks():
        shown, first = on_page(), s["page"] * steer.N_PICKS
        for k, a in enumerate(pick_axs):
            a.clear()
            a.axis("off")
            if k < len(shown):
                p = shown[k]
                view.draw_track(a, p["genome"], 0, 0, 1, "tab:blue", lw=1.5)
                a.text(0.6, 0.45, f"option {first + k + 1}\n" + changes(now()["feel"], p["feel"], s["view"][0]),
                       va="top", fontsize=8, family="monospace")
                a.set_xlim(-0.55, 2.0)
                a.set_ylim(-0.55, 0.55)
                a.set_aspect("equal")
        if s["picks"]:
            key, sign = s["view"]
            pick_axs[0].set_title(f"{steer.WORDS[key][0 if sign > 0 else 1]}: options {first + 1}-{first + len(shown)} "
                                  f"of {len(s['picks'])} (least change elsewhere first; arrows for more). "
                                  f"Click one to take it.", fontsize=9, loc="left")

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
        running = st is not None and not st["done"]
        go.label.set_text(f"Exploring ... {time.perf_counter() - st['t0']:.0f}/{budget_s} s" if running else
                          f"Explore again ({budget_s} s)" if st else f"Explore around this track ({budget_s} s)")

    def redraw():
        draw_trail()
        draw_main()
        draw_info()
        draw_picks()
        label_buttons()
        fig.canvas.draw_idle()

    # exploring only when Explore is clicked ... a small MAP-Elites around the current track .... batches in
    # the pool polled by a timer so the window stays usable and the button counts grow as it goes
    def explore(event=None):
        if s["explore"] is not None and not s["explore"]["done"]:
            s["msg"] = "Already exploring."
            return redraw()
        st = steer.begin(now()["genome"], now()["feel"])
        st.update(rng=np.random.default_rng(int(time.time())), t0=time.perf_counter(), done=False)
        now()["map"] = st
        s.update(explore=st, view=None, picks=[], page=0)
        submit(st)
        st["timer"] = fig.canvas.new_timer(interval=250)
        st["timer"].add_callback(poll)
        st["timer"].start()
        s["msg"] = "Exploring around this track ..."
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
            s["msg"] = f"Exploring {took:.0f}/{budget_s} s: {steer.report(st)}"
        else:
            st["timer"].stop()
            st["done"] = True
            s["msg"] = f"Explored in {took:.0f} s: {steer.report(st)}. Press a button to see its options."
        log(s["msg"])
        if s["view"]:  # options on screen grow with the map
            s["picks"] = steer.options(st, *s["view"], k=None)
        draw_info()
        draw_picks()
        label_buttons()
        fig.canvas.draw_idle()

    def show(key, sign):
        def pressed(event):
            st = s["explore"]
            word = steer.WORDS[key][0 if sign > 0 else 1]
            if st is None:
                s["msg"] = f"Click Explore first: it finds the options for every button at once ({budget_s} s)."
                return redraw()
            s["view"], s["picks"], s["page"] = (key, sign), steer.options(st, key, sign, k=None), 0
            if not s["picks"]:
                s["msg"] = (f"Nothing found yet for {word}; still exploring." if not st["done"] else
                            f"Nothing moved that way ({word}). Try another button, edit, or explore again.")
            redraw()
        return pressed

    def take(genome, f, how):
        s["trail"].append({"genome": genome, "feel": f, "how": how})
        s["genome"] = genome.copy()
        arrive()
        s["msg"] = "Click Explore to find options from here, or edit it."

    # clicks .... the trail goes back ...... options take one .... handles start a drag
    def press(event):
        if event.inaxes is trail_ax and event.xdata is not None:
            k = int(round(event.xdata))
            if 0 <= k < len(s["trail"]) - 1:
                del s["trail"][k + 1:]
                s["genome"] = now()["genome"].copy()
                arrive()
                s["msg"] = f"Back at step {k + 1}. " + (
                    f"Explored before: {steer.report(s['explore'])}." if s["explore"]
                    else "Click Explore to find options.")
                redraw()
            return
        for k, a in enumerate(pick_axs):
            if event.inaxes is a and k < len(on_page()):
                p, (key, sign) = on_page()[k], s["view"]
                take(p["genome"], p["feel"], steer.WORDS[key][0 if sign > 0 else 1])
                return redraw()
        if event.inaxes is not ax or event.button != 1:
            return
        px = ax.transData.transform(s["genome"])
        d = np.hypot(*(px - (event.x, event.y)).T)
        s["grab"] = int(np.argmin(d)) if d.min() < GRAB_PX else None

    def move(event):
        if s["grab"] is None or event.inaxes is not ax:
            return
        s["genome"][s["grab"]] = event.xdata, event.ydata
        pts = steer.spline(s["genome"])
        s["line"].set_data(pts[:, 0], pts[:, 1])
        s["line"].set_color("0.5")
        s["dots"].set_offsets(s["genome"])
        fig.canvas.draw_idle()

    def release(event):
        if s["grab"] is None:
            return
        s["grab"] = None
        if np.allclose(s["genome"], now()["genome"]):  # a click on a point with no drag
            return
        g = tracks.normalise(s["genome"])
        t = time.perf_counter()
        f, why = steer.drive(g)
        if f is None:
            s["genome"] = now()["genome"].copy()
            s["msg"] = f"That edit doesn't work ({why}), put back."
        else:
            took = time.perf_counter() - t
            take(g, f, "edit")
            s["msg"] = f"Edited and re-driven in {took:.1f} s. Click Explore to find options from here."
        redraw()

    def save(event):
        out = save_dir or config.DATA_DIR / "steer"
        out.mkdir(parents=True, exist_ok=True)
        stem = out / f"{s['trail'][0]['how'].lower()}_{time.strftime('%Y%m%d_%H%M%S')}"
        with open(stem.with_suffix(".pkl"), "wb") as fh:  # the steps only not their maps
            pickle.dump([{k: t[k] for k in ("genome", "feel", "how")} for t in s["trail"]], fh)
        fig.savefig(stem.with_suffix(".png"), dpi=90)
        s["msg"] = f"Saved {len(s['trail'])} steps to {stem.name}.pkl and .png"
        redraw()

    def export(event):
        out = save_dir or config.DATA_DIR / "steer"
        out.mkdir(parents=True, exist_ok=True)
        stem = out / f"{s['trail'][0]['how'].lower()}_{time.strftime('%Y%m%d_%H%M%S')}"
        files = steer.export(now()["genome"], stem)
        sd_folder, _ = speed_dreams.write(now()["genome"], out, "coconut-" + stem.name.replace("_", "-"))
        # into the game too if its installed in the project folder .. not from tests which pass save_dir
        put = speed_dreams.install(sd_folder) if save_dir is None else None
        s["msg"] = ("Exported this track: " + ", ".join(Path(f).name for f in files) + ", and "
                    + (f"added it to Speed Dreams as {sd_folder.name}: building the 3D track (about 20 s), "
                       f"then pick it in a race" if put else
                       f"a Speed Dreams folder {sd_folder.name} (see HOW_TO.txt in it)"))
        log(s["msg"])
        redraw()

    go = Button(fig.add_axes([0.71, 0.73, 0.265, 0.065]), "", color="#cfe3f5", hovercolor="#a9cdee")
    go.on_clicked(explore)
    buttons, directions = [], []
    for row, a in enumerate(config.axes()):
        for col, sign in enumerate([1, -1]):
            b = Button(fig.add_axes([0.71 + col * 0.135, 0.64 - row * 0.075, 0.13, 0.06]),
                       steer.WORDS[a["key"]][col])
            b.on_clicked(show(a["key"], sign))
            buttons.append(b)
            directions.append((a["key"], sign))
    save_b = Button(fig.add_axes([0.71, 0.28, 0.13, 0.05]), "Save trail")
    save_b.on_clicked(save)
    export_b = Button(fig.add_axes([0.845, 0.28, 0.13, 0.05]), "Export track")
    export_b.on_clicked(export)
    prev_b = Button(fig.add_axes([0.885, 0.245, 0.045, 0.03]), "<")
    next_b = Button(fig.add_axes([0.935, 0.245, 0.045, 0.03]), ">")
    prev_b.on_clicked(page(-1))
    next_b.on_clicked(page(1))
    fig._keep = buttons + [go, save_b, export_b, prev_b, next_b]  # matplotlib drops buttons nobody holds on to
    fig._steer = s                      # for tests

    fig.canvas.mpl_connect("close_event", lambda e: stop())
    for ev, fn in [("button_press_event", press), ("motion_notify_event", move), ("button_release_event", release)]:
        fig.canvas.mpl_connect(ev, fn)
    s["msg"] += " Edit it, or click Explore to find options for every button."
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
