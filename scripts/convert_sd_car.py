"""turn a Speed Dreams car into a car file for our lap simulator .... cars/<name>.ini

reads the cars own xml and its categorys xml .. the cars values win and the category fills the rest
.... and maps them to the simulators format with the same settings as F1_Shanghai.ini
mass and axle positions and weight split -> lf lr ...... wheel positions -> track widths
Cx * front area -> c_w_a ... Speed Dreams lift is Clift * v^2 in newtons and ours is
  0.5 * rho * c_z_a * v^2 so c_z_a = Clift / (0.5 * rho)
the torque curve -> peak power and the revs it falls off at ...... our engine is a power curve
gear * final drive -> i_trans the other way round .... wheel turns per engine turn
tyres ... circumference from rim and width and profile .... grip mu for both directions

python scripts/convert_sd_car.py "speed-dreams 2.4.2" sc-cavallo-360
"""
import argparse
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# so python scripts/x.py finds coconut
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from coconut import config

RHO = 1.18  # kg/m3 .. the simulators air density in its own car files


def load(path):
    # a Speed Dreams params file -> a dict of Section/Sub/name -> value ... eg Car/mass -> 1360.0
    text = re.sub(r"<!DOCTYPE.*?\]>|<!DOCTYPE[^>]*>", "", Path(path).read_text(encoding="utf-8", errors="ignore"),
                  flags=re.S)
    text = re.sub(r"&[\w-]+;", "", text)
    out = {}

    def walk(node, where):
        for c in node:
            if c.tag == "section":
                walk(c, where + [c.get("name")])
            elif c.tag in ("attnum", "attstr"):
                v = c.get("val")
                out["/".join(where + [c.get("name")])] = float(v) if c.tag == "attnum" else v
    walk(ET.fromstring(text), [])
    return out


def convert(car_xml, category_xml):
    # -> the simulators veh_pars dict for this car
    p = {**load(category_xml), **load(car_xml)}  # the cars own values win
    get = lambda k: p[k]

    # where the weight sits .. axles from the cars xpos split by the front-rear weight repartition
    wheelbase = get("Front Axle/xpos") - get("Rear Axle/xpos")
    front = get("Car/front-rear weight repartition")
    track = lambda axle: 2 * abs(get(f"{axle} Right Wheel/ypos"))

    # the engine .... power = torque * revs at every point of the torque curve
    points = [k for k in p if k.startswith("Engine/data points/") and k.endswith("/rpm")]
    curve = sorted((p[k], p[k.replace("/rpm", "/Tq")]) for k in points)
    power = [(rpm, tq * rpm * 2 * math.pi / 60) for rpm, tq in curve]
    limiter = get("Engine/revs limiter")
    usable = [(r, w) for r, w in power if r <= limiter]
    n_max, pow_max = max(usable, key=lambda x: x[1])
    # our power curve drops by pow_diff at n_begin and n_end ...... take n_begin where power is ~75% of the peak
    n_begin = max(r for r, w in usable if r < n_max and w <= 0.75 * pow_max)
    pow_diff = pow_max - dict(power)[n_begin]
    n_end = max(n_max + (n_max - n_begin), limiter + 100)  # must be above the shift revs

    final = get("Rear Differential/ratio")
    gears = [get(f"Gearbox/gears/{g}/ratio") for g in range(1, 9) if f"Gearbox/gears/{g}/ratio" in p]

    def tyre(axle):
        w = f"{axle} Right Wheel"
        sidewall = get(f"{w}/tire width") / 1000 * get(f"{w}/tire height-width ratio")
        diameter = get(f"{w}/rim diameter") * 0.0254 + 2 * sidewall
        return {"circ_ref": round(math.pi * diameter, 3), "fz_0": round(get("Car/mass") * config.G / 4),
                "mux": get(f"{w}/mu"), "muy": get(f"{w}/mu"), "dmux_dfz": -5.0e-5, "dmuy_dfz": -5.0e-5}

    return {
        "powertrain_type": "combustion",
        "general": {"lf": round(wheelbase * (1 - front), 3), "lr": round(wheelbase * front, 3),
                    "h_cog": get("Car/GC height"), "sf": track("Front"), "sr": track("Rear"),
                    "m": get("Car/mass"), "f_roll": 0.015,
                    "c_w_a": round(get("Aerodynamics/Cx") * get("Aerodynamics/front area"), 4),
                    "c_z_a_f": round(get("Aerodynamics/front Clift") / (0.5 * RHO), 4),
                    "c_z_a_r": round(get("Aerodynamics/rear Clift") / (0.5 * RHO), 4),
                    "g": config.G, "rho_air": RHO, "drs_factor": 0.0},
        "engine": {"topology": "RWD", "pow_max": round(pow_max), "pow_diff": round(pow_diff),
                   "n_begin": n_begin, "n_max": n_max, "n_end": n_end, "be_max": 100.0,
                   "pow_e_motor": 0, "eta_e_motor": 0.9, "eta_e_motor_re": 0.15, "eta_etc_re": 0.10,
                   "vel_min_e_motor": 27.777, "torque_e_motor_max": 0.0},
        "gearbox": {"i_trans": [round(1 / (g * final), 4) for g in gears],
                    "n_shift": [limiter - 200] * len(gears),
                    "e_i": [round(1.04 + 0.04 * g, 3) for g in gears],  # more rotating inertia in low gears
                    "eta_g": 0.95},
        "tires": {"f": tyre("Front"), "r": tyre("Rear"), "tire_model_exp": 2.0},
    }


def write(pars, path, source):
    # the simulators ini format ... a VEH_PARS section holding one JSON-like dict
    body = json.dumps(pars, indent=2).replace("\n", "\n" + " " * 9)
    Path(path).write_text(f"# made by scripts/convert_sd_car.py from Speed Dreams' {source}\n"
                          f"[VEH_PARS]\nveh_pars={body}\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("speed_dreams", help="the Speed Dreams install folder, e.g. \"speed-dreams 2.4.2\"")
    parser.add_argument("car", help="the car's folder name in cars/models, e.g. sc-cavallo-360")
    args = parser.parse_args()
    cars = Path(args.speed_dreams) / "share" / "games" / "speed-dreams-2" / "cars"
    car_xml = cars / "models" / args.car / f"{args.car}.xml"
    category = load(car_xml)["Car/category"]
    pars = convert(car_xml, cars / "categories" / f"{category}.xml")
    out = config.ROOT / "cars" / f"{args.car}.ini"
    write(pars, out, f"{args.car} ({category})")
    print("wrote", out)
    for k in ["general", "engine", "gearbox"]:
        print(k, pars[k])
    print("tires", pars["tires"]["f"], pars["tires"]["r"])


if __name__ == "__main__":
    main()
