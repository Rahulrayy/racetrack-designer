"""steering .. start from a circle or a real circuit then take more G or fewer hairpins and so on one step at a time

each step is a small MAP-Elites search around the current track computed on the spot .... one search
answers all ten buttons at once
1 the steps map starts with one style filled ... the current tracks .... a style is one bin per axis in
  config.axes() like 3 braking zones and G bin 6 and so on
2 pick a random filled style ... mutate its track .. throw it out if invalid ...... drive it in the pools
  workers one batch at a time ... a batch that finds no new style makes the next mutations bolder
3 the child takes its style if the style is empty or the child has higher quality ie more speed spread
4 for any button like more G list the styles whose best track moved that way from the current track
  ..... those that changed the other axes least come first so more G gives the same track with more G
  and not a different track .... the window shows them 4 at a time

the user picks one .. edits it if they like .... and explores again ...... the window is
coconut/steer_window.py started by scripts/steer.py
"""
import os
import numpy as np
from coconut import config, feel, real_tracks, simulate, tracks, validity

CIRCLE = "Circle"
N_PICKS = 4
MAX_STEP = 0.15  # mutation size never grows past 15% of the tracks size
WORDS = {"braking_zones": ("More braking zones", "Fewer braking zones"), "peak_g": ("More G", "Less G"),
         "near_peak_g": ("More at the limit", "Less at the limit"),
         "straights": ("More straights", "Fewer straights"), "hairpins": ("More hairpins", "Fewer hairpins")}


# --- laps ---

def bin_of(ax, v):
    # eg hairpins lows 0 1 2 .... 0 -> 0 and 1 -> 1 and 5 -> 2 ..... off the scale goes in the edge bin
    return min(max(int(np.searchsorted(ax["lows"], v, side="right")) - 1, 0), len(ax["lows"]) - 1)


def cell_of(f):
    # one bin per axis in config.axes() ... eg 3 6 1 2 0
    return tuple(bin_of(ax, f[ax["key"]]) for ax in config.axes())


def units():
    # one unit of change per axis for how much else changed .. a count or one map bin of peak G
    # 0.066 G with Formula E and 0.27 G with F1
    lo, hi = config.G_RANGE[config.CAR]
    return {"braking_zones": 1, "straights": 1, "hairpins": 1, "peak_g": (hi - lo) / 10, "near_peak_g": 0.01}


def min_move(key):
    # how far a track must move to count ...... a whole count or about a third of a unit ..... 0.02 G with Formula E
    # and 0.08 G with F1 ...... never under 0.02 G or the stock cars tiny G bins would count noise as more G
    return {"peak_g": max(0.3 * units()["peak_g"], 0.02), "near_peak_g": 0.004}.get(key, 1)


def evaluate(genome):
    # runs in a worker ..... genome -> genome and its feel dict or None if the lap failed or invalid
    line = tracks.centreline(genome)
    if not validity.check(line)[0]:
        return genome, "invalid"
    return genome, feel.describe(simulate.drive(line, worker_id=os.getpid()))


def spline(genome):
    # the smooth line through the control points before rescaling ...... drawn while dragging
    pts, _ = tracks.dense_spline(genome)
    return pts


def drive(genome):
    # genome -> feel or None and a message .. in this process ...... about 0.6 s ..... for the start and for edits
    line = tracks.centreline(genome)
    ok, why = validity.check(line)
    if not ok:
        return None, f"INVALID: {why}"
    f = feel.describe(simulate.drive(line))
    return f, "" if f else "the simulator couldn't drive it"


def export(genome, stem):
    # write a track for other tools .. a stem like data/steer/monza_20261127_183000 gives
    #  <stem>_centreline.csv  the 4 km centreline every 5 m with the track width each side in the
    #                         TUM racetrack-database format .... x_m y_m w_tr_right_m w_tr_left_m
    #  <stem>_points.csv      the 10 control points as x_m y_m .. the spline that makes it
    line = tracks.centreline(genome)
    half = np.full((len(line), 1), config.TRACK_WIDTH_M / 2)
    np.savetxt(f"{stem}_centreline.csv", np.hstack((line, half, half)), fmt="%.3f", delimiter=",",
               header="x_m,y_m,w_tr_right_m,w_tr_left_m")
    np.savetxt(f"{stem}_points.csv", genome, fmt="%.3f", delimiter=",", header="x_m,y_m")
    return [f"{stem}_centreline.csv", f"{stem}_points.csv"]


