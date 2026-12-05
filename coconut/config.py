"""fixed design decisions ... track shape and validity limits and the car and the feel axes"""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
SIM_DIR = ROOT / "third_party" / "laptime-simulation"

# track shape
N_CONTROL_POINTS = 10
TRACK_LENGTH_M = 4000.0
SAMPLE_STEP_M = 5.0
TRACK_WIDTH_M = 12.0          # for the validity checks and exported tracks .. the car drives the centreline
LAP_START_STRAIGHT_M = 200.0

# random track generation
ANGLE_JITTER = 0.25           # share of the angle spacing
RADIUS_SIGMA = 0.22

# validity ...... the hard limits for a 12 m wide track are a 6 m radius ... tighter and the inside edge folds
# over itself .. and 12 m between sections ...... closer and the edges touch ... these keep a margin over both
# 10 m is a tight street-circuit hairpin with the inside edge on a 4 m radius ...... the hand-made bad tracks
# still fail at 7.5 m and 14 m ........ was 15 m and 5 m until 3 Dec which threw out many fine edits
MIN_CORNER_RADIUS_M = 10.0
CLEARANCE_MARGIN_M = 3.0      # sections at least 12 + 3 = 15 m apart ...... under 2 x the min radius so a
                              # hairpins legs can sit side by side

# mutation
MUTATION_STEP = 0.05          # share of the bounding box ..... exploring grows it when no new style turns up
                              # and halves it when most children break

# exported tracks .. who designed them and the licence they carry .... every exported track gets a readme
# because LibreCorsa only converts a circuit whose files name a licence that lets it be shared like CC BY 4.0
TRACK_AUTHOR = "Rahul Ray"
TRACK_LICENCE = "CC BY 4.0"
TRACK_LICENCE_NAME = "Creative Commons Attribution 4.0 International"
TRACK_LICENCE_URL = "https://creativecommons.org/licenses/by/4.0/"

# simulator
# FE is Formula E or F1 or STOCK or SD360 .. set by steer.py --car and read again by every worker
CAR = os.environ.get("COCONUT_CAR", "FE")
N_WORKERS = max(1, (os.cpu_count() or 4) * 3 // 4)  # 12 on a 16 thread laptop ... 0.25 s per lap ...... 14 is no faster

# descriptors
BRAKING_DROP_KMH = 20.0
G = 9.81
CORNER_RADIUS_M = 250.0       # tighter than this counts as cornering
NEAR_PEAK_G = 0.9             # near the limit means above 90% of the laps peak cornering G

# the five feel axes you can steer along ..... one more and one less button each
# chosen by correlation checks on 300 random Formula E laps on 25 and 27 Nov .. every pair |r| < 0.5
# the worst is peak G vs near peak G at -0.46 and -0.48 on a second 300 .... handedness also passed but piles up
# at all one way so its only shown
# lows is where each bin starts .. a tracks style is one bin per axis ...... the cells of each steps small
# MAP-Elites map in coconut/steer.py .. below the first or past the last goes in the edge bin
# peak G and near peak G depend on the car so their bins do too ... same 300 random tracks
# with F1 and STOCK and SD360 measured 1 Dec
G_RANGE = {"FE": (1.484, 2.142),  # 2nd to 98th percentile of peak G .... 10 bins of ~0.066 G
           "F1": (3.264, 5.922),  # about 2.7x the grip .. 10 bins of ~0.27 G ...... on F1 laps r = -0.05
           "STOCK": (1.761, 1.927),  # hardly any downforce so peak G is about the tyres grip on every track
                                     # 10 bins of ~0.017 G .. r zones vs peak G = -0.21
           "SD360": (1.39, 1.745)}   # road tyres and light downforce .... 10 bins of ~0.036 G .. r = -0.35
NEAR_PEAK_LOWS = {"FE": [0, 0.019, 0.034],  # thirds of the random laps
                  "F1": [0, 0.013, 0.021],
                  "STOCK": [0, 0.038, 0.049],
                  "SD360": [0, 0.037, 0.059]}


def axes():
    # the axes and their bins for the car in use .... eg axes()[1] is peak_g with lows from 1.484 up
    lo, hi = G_RANGE[CAR]
    return [
        {"key": "braking_zones", "lows": list(range(8))},                       # 0 1 up to 7+
        {"key": "peak_g", "lows": [lo + k * (hi - lo) / 10 for k in range(10)]},
        {"key": "near_peak_g", "lows": NEAR_PEAK_LOWS[CAR]},
        {"key": "straights", "lows": [0, 2, 3]},                                # 0-1 then 2 then 3+
        {"key": "hairpins", "lows": [0, 1, 2]},                                 # 0 then 1 then 2+
    ]
