"""Tests for terrain.power, the shared MDE formulas of rule R-POWER."""

from __future__ import annotations

import math

import numpy as np
import pytest

from terrain import power

KERNELS = {
    "uniform": lambda u: np.ones_like(u),
    "triangular": lambda u: 1 - u,
    "epanechnikov": lambda u: 1 - u**2,
}


def test_multiplier_is_2_8_at_defaults() -> None:
    assert power.z_multiplier() == pytest.approx(2.8016, abs=1e-4)
    assert power.mde_from_se(1.0) == pytest.approx(2.8016, abs=1e-4)
    assert power.mde_from_se(0.123) == pytest.approx(2.8016 * 0.123, abs=1e-4)


def test_multiplier_moves_the_right_way() -> None:
    assert power.z_multiplier(alpha=0.10) < power.z_multiplier()
    assert power.z_multiplier(power=0.90) > power.z_multiplier()
    assert power.z_multiplier(alpha=0.05, power=0.5) == pytest.approx(1.95996, abs=1e-5)


def test_diff_means_symmetric_and_known() -> None:
    assert power.se_diff_means(2.0, 100, 100) == pytest.approx(2.0 * math.sqrt(0.02))
    assert power.se_diff_means(1.0, 30, 70) == power.se_diff_means(1.0, 70, 30)


def test_design_effect() -> None:
    assert power.design_effect(1, 0.3) == 1.0
    assert power.design_effect(11, 0.0) == 1.0
    assert power.design_effect(11, 0.1) == pytest.approx(2.0)
    assert power.design_effect(5, 1.0) == 5.0


def test_regression_slope() -> None:
    assert power.se_regression_slope(1.0, 1.0, 100) == pytest.approx(0.1)
    # half the treatment's variance explained by other regressors: variance doubles
    assert power.se_regression_slope(1.0, 1.0, 100, r2_other=0.5) == pytest.approx(
        0.1 * math.sqrt(2)
    )
    assert power.se_regression_slope(2.0, 0.5, 400) == pytest.approx(0.2)


def test_rd_symmetric_cases() -> None:
    se = power.se_rd_local_linear(1.0, 100, 100, kernel="uniform")
    assert se == pytest.approx(math.sqrt(4.0 * 0.02))
    assert power.se_rd_local_linear(1.0, 50, 200) == power.se_rd_local_linear(1.0, 200, 50)
    tri = power.se_rd_local_linear(1.0, 100, 100)
    epa = power.se_rd_local_linear(1.0, 100, 100, kernel="epanechnikov")
    assert se < epa < tri


@pytest.mark.parametrize("kernel", sorted(KERNELS))
def test_kernel_constants_by_quadrature(kernel: str) -> None:
    u = (np.arange(200_000) + 0.5) / 200_000  # midpoint rule on [0, 1]
    k = KERNELS[kernel](u)
    g = np.array([[np.mean(u ** (i + j) * k) for j in range(2)] for i in range(2)])
    lam = np.array([[np.mean(u ** (i + j) * k**2) for j in range(2)] for i in range(2)])
    e1 = np.linalg.solve(g, np.array([1.0, 0.0]))
    assert float(e1 @ lam @ e1) == pytest.approx(power.RD_KERNEL_CONSTANTS[kernel], rel=1e-6)


@pytest.mark.parametrize("kernel", sorted(KERNELS))
def test_kernel_constants_by_simulation(kernel: str) -> None:
    """Brute force: the spread of local linear jumps matches the formula."""
    rng = np.random.default_rng(20261205)
    reps, n_side, sd = 4000, 300, 1.5

    def intercepts() -> np.ndarray:
        x = rng.uniform(0.0, 1.0, size=(reps, n_side))  # distance to cutoff / bandwidth
        y = 0.4 + 0.7 * x + rng.normal(0.0, sd, size=(reps, n_side))
        w = KERNELS[kernel](x)
        s0, s1, s2 = w.sum(1), (w * x).sum(1), (w * x * x).sum(1)
        t0, t1 = (w * y).sum(1), (w * x * y).sum(1)
        return (s2 * t0 - s1 * t1) / (s0 * s2 - s1**2)

    jumps = intercepts() - intercepts()
    expected = power.se_rd_local_linear(sd, n_side, n_side, kernel=kernel)
    assert float(np.std(jumps)) == pytest.approx(expected, rel=0.05)


def test_mde_report() -> None:
    rep = power.mde_report("published_se", se=0.123)
    assert rep["formula"] == "published_se"
    assert rep["inputs"] == {"se": 0.123}
    assert rep["multiplier"] == pytest.approx(2.8016)
    assert rep["mde"] == pytest.approx(power.mde_from_se(0.123))

    rd = power.mde_report("rd_local_linear", sd_y=1.0, n_left=100, n_right=100, deff=2.0)
    base = power.se_rd_local_linear(1.0, 100, 100)
    assert rd["se"] == pytest.approx(base * math.sqrt(2.0))
    assert rd["mde"] == pytest.approx(power.mde_from_se(base * math.sqrt(2.0)))


@pytest.mark.parametrize(
    "call",
    [
        lambda: power.mde_from_se(0.0),
        lambda: power.mde_from_se(1.0, alpha=1.5),
        lambda: power.mde_from_se(1.0, power=1.0),
        lambda: power.se_diff_means(1.0, 0, 10),
        lambda: power.design_effect(0.5, 0.1),
        lambda: power.design_effect(10, 1.5),
        lambda: power.se_regression_slope(1.0, 1.0, 10, r2_other=1.0),
        lambda: power.se_rd_local_linear(1.0, 10, 10, kernel="gaussian"),
        lambda: power.mde_report("bootstrap", se=1.0),
        lambda: power.mde_report("published_se", se=float("nan")),
    ],
)
def test_bad_inputs_raise(call) -> None:
    with pytest.raises(ValueError):
        call()
