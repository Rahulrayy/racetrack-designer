"""steering .. the steps small MAP-Elites map and its options and the window with starts Explore paging export"""
import os
import pickle
import time
from multiprocessing import Pool
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backend_bases import MouseEvent
from coconut import draw_window, steer, steer_window, track_io, validity, tracks


def fake_feel(zones=2, g=1.8, near=0.03, straights=2, pins=1, q=30):
    return {"braking_zones": zones, "peak_g": g, "near_peak_g": near, "straights": straights, "hairpins": pins,
            "quality": q}


def button(fig, text):
    # press a window button by its label like Export track or by how it starts like more G
    b = next(b for b in fig._keep if b.label.get_text() == text or b.label.get_text().startswith(text + " ("))
    b._observers.process("clicked", None)


def click(fig, x, y):
    # a mouse press at x y in pixels
    fig.canvas.callbacks.process("button_press_event", MouseEvent("button_press_event", fig.canvas, x, y, button=1))


def explore(fig):
    # press Explore and run it to the end ... Agg has no timer loop so the poll runs by hand
    next(b for b in fig._keep if b.label.get_text().startswith("Explore"))._observers.process("clicked", None)
    s = fig._steer
    while not s["explore"]["done"]:
        s["explore"]["timer"].callbacks[0][0]()
        time.sleep(0.1)


def test_every_start_is_a_valid_track():
    names = steer.starts()
    assert "Circle" not in names and "Monza" in names and len(names) >= 20
    for name in names + ["Circle"]:  # the circle still starts from --start circle
        assert validity.check(tracks.centreline(steer.start_genome(name)))[0], name


def test_options_prefer_the_same_track_with_more_of_what_was_asked():
    f0 = fake_feel()
    st = steer.begin(np.zeros((10, 2)), f0)
    near = fake_feel(g=1.9)                 # more G with nothing else changed
    far = fake_feel(g=2.1, pins=3, zones=5)  # more G too but a different track
    back = fake_feel(g=1.6)                 # the other way
    steer.apply(st, [(np.ones((10, 2)) * k, f) for k, f in enumerate([far, near, back])])
    assert len(st["cells"]) == 4  # the start and three new styles
    more = steer.options(st, "peak_g", 1)
    assert [m["feel"] for m in more] == [near, far]  # least other change first
    assert [m["feel"] for m in steer.options(st, "peak_g", -1)] == [back]
    assert steer.counts(st)[("hairpins", 1)] == 1  # far gained hairpins


def test_a_better_track_takes_its_style():
    st = steer.begin(np.zeros((10, 2)), fake_feel())
    weak, strong = fake_feel(g=1.9, q=20), fake_feel(g=1.9, q=40)  # same style
    steer.apply(st, [(np.ones((10, 2)), weak), (np.ones((10, 2)) * 2, strong)])
    assert len(st["cells"]) == 2 and st["cells"][steer.cell_of(strong)]["feel"] is strong


def test_exploring_the_circle_finds_braking_zones():
    g = steer.start_genome("Circle")
    f0, _ = steer.drive(g)
    assert f0["braking_zones"] == 0  # flat out all the way round
    with Pool(4) as pool:
        st = steer.explore(g, f0, pool, laps=8, workers=4, log=None)
    assert st["driven"] == 8
    best = steer.options(st, "braking_zones", 1)
    assert best and all(m["feel"]["braking_zones"] >= 1 for m in best)


def test_children_never_loop_forever_when_everything_breaks(monkeypatch):
    st = steer.begin(steer.start_genome("Monza"), fake_feel())
    monkeypatch.setattr(steer.validity, "check", lambda line: (False, "broken"))
    out = steer.jobs(st, np.random.default_rng(0), 8)
    assert out == [] and st["invalid"] == 160  # gave up after 20 tries per child
    assert st["step"] < 0.05  # and will try smaller changes next


