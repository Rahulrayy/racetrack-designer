"""feel numbers ..... braking zones and cornering G and hairpins and handedness on made-up and real laps"""
from pathlib import Path
import numpy as np
import pytest
from coconut import config, feel, simulate


def test_braking_zones_on_made_up_speeds():
    flat = np.full(100, 200.0)
    assert len(feel.braking_starts(flat)) == 0
    one = np.concatenate([np.full(50, 220.0), np.linspace(220, 100, 10), np.linspace(100, 220, 40)])
    assert len(feel.braking_starts(one)) == 1
    lift = np.concatenate([np.full(50, 220.0), np.linspace(220, 210, 5), np.linspace(210, 220, 45)])
    assert len(feel.braking_starts(lift)) == 0  # a 10 km/h lift isnt a braking zone
    # a braking zone split by the start/finish line still counts once
    assert len(feel.braking_starts(np.roll(one, 55))) == 1
    three = np.tile(one, 3)
    assert len(feel.braking_starts(three)) == 3


def test_cornering_g_on_a_circle():
    # 50 m/s around a 250 m radius ...... 50^2 / 250 / 9.81 = 1.02 G
    g = feel.cornering_g(np.full(10, 50.0), np.full(10, 1 / 250))
    assert g == pytest.approx(1.019, abs=0.001)


@pytest.mark.skipif(not (config.SIM_DIR / "laptimesim").exists(), reason="simulator not cloned")
def test_reference_tracks_give_sensible_numbers():
    folder = Path(__file__).parent / "fixtures" / "feasibility"
    for i in range(3):
        f = feel.describe(simulate.drive(np.loadtxt(folder / f"track_{i:02d}.csv", delimiter=","), worker_id=0))
        assert 0 <= f["braking_zones"] <= 15
        assert 0.5 < f["peak_g"] < 5
        assert 100 < f["avg_kmh"] < 225
        assert 0 < f["near_peak_g"] < 1
        assert f["quality"] > 0


def test_failed_lap_has_no_feel():
    assert feel.describe({"success": False, "error": "crashed"}) is None


def test_marks_land_where_the_lap_says():
    one = np.concatenate([np.full(50, 220.0), np.linspace(220, 100, 10), np.linspace(100, 220, 40)])
    assert feel.braking_starts(one) == [50]  # the last 220 km/h point where the drop starts
    assert feel.braking_starts(np.roll(one, 30)) == [80]  # same place on the track shifted with it
    flat = feel.straights(one, step_m=5)  # 220 km/h stretches of at least 150 m ..... 30 points
    assert flat == [(97, 50)]  # wraps over the start line ... 97 98 99 0 up to 50
    g = np.array([0, 1.5, 1.8, 0, 0, 1.2, 0, 2.0])
    assert [len(c) for c in feel.corners(g > 0)] == [2, 1, 1]  # three corners


def test_hairpins_and_handedness():
    k = np.zeros(100)
    k[10:20] = 1 / 30   # tight left .... a hairpin
    k[50:60] = -1 / 100  # gentle right .. a corner but not a hairpin
    c = np.abs(k) > 1 / 250
    assert feel.hairpins(k, c) == [10]  # tightest point of the hairpin ...... first of equals
    assert len(feel.corners(c)) == 2
    dt = np.ones(100)
    assert feel.handed(k, c, dt) == 0  # as much left as right
    assert feel.handed(np.abs(k), c, dt) == 1  # all left
