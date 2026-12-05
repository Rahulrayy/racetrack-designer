# Racetrack Co-Designer

A co-creative tool for designing racetracks by how they feel to drive. Start from a circle or a real
circuit, then work on it one step at a time: drag it by hand, or click **Explore** and let a small
MAP-Elites search drive variations of it in a lap simulator for about 40 s. That one search fills all
ten **more / less** buttons (more G, fewer hairpins, ...); each button lists the tracks that moved its
way, least change elsewhere first. You pick one and carry on.

## Using it

```bash
python scripts/steer.py                  # pick a car and a start (a circle or one of 20 circuits)
python scripts/steer.py --start Monza    # or go straight in, with Formula E
python scripts/steer.py --start Monza --car F1   # straight in with another car (FE, F1, STOCK or SD360)
python scripts/steer.py --open data/steer/monza_20261203_164500.json   # carry on from a saved trail
```

Four cars, picked under the start grid (the car stays the same for the session). Formula E (the default)
tops out at its 225 km/h limit and corners at up to about 2 G; the Formula 1 car reaches about 300 km/h
and 5-6 G, so its laps are about a third quicker. The stock car (petrol, 1,321 kg, almost no downforce,
from a fork of the simulator) peaks at about 1.8 G on every track, its tyres' grip, so "more G / less G"
only finds small changes with it. The Speed Dreams Cavallo 360 is the supercar you drive in Speed
Dreams, converted for our simulator (`scripts/convert_sd_car.py`): about 280 km/h and 1.6 G. Each car has
its own peak-G bins, measured on the same 300 random tracks; see `cars/README.md` for where they come from.

1. **Edit (optional).** Drag a green control point. The shape is checked as you drag: a dashed line and a
   ring mark where it stops being valid (crossing itself, a corner under 10 m radius, or two parts of the
   track under 15 m apart). On release the track is rescaled to 4 km and re-driven in about a second; an edit
   dragged too far stops at the last valid spot instead.
2. **Explore.** Nothing runs until you click it. It drives about 160 variations in 40 s, keeping the
   best track of each style it finds; the ten buttons show how many moved their way, e.g. "more G (45)".
3. **Choose.** Click a button to see its options four at a time (< > for the rest), each with what
   changed. Click one to take it: it becomes the next step on the trail at the top.
4. **Repeat, or go back.** Click any earlier step on the trail to return to it (an explored step keeps
   its results). **Save trail** keeps every step in `data/steer/`; **Export track** writes the current
   track as a centreline CSV (`x_m,y_m,w_tr_right_m,w_tr_left_m`, every 5 m) and its 10 control points,
   and as a **Speed Dreams** track folder.

The five axes are braking zones, peak cornering G, share of the lap near peak G, flat-out straights
and hairpins. Each track is also drawn with where its feel comes from: braking points, the hardest
corner, flat-out straights and hairpins.

## Saving and opening tracks

**Save trail** writes `data/steer/<start>_<time>.json` (every step's 10 control points, the car and the date;
plain text) and a picture of the window. **Open saved track...** on the start screen, or **Open...** in the
steering window, brings back any of these as a starting point:

- a saved trail (`.json`, or `.pkl` from older versions): every step comes back on the trail
- an exported track's `_points.csv` (its 10 control points)
- any centreline CSV with x and y per row, such as an exported `_centreline.csv` or a TUM racetrack-database
  track: it is fitted to 10 points the way the real circuits are

The feel numbers depend on the car, so every opened step is driven again with the car you are using.

## Driving a track in Speed Dreams

