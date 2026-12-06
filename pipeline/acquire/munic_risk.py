"""Acquire the MUNIC base files with a disaster-risk module (idea 0036).

Contract: pipeline/README.md. Logic: terrain.acquire.
"""

from terrain.acquire import run_script

if __name__ == "__main__":
    run_script("munic_risk")
