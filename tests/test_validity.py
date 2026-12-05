"""the 10 hand-made bad tracks are all thrown out and the 10 good ones pass"""

from pathlib import Path
import numpy as np
import pytest
from coconut import config, tracks, validity

FIXTURES = Path(__file__).parent / "fixtures"


def test_reference_tracks_pass():
    for path in sorted((FIXTURES / "feasibility").glob("track_??.csv")):
        ok, why = validity.check(np.loadtxt(path, delimiter=","))
        assert ok, f"{path.name}: {why}"


def figure_eight():
    t = np.linspace(0, 2 * np.pi, 800, endpoint=False)
    pts = np.column_stack((np.sin(t), np.sin(t) * np.cos(t)))
    return pts * config.TRACK_LENGTH_M / tracks.length(pts)


def test_self_crossing_is_rejected():
    ok, why = validity.check(figure_eight())
    assert not ok and "crosses" in why


WHY = {"crosses": "crosses", "corner": "corner radius", "close": "apart"}  # file name -> reason it fails


@pytest.mark.parametrize("path", sorted((FIXTURES / "handmade").glob("*.csv")), ids=lambda p: p.stem)
def test_bad_tracks_rejected_good_tracks_pass(path):
    # hand-made tracks .. bad_<reason>_<name>.csv must fail for that reason
    ok, why = validity.check(tracks.centreline(np.loadtxt(path, delimiter=",")))
    kind, reason = path.stem.split("_")[:2]
    if kind == "good":
        assert ok, why
    else:
        assert not ok and WHY[reason] in why, why


def stadium(r):
    # two straights joined by two hairpins of radius r .... 4 km and a point every 5 m
    leg = (config.TRACK_LENGTH_M - 2 * np.pi * r) / 2
    s = np.arange(0, config.TRACK_LENGTH_M, config.SAMPLE_STEP_M)
    pts = []
    for d in s:
        if d < leg:
            pts.append((d, -r))
        elif d < leg + np.pi * r:
            a = (d - leg) / r - np.pi / 2
            pts.append((leg + r * np.cos(a), r * np.sin(a)))
        elif d < 2 * leg + np.pi * r:
            pts.append((leg - (d - leg - np.pi * r), r))
        else:
            a = (d - 2 * leg - np.pi * r) / r + np.pi / 2
            pts.append((r * np.cos(a), r * np.sin(a)))
    return np.array(pts)


def test_tight_hairpins_pass_but_not_past_the_limits():
    # a 12 m hairpin with its legs 24 m apart was thrown out by the old 15 m limit
    assert validity.check(stadium(12))[0]
    ok, why = validity.check(stadium(8))
    assert not ok and "corner radius" in why
    ok, why = validity.check(stadium(7))  # legs 14 m apart .. the corner fails first and that is enough
    assert not ok


@pytest.mark.parametrize("path", sorted((FIXTURES / "handmade").glob("bad_*.csv")), ids=lambda p: p.stem)
def test_explain_points_at_the_problem(path):
    line = tracks.centreline(np.loadtxt(path, delimiter=","))
    ok, why, where = validity.explain(line)
    assert not ok and where and all(0 <= i < len(line) for i in where)

 