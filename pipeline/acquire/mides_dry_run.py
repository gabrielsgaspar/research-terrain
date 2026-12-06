"""Dry-run the MiDES queries: bytes only, no rows. Contract: pipeline/README.md.

Logic: terrain.basedosdados.run_dry_run.
"""

from terrain.basedosdados import run_dry_run

if __name__ == "__main__":
    run_dry_run("mides_dry_run")