def test_f1_uses_its_own_bins_and_workers_drive_f1(monkeypatch):
    monkeypatch.setattr(steer.config, "CAR", "F1")
    monkeypatch.setitem(os.environ, "COCONUT_CAR", "F1")  # workers start fresh and read it from here
    assert steer.cell_of(fake_feel(g=4.0))[1] == 2  # 4.0 G is in the third F1 bin ..... 3.26 + 2 * 0.27 = 3.80
    assert steer.min_move("peak_g") > 0.07
    with Pool(2) as pool:
        (_, f), = pool.map(steer.evaluate, [steer.start_genome("Monza")])
    assert f["peak_g"] > 3  # Formula E never gets near 3 G


def test_export_writes_a_closed_4km_centreline(tmp_path):
    g = steer.start_genome("Monza")
    line_csv, points_csv = steer.export(g, tmp_path / "monza")
    line = np.loadtxt(line_csv, delimiter=",")
    assert line.shape == (800, 4) and np.allclose(line[:, 2:], 6.0)  # 5 m steps and 6 m each side
    assert abs(tracks.length(line[:, :2]) - 4000) < 2
    assert open(line_csv).readline().startswith("# x_m,y_m,w_tr_right_m,w_tr_left_m")
    assert np.allclose(np.loadtxt(points_csv, delimiter=","), g, atol=1e-3)


def test_window_explores_and_takes_an_option():
    with Pool(4) as pool:
        fig = steer_window.open_steering("Monza", pool, budget_s=1, log=lambda x: None)
        s = fig._steer
        button(fig, "Fewer straights")
        assert s["explore"] is None and "Explore first" in s["msg"]  # nothing runs until Explore is clicked
        explore(fig)
        assert not any(b.label.get_text() == "Fewer straights (0)" for b in fig._keep)
        button(fig, "Fewer straights")
        assert s["picks"], s["msg"]
        assert s["picks"][0]["feel"]["straights"] < s["trail"][0]["feel"]["straights"]


def test_every_option_is_reachable_by_paging():
    with Pool(4) as pool:
        fig = steer_window.open_steering("Monza", pool, budget_s=6, log=lambda x: None)
        s = fig._steer
        explore(fig)
        count = lambda b: int(b.label.get_text().split("(")[1][:-1])  # a label like less G 31 -> 31
        b = max(fig._keep[:10], key=count)  # the button with the most options
        n = count(b)
        assert n > steer.N_PICKS
        b._observers.process("clicked", None)
        assert len(s["picks"]) == n  # all of them not just 4
        button(fig, ">")
        assert s["page"] == 1
        want = s["picks"][steer.N_PICKS]  # option 5
        fig.canvas.draw()
        click(fig, *fig.axes[3].transAxes.transform((0.5, 0.5)))  # the first option box
        assert s["trail"][-1]["feel"] is want["feel"]


def test_a_click_without_a_drag_is_not_an_edit():
    with Pool(2) as pool:
        fig = steer_window.open_steering("Monza", pool, log=lambda x: None)
        s, ax = fig._steer, fig.axes[1]
        fig.canvas.draw()
        x, y = ax.transData.transform(s["genome"][0])
        for name in ("button_press_event", "button_release_event"):
            fig.canvas.callbacks.process(name, MouseEvent(name, fig.canvas, x, y, button=1))
        assert len(s["trail"]) == 1


def test_chooser_hands_back_the_picked_car():
    picked = []
    fig = steer_window.choose_start(lambda name, car: picked.append((name, car)), car="FE")
    fig.canvas.draw()
    click(fig, *fig._cars["F1"].transAxes.transform((0.5, 0.5)))  # the Formula 1 card
    assert fig._car() == "F1"
    monza = next(a for a in fig.axes if a.get_title() == "Monza")
    click(fig, *monza.transAxes.transform((0.5, 0.5)))
    assert picked == [("Monza", "F1")]


def test_export_button_writes_csv_and_speed_dreams_track(tmp_path):
    with Pool(2) as pool:
        fig = steer_window.open_steering("Monza", pool, save_dir=tmp_path, log=lambda x: None)
        button(fig, "Export track")
    names = sorted(p.name for p in tmp_path.iterdir())
    assert any(n.endswith("_centreline.csv") for n in names) and any(n.endswith("_points.csv") for n in names)
    sd = [p for p in tmp_path.iterdir() if p.is_dir() and p.name.startswith("coconut-monza-")]
    assert sd and (sd[0] / f"{sd[0].name}.xml").exists() and (sd[0] / "README.txt").exists()


