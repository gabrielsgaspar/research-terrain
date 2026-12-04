"""Acquire the Tesouro's FINBRA yearly files, 2005-2012. Contract: pipeline/README.md.
Logic: terrain.acquire."""

from terrain.acquire import run_script

if __name__ == "__main__":
    run_script("tesouro_finbra")
