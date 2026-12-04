"""Acquire MODIS smoke (aerosol optical depth) and burned area, 25 August to 5 October of
2016-2024 (idea 0023).

Contract: pipeline/README.md. Logic: terrain.earthengine_smoke.
"""

from terrain.earthengine_smoke import run_script

if __name__ == "__main__":
    run_script("modis_smoke")
