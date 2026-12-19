"""Acquire MiDES commitments per town, month and procurement-mode label.

Contract: pipeline/README.md. Logic: terrain.mides_modes.
"""

from terrain.mides_modes import run

if __name__ == "__main__":
    run("mides_mode_monthly")
