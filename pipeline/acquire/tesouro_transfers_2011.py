"""Acquire one batch of Tesouro transfer files (2011). Contract: pipeline/README.md.
Logic: terrain.acquire."""

from terrain.acquire import run_script

if __name__ == "__main__":
    run_script("tesouro_transfers_2011")
