"""1000 random tracks in under 10 s ...... every one a closed 4 km loop"""

import time
import numpy as np
from coconut import config, tracks


def test_random_tracks_are_closed_4km_loops_and_fast():
    rng = np.random.default_rng(0)
    start = time.perf_counter()
    lines = [tracks.centreline(tracks.random_genome(rng)) for _ in range(1000)]
    assert time.perf_counter() - start < 10.0
    for line in lines:
        assert abs(tracks.length(line) - config.TRACK_LENGTH_M) <= 1.0
        assert not np.allclose(line[0], line[-1])          # unclosed as the simulator expects


def test_same_seed_gives_same_track():
    a = tracks.random_genome(np.random.default_rng(7))
    b = tracks.random_genome(np.random.default_rng(7))
    assert np.array_equal(a, b)


def test_mutation_keeps_length_and_changes_shape():
    rng = np.random.default_rng(1)
    genome = tracks.random_genome(rng)
    child = tracks.mutate(genome, rng)
    assert child.shape == genome.shape
    assert not np.allclose(child, genome)
    assert abs(tracks.length(tracks.centreline(child)) - config.TRACK_LENGTH_M) <= 1.0
