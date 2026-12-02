"""simulator wrapper around TUMFTM laptime-simulation ...... drive one lap and get speed and curvature

drives the centreline with the chosen car ..... config.CAR is Formula E or Formula 1 or a stock car or Speed
  Dreams supercar .. plotting and printing off
calls the simulators Track Car Driver and Lap classes directly instead of its main_laptimesim.py
  so the pinned-version check and the file outputs are skipped
gives an empty quadprog placeholder module ... trajectory_planning_helpers imports it but the
  optimiser that needs it is never called
fixes the F1 cars engine curve on newer NumPy in load_simulator ..... without touching the simulator
parallel safety .... each worker writes its raceline and track parameters to its own folder
  <system temp>/coconut_sim/worker_<id>/ with track name Generated_<id> ..... so the simulators own files
  are never touched and workers never clash
"""

import contextlib
import io
import json
import math
import sys
import tempfile
import types
from pathlib import Path
import numpy as np
from coconut import config

# the sim needs its input as files ...... keep them out of OneDrive which slows every lap by ~20% syncing them
SIM_TMP = Path(tempfile.gettempdir()) / "coconut_sim"
# the cars set up the way the simulators own main_laptimesim.py does ..... FE and F1 come with the simulator
# the stock car and the Speed Dreams car are in our cars/ folder .. see cars/README.md
VEHICLES = config.SIM_DIR / "laptimesim" / "input" / "vehicles"
CARS = {
    "FE": {"path": VEHICLES / "FE_Berlin.ini", "series": "FE", "name": "Formula E",
           "top_speed_ms": 225 / 3.6,  # rule limit ... without it the car passes 225 ..... 225.03 km/h and 0.03 s a lap
           "energy_j": 4.58e6},        # battery energy per lap ...... FE Berlin
    "F1": {"path": VEHICLES / "F1_Shanghai.ini", "series": "F1", "name": "Formula 1",
           "top_speed_ms": np.inf,
           "energy_j": 4.0e6},         # 4 MJ a lap .. the simulators qualifying mode
    "STOCK": {"path": config.ROOT / "cars" / "StockLight_01.ini", "series": "F1", "name": "Stock car",
              "top_speed_ms": np.inf,
              "energy_j": 0.0},        # petrol only ... no electric motor so it runs on the hybrid car class with 0 kW
    "SD360": {"path": config.ROOT / "cars" / "sc-cavallo-360.ini", "series": "F1", "name": "Speed Dreams Cavallo 360",
              "top_speed_ms": np.inf,
              "energy_j": 0.0},        # Speed Dreams own supercar ..... converted by scripts/convert_sd_car.py
}

def load_simulator():
    # import the simulator ...... add the checkout to sys.path and put an empty quadprog in place
    if "quadprog" not in sys.modules:
        sys.modules["quadprog"] = types.ModuleType("quadprog")
    sim_dir = str(config.SIM_DIR)
    if sim_dir not in sys.path:
        sys.path.insert(0, sim_dir)
    import laptimesim  # noqa .... imports all its submodules
    # the F1 engine ...... its power curve gives a 1 element array at one rpm like array 412000
    # and torque() does float() on it which newer NumPy refuses .... same sum taking the one value out first
    hybrid = laptimesim.src.car_hybrid.CarHybrid
    hybrid.torque = lambda self, n: float(np.ravel(self._CarHybrid__power_engine(n=n))[0]) / (2 * math.pi * n)
    return laptimesim


TRACK_OPTS = {"flip_track": False,
              "mu_weather": 1.0,
              "interp_stepsize_des": config.SAMPLE_STEP_M,
              "curv_filt_width": 10.0,
              "use_drs1": False,
              "use_drs2": False,
              "use_pit": False}

SOLVER_OPTS = {"vehicle": None,                  # set from the car in drive()
               "series": None,
               "limit_braking_weak_side": "FA",
               "v_start": 100.0 / 3.6,
               "find_v_start": True,
               "max_no_em_iters": 5,
               "es_diff_max": 1.0}

