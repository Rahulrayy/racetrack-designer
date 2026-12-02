"""every saved start is a valid 4 km track that completes a lap"""

import pytest
from coconut import config, real_tracks, simulate, tracks, validity


@pytest.mark.parametrize("name", real_tracks.saved_circuits())
def test_seed_is_valid_and_drives(name):
    genome = real_tracks.load_seed(name)
    assert genome.shape == (config.N_CONTROL_POINTS, 2)
    line = tracks.centreline(genome)
    assert abs(tracks.length(line) - config.TRACK_LENGTH_M) <= 1.0
    ok, why = validity.check(line)
    assert ok, why
    if (config.SIM_DIR / "laptimesim").exists():
        lap = simulate.drive(line, worker_id=0)
        assert lap["success"], lap["error"]
