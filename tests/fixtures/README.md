# Test fixtures

- `feasibility/`: 20 reference tracks (random, seed 2026). Each has `track_XX_genome.csv` (10 control
  points), `track_XX.csv` (the 4 km centreline the simulator drives, 800 points every 5 m) and a row in
  `lap_times.csv` (Formula E car). `tests/test_simulate.py` checks the simulator still reproduces those
  lap times; `tests/test_feel.py` checks the feel numbers on three of them.
- `handmade/`: 10 good tracks and 10 bad ones, named after the check they must fail
  (`bad_crosses_*`, `bad_corner_*`, `bad_close_*`). `tests/test_validity.py` checks each.
