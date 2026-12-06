"""Acquire MiDES commitment counts per town and month. Contract: pipeline/README.md.

Logic: terrain.basedosdados.
"""

from terrain.basedosdados import run

if __name__ == "__main__":
    run("mides_commitment_counts")