DRIVER_OPTS = {"vel_subtr_corner": 0.5,
               "vel_lim_glob": None,             # the cars top speed goes to the track instead in drive()
               "yellow_s1": False,
               "yellow_s2": False,
               "yellow_s3": False,
               "yellow_throttle": 0.3,
               "initial_energy": None,           # set from the car in drive()
               "em_strategy": "FCFB",            # FE requires FCFB and its fine for F1 too
               "use_recuperation": True,
               "use_lift_coast": False,
               "lift_coast_dist": 10.0}

DEBUG_OPTS = {"use_plot": False,
              "use_debug_plots": False,
              "use_plot_comparison_tph": False,
              "use_print": False,
              "use_print_result": False}


def write_inputs(points, worker_id):
    # this workers raceline csv and track parameter file -> name and csv path and ini path
    name = f"Generated_{worker_id}"
    folder = SIM_TMP / f"worker_{worker_id}"
    folder.mkdir(parents=True, exist_ok=True)

    csv_path = folder / f"{name}.csv"
    np.savetxt(csv_path, points, fmt="%.4f", delimiter=",", header="x_m,y_m")

    length = float(np.sum(np.linalg.norm(np.diff(np.vstack((points, points[:1])), axis=0), axis=1)))
    pars = {name: {"s12": length / 3.0, "s23": 2.0 * length / 3.0, "mu_mean": 1.0,
                   "drs1_act": 0.0, "drs1_deact": 0.0, "drs2_act": 0.0, "drs2_deact": 0.0,
                   "pitspeed": 22.222, "pit_in": 0.0, "pit_out": 0.0}}
    ini_path = folder / "track_pars.ini"
    ini_path.write_text("[TRACK_PARS]\ntrack_pars=" + json.dumps(pars) + "\n")
    return name, str(csv_path), str(ini_path)


def drive(points, worker_id=0):
    # one lap of an unclosed N by 2 centreline in metres with config.CAR .. about 0.6 s
    # -> a dict of success lap_time_s speed_ms curvature distance_m error ...... profiles have one value per point
    points = np.asarray(points, dtype=float)
    if np.allclose(points[0], points[-1]):
        points = points[:-1]

    sim = load_simulator()
    name, csv_path, ini_path = write_inputs(points, worker_id)
    c = CARS[config.CAR]
    car_class = sim.src.car_electric.CarElectric if c["series"] == "FE" else sim.src.car_hybrid.CarHybrid

    try:
        with contextlib.redirect_stdout(io.StringIO()):
            track = sim.src.track.Track(pars_track=dict(TRACK_OPTS, trackname=name),
                                        parfilepath=ini_path,
                                        trackfilepath=csv_path,
                                        vel_lim_glob=c["top_speed_ms"])
            car = car_class(parfilepath=str(c["path"]))
            driver = sim.src.driver.Driver(carobj=car, pars_driver=dict(DRIVER_OPTS, initial_energy=c["energy_j"]),
                                           trackobj=track, stepsize=track.stepsize)
            lap = sim.src.lap.Lap(driverobj=driver, trackobj=track,
                                  pars_solver=dict(SOLVER_OPTS, vehicle=c["path"].name, series=c["series"]),
                                  debug_opts=dict(DEBUG_OPTS))
            lap.simulate_lap()
    except Exception as exc:  # the simulator signals failed laps with RuntimeError and friends
        return {"success": False, "error": f"{type(exc).__name__}: {exc}"}

    return {"success": True, "error": "",
            "lap_time_s": float(lap.t_cl[-1]),
            "speed_ms": np.asarray(lap.vel_cl[:-1]),      # m/s
            "curvature": np.asarray(track.kappa),         # 1/m
            "distance_m": np.asarray(track.dists_cl[:-1])}  # from the start line
