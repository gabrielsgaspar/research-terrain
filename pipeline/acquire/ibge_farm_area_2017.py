"""Acquire the Censo Agropecuário 2017 farm area per municipality (SIDRA).

Contract: pipeline/README.md. Logic: terrain.acquire.
"""

from terrain.acquire import run_script

if __name__ == "__main__":
    run_script("ibge_farm_area_2017")
