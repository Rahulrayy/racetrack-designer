"""saving and opening tracks .. so a saved trail or an exported track can be a starting point again

save ..... a trail as <stem>.json ...... every step with how it was made and its 10 control points
  plus the car and when ..... plain text so it opens anywhere and survives new numpy versions
load ...... any of these back as steps .. each a how and a genome scaled to 4 km
  <stem>.json            a saved trail ...... or a single track
  <stem>.pkl             a trail saved by older versions
  <stem>_points.csv      the 10 control points Export track writes
  any other .csv         a centreline .... x y per row like Export tracks _centreline.csv or the TUM
                         racetrack-database ... fitted to 10 points the way the real circuits are
the feel isnt kept .. it depends on the car so the window drives every step again with the car in use
"""
import json
import pickle
import re
import time
from pathlib import Path
import numpy as np
from coconut import config, real_tracks, tracks

FORMAT = "racetrack-co-designer"
VERSION = 1
KINDS = [("Tracks and trails", "*.json *.csv *.pkl"), ("All files", "*.*")]


def save(trail, stem, car=None):
    # trail is the windows list of steps ...... writes <stem>.json and returns its path
    path = Path(f"{stem}.json")
    data = {"format": FORMAT, "version": VERSION, "car": car or config.CAR, "saved": time.strftime("%Y-%m-%d %H:%M:%S"),
            "steps": [{"how": t["how"], "points": np.round(np.asarray(t["genome"], float), 3).tolist(),
                       **({"feel": {k: v for k, v in t["feel"].items() if isinstance(v, (int, float))}}
                          if t.get("feel") else {})} for t in trail]}
    path.write_text(json.dumps(data, indent=1))
    return path


def genome_of(points):
    # 10 by 2 numbers -> a genome at 4 km ...... ValueError if its not 10 points
    p = np.asarray(points, float)
    if p.shape != (config.N_CONTROL_POINTS, 2) or not np.isfinite(p).all():
        raise ValueError(f"expected {config.N_CONTROL_POINTS} points of x and y, got {p.shape[0] if p.ndim else 0}")
    return tracks.normalise(p)


def read_csv(path):
    # numbers only .... a header line like # x_m,y_m or x_m,y_m is skipped ..... commas or whitespace
    rows = []
    for line in Path(path).read_text().splitlines():
        cells = [c for c in line.replace(",", " ").replace(";", " ").split()]
        try:
            rows.append([float(c) for c in cells])
        except ValueError:
            continue  # a header or comment
    if not rows or min(len(r) for r in rows) < 2:
        raise ValueError("no x,y numbers found in it")
    return np.array([r[:2] for r in rows])


def load(path):
    # a file -> the name to show and a list of steps .. how and genome ...... ValueError saying why not
    path = Path(path)
    if not path.exists():
        raise ValueError(f"{path} doesn't exist")
    # monza_20261203_164500_points -> monza
    name = re.sub(r"_\d{8}_\d{6}$", "", re.sub(r"_(points|centreline)$", "", path.stem)) or path.stem
    suffix = path.suffix.lower()
    if suffix == ".json":
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError as e:
            raise ValueError(f"not a readable JSON file ({e.msg})")
        if isinstance(data, dict) and "steps" in data:
            steps = [{"how": str(t.get("how", "step")), "genome": genome_of(t["points"])} for t in data["steps"]]
        elif isinstance(data, dict) and "points" in data:
            steps = [{"how": name, "genome": genome_of(data["points"])}]
        else:
            raise ValueError("not a saved track: it has no steps or points")
    elif suffix == ".pkl":
        try:
            with open(path, "rb") as fh:
                old = pickle.load(fh)
            steps = [{"how": str(t["how"]), "genome": genome_of(t["genome"])} for t in old]
        except ValueError:
            raise
        except Exception as e:
            raise ValueError(f"couldn't read this saved trail ({type(e).__name__})")
    elif suffix in (".csv", ".txt"):
        pts = read_csv(path)
        if len(pts) == config.N_CONTROL_POINTS:
            steps = [{"how": name, "genome": genome_of(pts)}]
        elif len(pts) >= 20:
            if np.allclose(pts[0], pts[-1]):
                pts = pts[:-1]  # a closed line repeats its first point
            line = pts - pts.mean(axis=0)
            line = line * config.TRACK_LENGTH_M / tracks.length(line)
            g = real_tracks.fit_genome(line)
            if g is None:
                raise ValueError("this centreline can't be fitted to 10 points that make a valid track")
            steps = [{"how": name, "genome": g}]
        else:
            raise ValueError(f"{len(pts)} points: need {config.N_CONTROL_POINTS} control points or a centreline")
    else:
        raise ValueError(f"can't open {suffix or 'files without an extension'}: use .json, .csv or .pkl")
    if not steps:
        raise ValueError("it has no steps")
    return (steps[0]["how"] if suffix in (".json", ".pkl") else name), steps


def ask_path(fig=None, start=None):
    # a file dialog over the window .... Tk or Qt whichever matplotlib uses .... None if cancelled or none works
    start = str(start or config.DATA_DIR / "steer")
    try:
        widget = fig.canvas.get_tk_widget()
        from tkinter import filedialog
        return filedialog.askopenfilename(parent=widget, initialdir=start, filetypes=KINDS) or None
    except Exception:
        pass
    try:
        from matplotlib.backends.qt_compat import QtWidgets
        got, _ = QtWidgets.QFileDialog.getOpenFileName(None, "Open a saved track", start,
                                                       "Tracks and trails (*.json *.csv *.pkl);;All files (*)")
        return got or None
    except Exception:
        pass
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk()
        root.withdraw()
        got = filedialog.askopenfilename(initialdir=start, filetypes=KINDS)
        root.destroy()
        return got or None
    except Exception:
        return None
