"""Acquire the UFRGS flood database of the Guaíba basin, May 2024 (idea 0018).

Contract: pipeline/README.md. Logic: terrain.acquire.
"""

from terrain.acquire import run_script

if __name__ == "__main__":
    run_script("ufrgs_flood_rhguaiba")