[Speed Dreams](https://www.speed-dreams.net/) is a free racing sim (the successor of TORCS). Export track
also writes the track as Speed Dreams' own track file (2.4 format): 400 arcs and straights that close
exactly and follow the designed track to within about a metre, flat and 12 m wide, with grass, curbs and
walls.

- **Speed Dreams installed in the project folder** (e.g. `racetrack/speed-dreams 2.4.2/`, gitignored):
  Export track puts the track straight into its circuits and builds the 3D track in the background
  (about 20 s). Then start Speed Dreams and pick `coconut-<start>-<time>` in a race.
- **Installed anywhere else:** copy `data/steer/coconut-<start>-<time>/` into Speed Dreams'
  `share/games/speed-dreams-2/tracks/circuit/` and run `sd2-trackgen -c circuit -n <name> -a` from its
  `bin` folder; `HOW_TO.txt` in the exported folder has the steps.

## Driving a track in LibreCorsa

[LibreCorsa](https://github.com/librecorsa/librecorsa) (a free browser racing sim) imports Speed Dreams
circuits. Export a track (with Speed Dreams in the project folder, so its 3D model gets built), copy its
folder from `speed-dreams 2.4.2/share/games/speed-dreams-2/tracks/circuit/coconut-.../` into
`Documents/LibreCorsa/import`, and press **Convert** in the LibreCorsa desktop app (mods don't run on the
website; converting takes 10-20 minutes while it works out the AI's racing lines). Every exported track
carries a `README.txt` crediting its designer and licensing it under CC BY 4.0 (`TRACK_AUTHOR` and
`TRACK_LICENCE` in `coconut/config.py`): LibreCorsa refuses circuits whose files don't name a licence that
lets them be shared.

## Layout

| Path | What it holds |
| --- | --- |
| `coconut/steer.py` | One step: the small MAP-Elites search around the current track, each button's options, export |
| `coconut/steer_window.py` | The window: start chooser, trail, editing, Explore, buttons, options, save and export |
| `coconut/tracks.py`, `validity.py` | Tracks as 10 control points (4 km spline), and the checks that throw out broken ones |
| `coconut/simulate.py`, `feel.py` | Drive a lap in the simulator; turn the speed trace into feel numbers and marks |
| `coconut/real_tracks.py`, `seeds/` | The simulator's circuits fitted to 10 points (20 of 24 fit) |
| `coconut/view.py` | Drawing a track, its marks and its numbers |
| `coconut/speed_dreams.py` | A track as a Speed Dreams track file (arcs and straights that close exactly) |
| `coconut/config.py` | Fixed decisions: track shape, validity limits, the car, the five feel axes |
| `cars/` | The stock car and the Speed Dreams supercar (Formula E and Formula 1 come with the simulator) |
| `scripts/` | `steer.py` (the tool), `make_real_seeds.py` (refit the circuits), `convert_sd_car.py` (a Speed Dreams car for our simulator) |
| `tests/` | Tests, plus `fixtures/` with the 20 reference tracks and the hand-made good/bad tracks |
| `third_party/` | The TUMFTM laptime-simulation checkout (not committed) |
| `data/` | Saved trails and exported tracks (not committed) |
| `speed-dreams 2.4.2/`, `LibreCorsa/` | The two racing sims, if installed here to drive exported tracks (not committed) |
| `report/` | Report drafts and figures |

## Setup

Python 3.12 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
pip install trajectory-planning-helpers==0.79 --no-deps
```

`--no-deps` skips `quadprog`, which the simulator's helper library lists but our runs never use; `coconut/simulate.py` puts an empty placeholder in its place.

Then clone the simulator into `third_party/`:

```bash
git clone https://github.com/TUMFTM/laptime-simulation third_party/laptime-simulation
```

The wrapper in `coconut/simulate.py` handles the simulator's pinned-version check and the missing `quadprog` module, so the simulator's own code stays untouched.

## Other commands

```bash
python scripts/steer.py --seconds 20     # shorter Explore (fewer laps, fewer options)
python scripts/make_real_seeds.py        # fit the simulator's circuits to 10 points
python scripts/convert_sd_car.py "speed-dreams 2.4.2" sc-cavallo-360   # a Speed Dreams car -> cars/<name>.ini
pytest                                   # run the tests
```

Laps run in parallel on three quarters of your CPU's threads (12 on a 16-thread laptop, about 0.25 s
a lap), so a slower laptop finds fewer options in the same 40 s.
