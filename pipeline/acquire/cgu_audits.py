"""Acquire CGU's open-data file of published audits, cut to nine columns.

Contract: data/contracts/cgu_audits.md. Logic: terrain.cgu_audits."""

from terrain.cgu_audits import run

if __name__ == "__main__":
    run()
