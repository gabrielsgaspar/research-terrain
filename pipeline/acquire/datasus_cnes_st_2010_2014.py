"""Acquire CNES establishment files, December 2010-2014 (idea 0021).

Contract: data/contracts/datasus_cnes_st.md. Logic: terrain.cnes.
"""

from terrain.cnes import run

if __name__ == "__main__":
    run(2010)
