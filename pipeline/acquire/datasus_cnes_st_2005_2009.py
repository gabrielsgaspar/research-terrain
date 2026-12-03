"""Acquire CNES establishment files, December 2005-2009 (idea 0021).

Contract: data/contracts/datasus_cnes_st.md. Logic: terrain.cnes.
"""

from terrain.cnes import run

if __name__ == "__main__":
    run(2005)
