"""Acquire the Censo 2022 religion counts per municipality (SIDRA table 9537, idea 0022).

Contract: pipeline/README.md. Logic: terrain.acquire.
"""

from terrain.acquire import run_script

if __name__ == "__main__":
    run_script("ibge_census_religion_2022")
