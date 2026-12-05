"""real circuits as starting tracks .... the simulators 24 circuits ... 20 of them fit in 10 points

each real circuit is squeezed into the tools own format .. scaled to 4 km and drawn with 10 control
points so a steer step can mutate it and you can drag it ..... at 10 points only the rough outline
survives so tracks steered from these are started from Monza and not Monza

racing lines come from TUMFTM laptime-simulation under LGPL-3.0 ...... the fitted genomes are saved in
seeds/ by scripts/make_real_seeds.py so starting doesnt depend on refitting
"""

from pathlib import Path
import numpy as np
from coconut import config, tracks, validity

SEEDS_DIR = config.ROOT / "seeds"
RACELINES = config.SIM_DIR / "laptimesim" / "input" / "tracks" / "racelines"


def all_circuits():
    # every circuit that comes with the simulator .... eg Austin and BrandsHatch up to Zandvoort
    return sorted(p.stem for p in RACELINES.glob("*.csv") if not p.stem.startswith("Generated"))


def saved_circuits():
    # circuits fitted and saved in seeds/ ...... the ones that stay valid at 10 points .... eg Monza
    return sorted(proper_name(p.stem.replace("_genome", "")) for p in SEEDS_DIR.glob("*_genome.csv"))


def load_raceline(name):
    # a circuits racing line from the simulator .. centred and scaled to 4 km
    path = RACELINES / f"{name}.csv"
    line = np.loadtxt(path, comments="#", delimiter=",")[:, :2]
    line = line - line.mean(axis=0)
    return line * config.TRACK_LENGTH_M / tracks.length(line)


def even_points(line, n):
    # n points evenly spaced along a closed line ... by distance not by index
    closed = np.vstack((line, line[:1]))
    s = np.concatenate(([0.0], np.cumsum(np.linalg.norm(np.diff(closed, axis=0), axis=1))))
    t = np.arange(n) * s[-1] / n
    return np.column_stack((np.interp(t, s, closed[:, 0]), np.interp(t, s, closed[:, 1])))


def fit_genome(line, n=config.N_CONTROL_POINTS, offsets=120):
    # n control points for a closed line ...... try evenly spaced points at several offsets
    # and keep the closest fit that passes the validity checks ... None if none do
    # at 10 points the closest fit often has a kink tighter than the min corner radius so a looser one wins
    best, best_err = None, np.inf
    for k in range(offsets):
        genome = even_points(np.roll(line, -k * len(line) // (offsets * n), axis=0), n)
        fit = tracks.centreline(tracks.normalise(genome))
        if not validity.check(fit)[0]:
            continue
        err = float(np.mean(np.min(np.linalg.norm(line[:, None] - fit[None, ::4], axis=2), axis=1)))
        if err < best_err:
            best, best_err = genome, err
    return None if best is None else tracks.normalise(best)


def seed_path(name):
    return SEEDS_DIR / f"{name.lower()}_genome.csv"


def proper_name(name):
    # monza or MONZA -> Monza ..... as the simulator spells it
    return next((c for c in all_circuits() if c.lower() == name.lower()), name)


def load_seed(name):
    # a saved start ... eg load_seed for Monza gives 10 by 2 control points
    return np.loadtxt(seed_path(name), delimiter=",")
