"""validity checks .. broken tracks are thrown out before they are driven

a track is rejected before simulation if any check fails
it crosses itself ... shapely LineString.is_simple
two non-neighbouring sections come closer than the track width + a 5 m margin = 17 m ...... non-neighbouring
  means more than NEIGHBOUR_ARC_M apart along the track
any corner is tighter than the minimum radius of 15 m ... from the centreline curvature
"""

import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import LineString
from coconut import config
from coconut.tracks import curvature

# points closer than this along the track count as the same section ...... must exceed the length of
# the tightest allowed hairpin ... pi * 15 m = 47 m ...... whose legs are legitimately close together
NEIGHBOUR_ARC_M = 100.0


def check(points):
    # ok and why for an unclosed evenly spaced centreline .... eg False with crosses itself or True with nothing
    if not LineString(np.vstack((points, points[:1]))).is_simple:
        return False, "crosses itself"

    max_kappa = float(np.max(np.abs(curvature(points))))
    if max_kappa > 1.0 / config.MIN_CORNER_RADIUS_M:
        return False, f"corner radius {1.0 / max_kappa:.1f} m below {config.MIN_CORNER_RADIUS_M:.0f} m"

    n = len(points)
    clearance = config.TRACK_WIDTH_M + config.CLEARANCE_MARGIN_M
    pairs = cKDTree(points).query_pairs(r=clearance, output_type="ndarray")
    if len(pairs):
        gap = np.abs(pairs[:, 0] - pairs[:, 1])
        far_apart = np.minimum(gap, n - gap) * config.SAMPLE_STEP_M > NEIGHBOUR_ARC_M
        if far_apart.any():
            p = pairs[far_apart]
            closest = float(np.min(np.linalg.norm(points[p[:, 0]] - points[p[:, 1]], axis=1)))
            return False, f"sections {closest:.1f} m apart (min {clearance:.0f} m)"

    return True, ""
