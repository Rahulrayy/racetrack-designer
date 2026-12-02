"""simulator wrapper ... one lap drives and parallel worker names dont change results"""

import csv
from pathlib import Path
import numpy as np
import pytest
from coconut import config, simulate

pytestmark = pytest.mark.skipif(not (config.SIM_DIR / "laptimesim").exists(),
                                reason="simulator not cloned into third_party/")


def wobbly_loop(k=0):
    theta = np.linspace(0, 2 * np.pi, 800, endpoint=False)
    rad = 1 + 0.2 * np.sin(3 * theta + k) + 0.08 * np.cos(5 * theta)
    pts = np.column_stack((rad * np.cos(theta), rad * np.sin(theta)))
    length = np.sum(np.linalg.norm(np.diff(np.vstack((pts, pts[:1])), axis=0), axis=1))
    return pts * config.TRACK_LENGTH_M / length


def test_lap_completes_with_sensible_profiles():
    r = simulate.drive(wobbly_loop(), worker_id=0)
    assert r["success"], r["error"]
    assert 40 < r["lap_time_s"] < 200
    assert len(r["speed_ms"]) == len(r["curvature"]) == len(r["distance_m"])
    assert 0 < r["speed_ms"].min() and r["speed_ms"].max() <= 225 / 3.6 + 1e-6


def test_worker_id_does_not_change_result():
    a = simulate.drive(wobbly_loop(1), worker_id=0)
    b = simulate.drive(wobbly_loop(1), worker_id=5)
    assert a["lap_time_s"] == pytest.approx(b["lap_time_s"])


def test_reference_tracks_reproduce_their_lap_times():
    folder = Path(__file__).parent / "fixtures" / "feasibility"
    with open(folder / "lap_times.csv") as fh:
        expected = {row["track"]: float(row["lap_time_s"]) for row in csv.DictReader(fh)}
    assert len(expected) == 20
    for name, lap_time in expected.items():
        r = simulate.drive(np.loadtxt(folder / f"{name}.csv", delimiter=","), worker_id=0)
        assert r["success"], f"{name}: {r['error']}"
        assert r["lap_time_s"] == pytest.approx(lap_time, abs=0.01), name


def test_failed_lap_reports_error_instead_of_raising():
    tiny = wobbly_loop() * 0.002          # an 8 m loop .. absurd geometry
    r = simulate.drive(tiny, worker_id=0)
    assert isinstance(r["success"], bool)
    if not r["success"]:
        assert r["error"]


def test_f1_car_drives_faster_than_formula_e(monkeypatch):
    fe = simulate.drive(wobbly_loop(), worker_id=0)
    monkeypatch.setattr(config, "CAR", "F1")
    f1 = simulate.drive(wobbly_loop(), worker_id=0)
    assert f1["success"], f1["error"]  # the F1 engine needed a fix for newer NumPy
    assert f1["lap_time_s"] < fe["lap_time_s"] - 5
    assert f1["speed_ms"].max() * 3.6 > 250  # no 225 km/h limit for F1


def test_stock_car_drives(monkeypatch):
    monkeypatch.setattr(config, "CAR", "STOCK")  # from our cars/ folder not the simulators
    r = simulate.drive(wobbly_loop(), worker_id=0)
    assert r["success"], r["error"]
    assert 150 < r["speed_ms"].max() * 3.6 < 260


def test_speed_dreams_supercar_drives(monkeypatch):
    monkeypatch.setattr(config, "CAR", "SD360")  # converted from Speed Dreams by scripts/convert_sd_car.py
    r = simulate.drive(wobbly_loop(), worker_id=0)
    assert r["success"], r["error"]
    assert 230 < r["speed_ms"].max() * 3.6 < 320
