"""Acquire TSE's candidate campaign accounts, 2020 and 2024. Contract: pipeline/README.md."""

from terrain.acquire import run_script

if __name__ == "__main__":
    run_script("tse_campaign_finance")
