"""Shared formulas for power pre-checks (rule R-POWER in AGENTS.md).

Every power pre-check in an idea file uses these functions, so two ideas
never compute a minimum detectable effect (MDE) two different ways. They
are pure functions of design numbers: unit counts, standard deviations from
a pre-period or placebo, or a published standard error. None of them reads
data, and none should be fed an outcome estimate from the run being planned.

The MDE at significance level alpha (two-sided) and power 1 - beta is

    MDE = (z_{1 - alpha/2} + z_{1 - beta}) * SE,

which is about 2.80 * SE at alpha = 0.05 and power = 0.80 (Bloom 1995,
"Minimal detectable effects", Evaluation Review 19(5); decision 0007).

All standard errors here are large-sample approximations. They ignore
small-sample corrections; clustering enters only through `design_effect`.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from statistics import NormalDist

_NORMAL = NormalDist()

# Variance constants of a local linear estimate at a boundary point, for a
# kernel K on [0, 1]: C_K = e1' G^-1 L G^-1 e1, where G_jk = int u^(j+k) K(u) du
# and L_jk = int u^(j+k) K(u)^2 du, j, k in {0, 1}. Exact values:
# uniform 4, triangular 24/5, Epanechnikov 56832/12635 (Fan and Gijbels 1996,
# ch. 3, equivalent kernels at a boundary; Cattaneo, Idrobo and Titiunik 2020).
# tests/test_power.py checks them by quadrature and by simulation.
RD_KERNEL_CONSTANTS: dict[str, float] = {
    "uniform": 4.0,
    "triangular": 24.0 / 5.0,
    "epanechnikov": 56832.0 / 12635.0,
}


def _positive(name: str, value: float) -> None:
    if not (value > 0 and math.isfinite(value)):
        raise ValueError(f"{name} must be a positive finite number, got {value!r}")


def z_multiplier(alpha: float = 0.05, power: float = 0.80) -> float:
    """Return z_{1 - alpha/2} + z_{power}: about 2.80 at the defaults."""
    if not 0 < alpha < 1:
        raise ValueError(f"alpha must be in (0, 1), got {alpha!r}")
    if not 0 < power < 1:
        raise ValueError(f"power must be in (0, 1), got {power!r}")
    return _NORMAL.inv_cdf(1 - alpha / 2) + _NORMAL.inv_cdf(power)


def mde_from_se(se: float, alpha: float = 0.05, power: float = 0.80) -> float:
    """Minimum detectable effect for an estimate with standard error `se`.

    Two-sided test at level `alpha`, power `power` (Bloom 1995). At the
    defaults this is 2.8016 * se, the 2.8 of decision 0007.
    """
    _positive("se", se)
    return z_multiplier(alpha, power) * se


def se_diff_means(sd: float, n1: int, n0: int) -> float:
    """Standard error of a difference in means between two independent groups.

    `sd` is the outcome's standard deviation, assumed equal in both groups
    (take it from a pre-period or placebo, never from the outcome being
    tested); `n1` and `n0` are the group sizes: sd * sqrt(1/n1 + 1/n0).
    """
    _positive("sd", sd)
    _positive("n1", n1)
    _positive("n0", n0)
    return sd * math.sqrt(1 / n1 + 1 / n0)


def design_effect(cluster_size: float, icc: float) -> float:
    """Kish's design effect for equal clusters: 1 + (m - 1) * icc.

    Multiply a variance by it (a standard error by its square root) when
    units come in clusters of `cluster_size` with intra-cluster correlation
    `icc` (Kish 1965, Survey Sampling, section 5.4).
    """
    if not (cluster_size >= 1 and math.isfinite(cluster_size)):
        raise ValueError(f"cluster_size must be at least 1, got {cluster_size!r}")
    if not 0 <= icc <= 1:
        raise ValueError(f"icc must be in [0, 1], got {icc!r}")
    return 1 + (cluster_size - 1) * icc


def se_regression_slope(sd_resid: float, sd_x: float, n: int, r2_other: float = 0.0) -> float:
    """Standard error of an OLS slope on a continuous treatment.

    sd_resid / (sd_x * sqrt(n * (1 - r2_other))), where `sd_resid` is the
    residual standard deviation of the outcome, `sd_x` the treatment's
    standard deviation, `n` the number of units and `r2_other` the R-squared
    of the treatment on the other regressors (fixed effects, controls): the
    variance inflation factor is 1 / (1 - r2_other) (Wooldridge 2010,
    Econometric Analysis of Cross Section and Panel Data, section 4.2).
    """
    _positive("sd_resid", sd_resid)
    _positive("sd_x", sd_x)
    _positive("n", n)
    if not 0 <= r2_other < 1:
        raise ValueError(f"r2_other must be in [0, 1), got {r2_other!r}")
    return sd_resid / (sd_x * math.sqrt(n * (1 - r2_other)))


def se_rd_local_linear(sd_y: float, n_left: int, n_right: int, kernel: str = "triangular") -> float:
    """Standard error of a sharp RD jump from local linear fits on each side.

    sqrt(C_K * sd_y**2 * (1/n_left + 1/n_right)), where `n_left` and
    `n_right` are the units inside the bandwidth on each side of the cutoff
    and C_K is the kernel's boundary variance constant (`RD_KERNEL_CONSTANTS`:
    uniform 4, triangular 4.8, Epanechnikov 4.50). This is the asymptotic
    variance of the local linear intercept, sigma^2 * C_K / (n h f(c)),
    with n h f(c) the expected count inside the bandwidth (Imbens and
    Kalyanaraman 2012, Review of Economic Studies 79(3); Cattaneo, Idrobo
    and Titiunik 2020, A Practical Introduction to Regression Discontinuity
    Designs: Foundations, section 4).

    Assumptions: the running variable's density is flat inside the
    bandwidth and the outcome's variance is `sd_y**2` on both sides (a
    placebo-year or pre-period SD, not the outcome being tested). It
    ignores the smoothing bias (so it suits a conventional, not a
    bias-corrected robust, interval; robust intervals are wider) and
    clustering (use `design_effect` for that).
    """
    _positive("sd_y", sd_y)
    _positive("n_left", n_left)
    _positive("n_right", n_right)
    if kernel not in RD_KERNEL_CONSTANTS:
        raise ValueError(f"kernel must be one of {sorted(RD_KERNEL_CONSTANTS)}, got {kernel!r}")
    c_k = RD_KERNEL_CONSTANTS[kernel]
    return math.sqrt(c_k * sd_y**2 * (1 / n_left + 1 / n_right))


def _published_se(se: float) -> float:
    _positive("se", se)
    return se


SE_FORMULAS: dict[str, Callable[..., float]] = {
    "published_se": _published_se,
    "diff_means": se_diff_means,
    "regression_slope": se_regression_slope,
    "rd_local_linear": se_rd_local_linear,
}


def mde_report(
    formula: str,
    *,
    alpha: float = 0.05,
    power: float = 0.80,
    deff: float = 1.0,
    **inputs: float | int | str,
) -> dict[str, object]:
    """Compute an MDE and return what an idea file needs to show it.

    `formula` names one of `SE_FORMULAS` ("published_se", "diff_means",
    "regression_slope", "rd_local_linear"); `inputs` are that function's
    arguments. `deff` (from `design_effect`) multiplies the variance. The
    result holds the formula name, the inputs, alpha, power, deff, the
    multiplier, the SE and the MDE, so the pre-check can be pasted as is.
    """
    if formula not in SE_FORMULAS:
        raise ValueError(f"formula must be one of {sorted(SE_FORMULAS)}, got {formula!r}")
    _positive("deff", deff)
    se = SE_FORMULAS[formula](**inputs) * math.sqrt(deff)
    multiplier = z_multiplier(alpha, power)
    return {
        "formula": formula,
        "inputs": dict(inputs),
        "alpha": alpha,
        "power": power,
        "deff": deff,
        "multiplier": round(multiplier, 4),
        "se": se,
        "mde": multiplier * se,
    }
