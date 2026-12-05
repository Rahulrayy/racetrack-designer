"""validity checks .. broken tracks are thrown out before they are driven

a track is rejected before simulation if any check fails
it crosses itself ... shapely LineString.is_simple
two non-neighbouring sections come closer than the track width + a 3 m margin = 15 m ...... non-neighbouring
  means more than NEIGHBOUR_ARC_M apart along the track
any corner is tighter than the minimum radius of 10 m ... from the centreline curvature
see config.py for why those limits
explain says the same and also where ...... the centreline points to mark for the window
"""

import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString
from coconut import config
from coconut.tracks import curvature

# points closer than this along the track count as the same section ...... must exceed the length of
# the tightest allowed hairpin ... pi * 10 m = 31 m ...... whose legs are legitimately close together
NEIGHBOUR_ARC_M = 100.0


def crossing(points):
    # the index of a segment that crosses another .... the first found ...... for marking it
    closed = np.vstack((points, points[:1]))
    a, b = closed[:-1], closed[1:]
    n = len(a)
    d = b - a
    for i in range(n):
        # every segment against segment i at once
        p, r = a[i], d[i]
        q, sv = a, d
        den = r[0] * sv[:, 1] - r[1] * sv[:, 0]
        with np.errstate(divide="ignore", invalid="ignore"):
            t = ((q[:, 0] - p[0]) * sv[:, 1] - (q[:, 1] - p[1]) * sv[:, 0]) / den
            u = ((q[:, 0] - p[0]) * r[1] - (q[:, 1] - p[1]) * r[0]) / den
        hit = (den != 0) & (t > 0) & (t < 1) & (u > 0) & (u < 1)
        hit[[i, (i - 1) % n, (i + 1) % n]] = False
        if hit.any():
            return i
    return 0


def explain(points):
    # ok and why and where for an unclosed evenly spaced centreline ..... where is a list of point indices
    # eg False with corner radius 8.2 m below 10 m and the corners point
    if not LineString(np.vstack((points, points[:1]))).is_simple:
        return False, "crosses itself", [crossing(points)]

    kappa = np.abs(curvature(points))
    if kappa.max() > 1.0 / config.MIN_CORNER_RADIUS_M:
        return (False, f"corner radius {1.0 / kappa.max():.1f} m below {config.MIN_CORNER_RADIUS_M:.0f} m",
                [int(np.argmax(kappa))])

    n = len(points)
    clearance = config.TRACK_WIDTH_M + config.CLEARANCE_MARGIN_M
    pairs = cKDTree(points).query_pairs(r=clearance, output_type="ndarray")
    if len(pairs):
        gap = np.abs(pairs[:, 0] - pairs[:, 1])
        far_apart = np.minimum(gap, n - gap) * config.SAMPLE_STEP_M > NEIGHBOUR_ARC_M
        if far_apart.any():
            p = pairs[far_apart]
            dist = np.linalg.norm(points[p[:, 0]] - points[p[:, 1]], axis=1)
            i, j = p[int(np.argmin(dist))]
            return False, f"sections {dist.min():.1f} m apart (min {clearance:.0f} m)", [int(i), int(j)]

    return True, "", []


def check(points):
    # ok and why for an unclosed evenly spaced centreline .... eg False with crosses itself or True with nothing
    ok, why, _ = explain(points)
    return ok, why
