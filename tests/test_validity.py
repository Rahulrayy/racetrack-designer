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
