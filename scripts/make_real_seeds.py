"""fit the simulators circuits to 10 control points and save them to seeds/

each one gets the closest 10 point fit that passes the validity checks and is driven once .... circuits
with no valid fit are listed and left out .. 4 of 24 cross themselves or pinch at 10 points ..... circuits
already in seeds/ are kept as they are so starts dont change under you ... --refit redoes them .....
needs the simulator checkout in third_party/ for the racing lines

python scripts/make_real_seeds.py          # all 24 circuits
python scripts/make_real_seeds.py Monza    # just one
"""
import argparse
import os
import sys
import numpy as np

# so python scripts/x.py finds coconut
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from coconut import real_tracks, simulate, tracks, validity


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="circuits to fit (default: all)")
    parser.add_argument("--refit", action="store_true", help="redo circuits already in seeds/")
    args = parser.parse_args()
    names = args.names or real_tracks.all_circuits()
    real_tracks.SEEDS_DIR.mkdir(exist_ok=True)
    left_out = []
    for name in names:
        if real_tracks.seed_path(name).exists() and not args.refit:
            print(f"{name}: already in seeds/")
            continue
        genome = real_tracks.fit_genome(real_tracks.load_raceline(name))
        if genome is None:
            left_out.append(f"{name}: no valid 10-point fit")
            continue
        line = tracks.centreline(genome)
        ok, why = validity.check(line)
        lap = simulate.drive(line, worker_id=0) if ok else None
        if not ok or not lap["success"]:
            left_out.append(f"{name}: {why if not ok else 'lap failed: ' + lap['error']}")
            continue
        np.savetxt(real_tracks.seed_path(name), genome, fmt="%.6f", delimiter=",", header="x_m,y_m")
        print(f"{name}: valid, {lap['lap_time_s']:.2f} s lap -> {real_tracks.seed_path(name).name}")
    for x in left_out:
        print("left out", x)


if __name__ == "__main__":
    main()
