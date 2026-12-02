"""racetrack co-designer ..... steer a racetrack by how it feels to drive ... checked in a lap simulator"""
import os

# one maths thread per process ...... with 8 workers each grabbing every core laps ran at 0.88 s each
# one thread each gives 0.32 s measured 27 Nov .. set here before numpy starts and inherited by every worker
for name in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"]:
    os.environ.setdefault(name, "1")
