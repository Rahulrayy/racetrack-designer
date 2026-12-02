# Starting tracks

The simulator's real circuits, scaled to 4 km and fitted with 10 control points (`x_m,y_m`), made by
`scripts/make_real_seeds.py`: the closest 10-point fit that still passes the validity checks.
20 of the simulator's 24 circuits fit; Oschersleben, Shanghai, Suzuka and Zandvoort can't be drawn
validly with 10 points. These are the starts offered by `scripts/steer.py` (plus a circle).

At 10 points only the rough outline survives (25-75 m from the real line on average), so label
results "started from Monza" rather than "Monza".

Source racing lines: TUMFTM laptime-simulation (https://github.com/TUMFTM/laptime-simulation),
LGPL-3.0.