def two_steps():
    g = steer.start_genome("Monza")
    return [{"how": "Monza", "genome": g, "feel": fake_feel()},
            {"how": "more G", "genome": tracks.normalise(g * [1.1, 0.9]), "feel": fake_feel(g=1.9)}]


def test_a_saved_trail_opens_again_step_by_step(tmp_path):
    trail = two_steps()
    path = track_io.save(trail, tmp_path / "monza_1")
    name, steps = track_io.load(path)
    assert name == "Monza" and [t["how"] for t in steps] == ["Monza", "more G"]
    for a, b in zip(trail, steps):
        assert np.allclose(a["genome"], b["genome"], atol=0.01)


def test_exported_and_old_files_open_as_a_start(tmp_path):
    g = steer.start_genome("Monza")
    line_csv, points_csv = steer.export(g, tmp_path / "monza")
    _, (step,) = track_io.load(points_csv)
    assert np.allclose(step["genome"], g, atol=0.01)
    _, (step,) = track_io.load(line_csv)  # a centreline fitted back to 10 points
    fit, line = tracks.centreline(step["genome"]), np.loadtxt(line_csv, delimiter=",")[:, :2]
    assert validity.check(fit)[0]
    assert np.mean(np.min(np.linalg.norm(line[:, None] - fit[None, ::4], axis=2), axis=1)) < 60
    with open(tmp_path / "old.pkl", "wb") as fh:  # how Save trail wrote trails before
        pickle.dump(two_steps(), fh)
    assert [t["how"] for t in track_io.load(tmp_path / "old.pkl")[1]] == ["Monza", "more G"]


def test_files_that_arent_tracks_say_why(tmp_path):
    (tmp_path / "five.csv").write_text("x,y\n" + "\n".join(f"{k},{k * k}" for k in range(5)))
    (tmp_path / "notes.json").write_text('{"hello": 1}')
    (tmp_path / "track.xml").write_text("<x/>")
    for name, words in [("five.csv", "5 points"), ("notes.json", "no steps"), ("track.xml", "can't open"),
                        ("missing.json", "doesn't exist")]:
        try:
            track_io.load(tmp_path / name)
            assert False, name
        except ValueError as e:
            assert words in str(e), (name, e)


def test_save_then_open_in_the_window_brings_the_trail_back(tmp_path):
    with Pool(2) as pool:
        fig = steer_window.open_steering("Monza", pool, save_dir=tmp_path, log=lambda x: None,
                                         steps=[{k: t[k] for k in ("how", "genome")} for t in two_steps()])
        s = fig._steer
        assert [t["how"] for t in s["trail"]] == ["Monza", "more G"] and all(t["feel"] for t in s["trail"])
        button(fig, "Save trail")
        saved = next(tmp_path.glob("*.json"))
        del s["trail"][1:]
        fig2 = steer_window.open_steering("Circle", pool, save_dir=tmp_path, log=lambda x: None,
                                          ask=lambda: str(saved))
        button(fig2, "Open...")
        assert [t["how"] for t in fig2._steer["trail"]] == ["Monza", "more G"], fig2._steer["msg"]
        fig3 = steer_window.open_steering("Circle", pool, log=lambda x: None, ask=lambda: str(tmp_path / "nope.csv"))
        button(fig3, "Open...")
        assert "Couldn't open" in fig3._steer["msg"] and len(fig3._steer["trail"]) == 1


def test_chooser_opens_a_saved_track(tmp_path):
    path = track_io.save(two_steps(), tmp_path / "t")
    picked = []
    fig = steer_window.choose_start(lambda *a: picked.append(a), car="FE", ask=lambda: str(path))
    fig.canvas.draw()
    click(fig, *fig._cards["open"].transAxes.transform((0.5, 0.5)))
    (name, car, steps), = picked
    assert name == "Monza" and car == "FE" and len(steps) == 2


def oval(n=10):
    # 10 canvas points round an oval in the middle of the drawing canvas
    a = np.arange(n) * 2 * np.pi / n
    return np.column_stack((50 + 35 * np.cos(a), 50 + 20 * np.sin(a)))


