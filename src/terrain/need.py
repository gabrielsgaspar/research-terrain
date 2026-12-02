"""`need`: a value the caller's state says is set, for code a type checker reads.

Much of the harness keeps optional fields whose presence follows from a status
(a step that is `done` has its pull request). A type checker cannot see that
rule, so code states it with `need(st.pr, "PR")`: the value itself, or a clear
error naming what was missing if the rule was broken.
"""

from __future__ import annotations


def need[T](value: T | None, what: str) -> T:
    """`value`, which must not be None here; RuntimeError naming `what` if it is."""
    if value is None:
        raise RuntimeError(f"{what} is missing, though the state says it is set")
    return value
