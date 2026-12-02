"""steer a track step by step ... start from a circle or a real circuit then edit it or ask for more or
less of any axis ..... Explore runs a small MAP-Elites search around the track for about 40 s and then
every more or less button lists its options

python scripts/steer.py                 # pick a car and a start from a grid
python scripts/steer.py --start Monza   # straight in .... Circle or any circuit in seeds/
python scripts/steer.py --seconds 20    # shorter steps
python scripts/steer.py --car F1        # preselect a car ...... FE F1 STOCK or SD360 ... needed with --start
"""
import argparse
import os
import sys
from multiprocessing import Pool
import matplotlib.pyplot as plt

# so python scripts/x.py finds coconut
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from coconut import config, real_tracks, simulate, steer, steer_window


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--start", help=f"start track: {', '.join(steer.starts())}")
    parser.add_argument("--car", choices=list(simulate.CARS), default=config.CAR,
                        help="FE = Formula E (default), F1 = Formula 1, STOCK = stock car, SD360 = Speed Dreams' car")
    parser.add_argument("--seconds", type=int, default=steer_window.BUDGET_S,
                        help="seconds of exploring per Explore click")
    args = parser.parse_args()
    pools = []

    def begin(name, car):
        # the car first .. the workers read it from the environment once when the pool starts them
        config.CAR = os.environ["COCONUT_CAR"] = car
        pools.append(Pool(config.N_WORKERS))  # one pool for the whole session
        fig = steer_window.open_steering(name, pools[-1], budget_s=args.seconds)
        steer_window.maximise(fig)
        fig.show()

    if args.start:
        name = args.start if args.start.lower() == "circle" else real_tracks.proper_name(args.start)
        assert name in steer.starts(), f"no start called {args.start}: pick from {', '.join(steer.starts())}"
        begin(name, args.car)
    else:
        chooser = steer_window.choose_start(lambda name, car: (begin(name, car), plt.close(chooser)), car=args.car)
    plt.show()
    for p in pools:
        p.terminate()


if __name__ == "__main__":
    main()
