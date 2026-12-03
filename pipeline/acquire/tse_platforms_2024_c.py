"""Acquire the TSE mayoral platforms of 2024, block c, as text.

Contract: data/contracts/tse_platforms.md. The block's states: data/catalog.yaml (tse_platforms).
"""

from terrain.platforms import run

if __name__ == "__main__":
    run(2024, "c")
