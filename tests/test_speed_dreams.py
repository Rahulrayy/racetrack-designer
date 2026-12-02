"""exported tracks for Speed Dreams and LibreCorsa .... and Speed Dreams car in our simulator"""
import re
import sys
import xml.etree.ElementTree as ET
import numpy as np
import pytest
from scipy.spatial import cKDTree
from coconut import config, speed_dreams, steer, tracks


def test_track_closes_and_follows_ours(tmp_path):
    g = steer.start_genome("Monza")
    folder, segs = speed_dreams.write(g, tmp_path, "coconut-monza")
    pts = speed_dreams.rebuild(segs)
    assert np.linalg.norm(pts[-1] - pts[0]) < 1e-6  # ends exactly where it starts
    assert abs(abs(sum(t for _, _, t in segs)) - 2 * np.pi) < 1e-9  # one full turn
    assert abs(sum(s[1] for s in segs) - 4000) < 0.5
    # our line started at 0 0 heading along x like the games ... filled in every 25 cm
    line = tracks.centreline(g)
    d0, dl = line[1] - line[0], line[0] - line[-1]
    h0 = np.arctan2(d0[1], d0[0])
    a = -(h0 + np.angle(np.exp(1j * (np.arctan2(dl[1], dl[0]) - h0))) / 2)
    ours = (line - line[0]) @ np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]).T
    closed = np.vstack((ours, ours[:1]))
    fine = np.vstack([p + (q - p) * t for p, q in zip(closed[:-1], closed[1:]) for t in np.linspace(0, 1, 20)[:, None]])
    assert cKDTree(fine).query(pts)[0].max() < 2  # within 2 m all the way round on a 12 m road
    text = (folder / "coconut-monza.xml").read_text(encoding="utf-8")
    root = ET.fromstring(re.sub(r"<!DOCTYPE.*?\]>", "", text, flags=re.S).replace("&default-surfaces;", ""))
    assert len(root.findall(".//section[@name='Track Segments']/section")) == len(segs) == 400
    assert (folder / "HOW_TO.txt").exists()


def test_track_is_recognised_as_a_speed_dreams_circuit(tmp_path):
    # LibreCorsas launcher spots a Speed Dreams circuit by its params type trackdef .... named after its folder
    folder, _ = speed_dreams.write(steer.start_genome("Circle"), tmp_path, "coconut-circle")
    xml = (folder / "coconut-circle.xml").read_text(encoding="utf-8")
    assert re.search(r"""(?is)<params\b[^>]*\btype\s*=\s*["']trackdef["']""", xml)
    assert "Track Segments" in xml


def test_track_names_a_shareable_licence(tmp_path):
    # LibreCorsa converts a circuit only if a readme names a licence like CC BY 4.0 with nothing that takes
    # it back ...... personal use or NC or ND or all rights reserved or without permission and so on
    folder, _ = speed_dreams.write(steer.start_genome("Circle"), tmp_path, "coconut-circle")
    readme = (folder / "README.txt").read_text(encoding="utf-8")
    assert config.TRACK_LICENCE in readme and config.TRACK_LICENCE_URL in readme
    assert f"Copyright (c) {config.TRACK_AUTHOR}" in readme
    banned = r"personal use|rights reserved|permission|LGPL|(?<![A-Za-z])(NC|ND)(?![A-Za-z])|may not|do not"
    for text in [readme, (folder / "coconut-circle.xml").read_text(encoding="utf-8")[:600]]:
        assert not re.search(banned, text, re.I)


def test_speed_dreams_car_converts_like_the_saved_one():
    sd = next(iter(sorted(config.ROOT.glob("speed-dreams*"))), None)
    if sd is None:
        pytest.skip("Speed Dreams isn't installed in the project folder")
    sys.path.insert(0, str(config.ROOT / "scripts"))
    import convert_sd_car
    cars = sd / "share" / "games" / "speed-dreams-2" / "cars"
    car = cars / "models" / "sc-cavallo-360" / "sc-cavallo-360.xml"
    pars = convert_sd_car.convert(car, cars / "categories" / "Supercars.xml")
    assert pars["general"]["m"] == 1360 and 300e3 < pars["engine"]["pow_max"] < 330e3
    assert len(pars["gearbox"]["i_trans"]) == 6 and pars["gearbox"]["i_trans"] == sorted(pars["gearbox"]["i_trans"])
    saved = (config.ROOT / "cars" / "sc-cavallo-360.ini").read_text(encoding="utf-8")
    assert f'"pow_max": {pars["engine"]["pow_max"]}' in saved  # cars/ holds what the converter makes
