"""how a lap feels ..... the numbers you steer by and see next to each track

steer axes ...... config.axes() ... braking zones and peak cornering G and share of the lap near peak G
               and flat-out straights and hairpins
also shown .. average speed and lap time and flow and mean G in corners and handedness
quality ..... standard deviation of speed ... a mix of fast and slow sections scores higher
marks .. where on the track the feel comes from for drawing it .... centreline point indices
          brake is where each braking zone starts ..... peak_g is the hardest corner
          straights are flat-out stretches as first and last pairs .. hairpins is the tightest point of each

describe(lap) takes what simulate.drive returns and gives a dict ... or None for a failed lap
"""
import numpy as np
from coconut import config

FLAT_OUT = 0.97        # within 3% of the laps top speed counts as flat out
MIN_STRAIGHT_M = 150   # shorter flat-out bits arent worth marking
HAIRPIN_M = 40         # a corner this tight or tighter is a hairpin .. radius in m


def braking_starts(kmh, drop=config.BRAKING_DROP_KMH):
    # index of the top speed before each braking zone .... in the profiles own order
    shift = int(np.argmax(kmh))
    v = np.roll(kmh, -shift)  # start at the fastest point so no zone gets cut in two by the start line
    starts, peak, peak_i, low, braking = [], v[0], 0, v[0], False
    for i, x in enumerate(v):
        if braking:
            low = min(low, x)
            if x > low + drop:  # back on the power ...... ready for the next one
                braking, peak, peak_i = False, x, i
        else:
            if x >= peak:
                peak, peak_i = x, i
            if x < peak - drop:  # 220 -> 199 km/h counts ..... a 10 km/h lift doesnt
                braking, low = True, x
                starts.append((peak_i + shift) % len(v))
    return starts


def straights(kmh, step_m):
    # flat-out stretches as first and last index pairs .... eg 700 to 40 wraps over the start line
    shift = int(np.argmin(kmh))  # start at the slowest point which is never on a straight
    fast = np.roll(kmh, -shift) >= FLAT_OUT * kmh.max()
    out, i, n = [], 0, len(kmh)
    while i < n:
        if fast[i]:
            j = i
            while j + 1 < n and fast[j + 1]:
                j += 1
            if (j - i + 1) * step_m >= MIN_STRAIGHT_M:
                out.append(((i + shift) % n, (j + shift) % n))
            i = j
        i += 1
    return out


def corners(cornering):
    # each corner as an index array ...... a corner is a run of cornering points ..... eg two corners give two arrays
    n = len(cornering)
    if cornering.all():
        return [np.arange(n)]
    if not cornering.any():
        return []
    shift = int(np.argmin(cornering))  # start on a straight bit so no corner is cut by the start line
    out, run = [], []
    for i in range(n):
        k = (i + shift) % n
        if cornering[k]:
            run.append(k)
        elif run:
            out.append(np.array(run))
            run = []
    return out + ([np.array(run)] if run else [])


def hairpins(curvature, cornering):
    # tightest point of each corner tighter than HAIRPIN_M .... eg 412 means one hairpin at point 412
    out = []
    for c in corners(cornering):
        k = c[np.argmax(np.abs(curvature[c]))]
        if abs(curvature[k]) > 1 / HAIRPIN_M:
            out.append(int(k))
    return out


def handed(curvature, cornering, dt):
    # 0 means it turns left and right equally ..... 1 means every corner turns the same way like a plain loop
    left = dt[cornering & (curvature > 0)].sum()
    right = dt[cornering & (curvature < 0)].sum()
    return float(abs(left - right) / max(left + right, 1e-9))


def cornering_g(speed_ms, curvature):
    return speed_ms ** 2 * np.abs(curvature) / config.G


def describe(lap):
    if not lap["success"]:
        return None
    kmh = lap["speed_ms"] * 3.6
    g = cornering_g(lap["speed_ms"], lap["curvature"])
    step = lap["distance_m"][1] - lap["distance_m"][0]
    dt = step / lap["speed_ms"]  # time spent at each point so the shares below are shares of lap time
    cornering = np.abs(lap["curvature"]) > 1 / config.CORNER_RADIUS_M
    avg_kmh = float((lap["distance_m"][-1] + step) / lap["lap_time_s"] * 3.6)
    starts = braking_starts(kmh)
    st = straights(kmh, step)
    pins = hairpins(lap["curvature"], cornering)
    return {
        "braking_zones": len(starts),
        "peak_g": float(g.max()),
        "corner_g_mean": float((g * dt)[cornering].sum() / dt[cornering].sum()) if cornering.any() else 0.0,
        "avg_kmh": avg_kmh,
        "lap_time_s": lap["lap_time_s"],
        "flow": avg_kmh / float(kmh.max()),  # 0.9 keeps nearly all its speed ... 0.6 is stop-start
        "near_peak_g": float(dt[g > config.NEAR_PEAK_G * g.max()].sum() / dt.sum()),
        "straights": len(st),
        "hairpins": len(pins),
        "handed": handed(lap["curvature"], cornering, dt),
        "quality": float(kmh.std()),
        "marks": {"brake": starts, "peak_g": int(np.argmax(g)), "straights": st, "hairpins": pins},
    }
