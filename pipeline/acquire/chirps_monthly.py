"""Acquire CHIRPS monthly precipitation totals (idea 0020).

Contract: pipeline/README.md. Logic: terrain.earthengine.
"""

from terrain.earthengine import run_script

if __name__ == "__main__":
    run_script("chirps_monthly")
