"""tracks ... 10 control points and the 4 km spline through them and mutation

genome ..... 10 control points x y kept scaled so their spline is 4000 m long
new random track ...... points at evenly spaced angles around a circle .... each angle jittered by up to
  +/-25% of the spacing ... each radius multiplied by 1 + 0.22 * a standard normal draw
spline ..... periodic cubic spline through the points with scipy.interpolate.splprep and per=True
  ...... sampled every 5 m
rescale so the centreline is exactly 4000 m
mutation .... Gaussian noise on every control point as a share of the bounding box ..... 5% by default
  and a steer step makes it bigger when nothing new turns up .. then rescale
lap start .... rotate the sampled centreline not the control points so it begins at the start
  of the straightest 200 m stretch
"""

import numpy as np
from scipy.interpolate import splev, splprep
from coconut import config

DENSE_SAMPLES = 4000   # spline evaluations used to measure length and resample by arc length


def dense_spline(genome):
    # the closed spline through the points densely -> points and distance along it
    closed = np.vstack((genome, genome[:1]))
    tck, _ = splprep([closed[:, 0], closed[:, 1]], s=0, per=True)
    u = np.linspace(0.0, 1.0, DENSE_SAMPLES + 1)
    pts = np.column_stack(splev(u, tck))
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    return pts, np.concatenate(([0.0], np.cumsum(seg)))


def normalise(genome):
    # centred and scaled so its spline is exactly 4 km
    genome = genome - genome.mean(axis=0)
    _, s = dense_spline(genome)
    return genome * (config.TRACK_LENGTH_M / s[-1])


def random_genome(rng):
    # 10 control points around a circle .. each angle and radius jittered
    n = config.N_CONTROL_POINTS
    spacing = 2 * np.pi / n
    angles = np.arange(n) * spacing + rng.uniform(-config.ANGLE_JITTER, config.ANGLE_JITTER, n) * spacing
    radii = np.clip(1.0 + config.RADIUS_SIGMA * rng.standard_normal(n), 0.2, None)
    return normalise(np.column_stack((radii * np.cos(angles), radii * np.sin(angles))))


def mutate(genome, rng, step=None):
    # a copy with Gaussian noise on every point then back to 4 km .... step is the noise as a share of the
    # tracks size ...... default 5%
    bbox = float(np.max(genome.max(axis=0) - genome.min(axis=0)))
    noise = rng.normal(0.0, (step or config.MUTATION_STEP) * bbox, genome.shape)
    return normalise(genome + noise)


def curvature(points):
    # signed curvature in 1/m at each point of a closed evenly spaced line ... eg 1/250 on a 250 m bend
    wrapped = np.vstack((points[-2:], points, points[:2]))
    dx, dy = np.gradient(wrapped[:, 0]), np.gradient(wrapped[:, 1])
    ddx, ddy = np.gradient(dx), np.gradient(dy)
    kappa = (dx * ddy - dy * ddx) / np.power(dx * dx + dy * dy, 1.5)
    return kappa[2:-2]


def centreline(genome):
    # the track the car drives ..... spline through the genome at 4 km with a point every 5 m ... starting at the
    # beginning of the straightest 200 m ...... unclosed so the last point isnt the first again
    pts, s = dense_spline(genome)
    scale = config.TRACK_LENGTH_M / s[-1]
    pts, s = pts * scale, s * scale

    n = int(round(config.TRACK_LENGTH_M / config.SAMPLE_STEP_M))
    targets = np.arange(n) * (s[-1] / n)
    line = np.column_stack((np.interp(targets, s, pts[:, 0]), np.interp(targets, s, pts[:, 1])))
    # chords cut corners slightly short of the spline .. rescale so the sampled loop is exactly 4 km
    line *= config.TRACK_LENGTH_M / length(line)

    # straightest stretch ...... the window with the least total |curvature|
    window = int(round(config.LAP_START_STRAIGHT_M / config.SAMPLE_STEP_M))
    k = np.abs(curvature(line))
    sums = np.convolve(np.concatenate((k, k[:window - 1])), np.ones(window), mode="valid")
    return np.roll(line, -int(np.argmin(sums)), axis=0)


def length(points):
    # length of the closed loop through the points .... eg 4000.0
    return float(np.sum(np.linalg.norm(np.diff(np.vstack((points, points[:1])), axis=0), axis=1)))