def test_a_drawn_shape_is_checked_like_any_track():
    genome, why = draw_window.check_shape(oval())
    assert why == "" and abs(tracks.length(tracks.centreline(genome)) - 4000) < 2
    bowtie = oval()[[0, 1, 2, 3, 4, 9, 8, 7, 6, 5]]  # the second half the wrong way round crosses the first
    assert draw_window.check_shape(bowtie)[0] is None
    assert "on top of each other" in draw_window.check_shape(np.vstack((oval()[:9], oval()[:1] + 0.5)))[1]
    assert draw_window.check_shape(oval()[:7])[1] == "place 3 more points"


def test_drawing_ten_points_hands_back_a_genome():
    got = []
    fig = draw_window.open_draw(got.append, log=lambda x: None)
    s, ax = fig._draw, fig.axes[0]
    fig.canvas.draw()
    for x, y in oval():
        click(fig, *ax.transData.transform((x, y)))
    assert len(s["pts"]) == 10 and s["genome"] is not None
    button(fig, "Undo point")
    assert len(s["pts"]) == 9 and s["genome"] is None
    button(fig, "Start designing")  # not ready .. nothing happens
    assert not got
    click(fig, *ax.transData.transform(oval()[9]))
    button(fig, "Start designing")
    assert len(got) == 1 and validity.check(tracks.centreline(got[0]))[0]


def test_random_tracks_are_valid_and_differ():
    rng = np.random.default_rng(1)
    shapes = [draw_window.random_shape(rng) for _ in range(5)]
    for p in shapes:
        assert draw_window.check_shape(p)[0] is not None
    assert not np.allclose(shapes[0], shapes[1])
    fig = draw_window.open_draw(lambda g: None, mode="random", rng=rng, log=lambda x: None)
    before = np.array(fig._draw["pts"])
    assert fig._draw["genome"] is not None
    button(fig, "Random")
    assert fig._draw["genome"] is not None and not np.allclose(before, fig._draw["pts"])


def test_chooser_opens_the_drawing_window_and_starts_from_it():
    picked = []
    fig = steer_window.choose_start(lambda *a: picked.append(a), car="STOCK")
    fig.canvas.draw()
    click(fig, *fig._cards["random"].transAxes.transform((0.5, 0.5)))
    button(fig._drawing, "Start designing")
    (name, car, steps), = picked
    assert name == "Random" and car == "STOCK" and steps[0]["how"] == "Random"
    click(fig, *fig._cards["custom"].transAxes.transform((0.5, 0.5)))
    assert fig._drawing._draw["pts"] == []


def test_picking_a_circuit_closes_an_open_drawing_window():
    picked = []
    fig = steer_window.choose_start(lambda *a: picked.append(a))
    fig.canvas.draw()
    click(fig, *fig._cards["custom"].transAxes.transform((0.5, 0.5)))
    first = fig._drawing
    click(fig, *fig._cards["random"].transAxes.transform((0.5, 0.5)))
    shown = lambda f: any(plt.figure(n) is f for n in plt.get_fignums())  # numbers get reused .. so by figure
    assert not shown(first)  # one drawing window at a time
    drawing = fig._drawing
    monza = next(a for a in fig.axes if a.get_title() == "Monza")
    click(fig, *monza.transAxes.transform((0.5, 0.5)))
    assert picked[0][0] == "Monza" and not shown(drawing)


def test_the_drawing_windows_back_button_says_close_without_a_start_screen():
    fig = draw_window.open_draw(lambda g: None, back="Close")
    assert any(b.label.get_text() == "Close" for b in fig._keep)
    fig = draw_window.open_draw(lambda g: None)
    assert any(b.label.get_text() == "Back to start screen" for b in fig._keep)


def test_steering_starts_from_a_drawn_track():
    with Pool(2) as pool:
        fig = steer_window.open_steering("Custom", pool, log=lambda x: None,
                                         steps=[{"how": "Custom", "genome": draw_window.check_shape(oval())[0]}])
    assert fig._steer["trail"][0]["how"] == "Custom" and fig._steer["trail"][0]["feel"] is not None