# --- steering ---

def starts():
    # the circuits on the start screen .... every one that fits in 10 points ...... eg Austin BrandsHatch and on
    # the circle is not listed but still starts from --start circle and in tests
    return real_tracks.saved_circuits()


def start_genome(name):
    if name.lower() == CIRCLE.lower():
        a = np.arange(config.N_CONTROL_POINTS) * 2 * np.pi / config.N_CONTROL_POINTS
        return tracks.normalise(np.column_stack((np.cos(a), np.sin(a))))
    return real_tracks.load_seed(name)


def amount(f0, f, key, sign):
    # how far f moved from f0 the asked way ... eg 1.9 -> 2.0 G with sign +1 gives 0.1
    return sign * (f[key] - f0[key])


def drift(f0, f, key):
    # how much the OTHER axes changed in units .. eg asked for more G and also gained a hairpin -> 1.0
    u = units()
    return sum(abs(f[k] - f0[k]) / u[k] for k in u if k != key)


def begin(genome, f):
    # state of one exploration around a track with feel f ..... cells is its own MAP-Elites map
    # style -> best track of that style found so far .. seeded with the track itself
    return {"genome": genome, "feel": f, "cells": {cell_of(f): {"genome": genome, "feel": f}},
            "driven": 0, "invalid": 0, "failed": 0, "step": config.MUTATION_STEP}


def jobs(state, rng, n):
    # up to n valid children of tracks on the map ... each parent a random filled style as in MAP-Elites
    elites = list(state["cells"].values())
    out, tries = [], 0
    while len(out) < n and tries < 20 * n:  # eg a hand edit right at the limits .. most children break
        tries += 1
        child = tracks.mutate(elites[rng.integers(len(elites))]["genome"], rng, state["step"])
        if validity.check(tracks.centreline(child))[0]:
            out.append(child)
        else:
            state["invalid"] += 1  # thrown out before driving .... costs no lap
    if len(out) < n:  # too many broke .. smaller changes next time
        state["step"] = max(state["step"] / 2, 0.01)
    return out


def apply(state, results):
    # results is what pool.map gave back ..... each child takes its style if the style is
    # empty or the child has higher quality ie more speed spread than the track holding it
    new = 0
    for genome, f in results:
        if f in (None, "invalid"):
            state["failed"] += 1
            continue
        state["driven"] += 1
        cell = cell_of(f)
        old = state["cells"].get(cell)
        new += old is None
        if old is None or f["quality"] > old["feel"]["quality"]:
            state["cells"][cell] = {"genome": genome, "feel": f}
    if not new:  # no new style this batch .. be bolder next batch
        state["step"] = min(state["step"] * 1.5, MAX_STEP)


def options(state, key, sign, k=N_PICKS):
    # k styles whose best track moved that way from the explored track ... those that changed least
    # apart from the asked axis first .... the same track with more G ...... each is a different style
    f0, out = state["feel"], []
    for m in state["cells"].values():
        a = amount(f0, m["feel"], key, sign)
        if a >= min_move(key):
            out.append({**m, "amount": a, "drift": drift(f0, m["feel"], key)})
    out.sort(key=lambda m: (round(m["drift"], 2), -m["amount"]))
    return out if k is None else out[:k]


def counts(state):
    # how many styles moved each way ... eg peak_g up 42 and peak_g down 30 and so on
    return {(a["key"], sign): len(options(state, a["key"], sign, k=None)) for a in config.axes() for sign in (1, -1)}


def report(state):
    # eg 160 laps driven ..... 21 invalid thrown out .... 0 failed ..... 140 styles found
    return (f"{state['driven']} laps driven, {state['invalid']} invalid thrown out, {state['failed']} failed, "
            f"{len(state['cells'])} styles found")


def explore(genome, f, pool, laps=96, seed=0, workers=config.N_WORKERS, log=print):
    # a whole exploration in one go for tests and scripts ...... the window runs the same begin jobs apply on a timer
    rng = np.random.default_rng(seed)
    state = begin(genome, f)
    while state["driven"] + state["failed"] < laps:
        apply(state, pool.map(evaluate, jobs(state, rng, workers)))
        if log:
            log(report(state))
    return state
