"""Acquire the TSE votes by section of Rio Grande do Sul, general elections 2022 and 2026.

Contract: pipeline/README.md. Logic: terrain.acquire.
"""

from terrain.acquire import run_script

if __name__ == "__main__":
    run_script("tse_general_sections_rs")
