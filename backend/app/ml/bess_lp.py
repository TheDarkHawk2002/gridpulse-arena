"""Exact Linear Programming (HiGHS) Battery Energy Storage System (BESS) Optimizer.

Solves the daily EPEX Day-Ahead arbitrage dispatch problem under physical constraints:
- Power limits: 0 <= charge_t, discharge_t <= power_mw
- State-of-Charge bounds: min_soc <= SoC_t <= max_soc for every hour t
- Round-trip efficiency split symmetrically: eta = sqrt(efficiency)
- Max daily cycle throughput (LFP warranty): sum(discharge_t) <= max_daily_cycles * usable_capacity
- End-of-Day SoC neutrality: SoC_end >= SoC_start (prevents artificial profit from emptying battery)
"""

from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from scipy.optimize import linprog


@dataclass(frozen=True)
class BessParams:
    capacity_mwh: float = 20.0
    power_mw: float = 10.0
    efficiency: float = 0.88
    fee_eur_mwh: float = 2.0
    degradation_eur_mwh: float = 8.0
    min_soc_ratio: float = 0.10
    max_soc_ratio: float = 0.90
    max_daily_cycles: float = 1.5

    @property
    def eta(self) -> float:
        return math.sqrt(self.efficiency)

    @property
    def min_soc_mwh(self) -> float:
        return self.capacity_mwh * self.min_soc_ratio

    @property
    def max_soc_mwh(self) -> float:
        return self.capacity_mwh * self.max_soc_ratio

    @property
    def usable_mwh(self) -> float:
        return max(1.0, self.max_soc_mwh - self.min_soc_mwh)


@dataclass
class DayDispatchResult:
    pnl_eur: float
    soc_end_mwh: float
    cycles_used: float
    charge_mw: np.ndarray
    discharge_mw: np.ndarray
    soc_pct_trajectory: np.ndarray
    gross_arbitrage_eur: float = 0.0
    fee_cost_eur: float = 0.0
    degradation_cost_eur: float = 0.0


def solve_daily_bess_lp(
    signal_prices: np.ndarray,
    actual_prices: np.ndarray,
    params: BessParams,
    soc_start_mwh: float,
) -> DayDispatchResult:
    """Optimize hourly charge/discharge on signal_prices via HiGHS LP, then settle on actual_prices."""
    n = len(signal_prices)
    eta = params.eta
    soc0 = float(min(params.max_soc_mwh, max(params.min_soc_mwh, soc_start_mwh)))

    # Decision vector x = [c_0..c_{n-1}, d_0..d_{n-1}] where c_t = grid charge MWh, d_t = grid discharge MWh
    # linprog minimizes c^T x -> negate profit:
    # profit_t = d_t * (p_t - fee - degradation) - c_t * (p_t + fee)
    # min_obj_t = c_t * (p_t + fee) - d_t * (p_t - fee - degradation)
    obj_charge = signal_prices + params.fee_eur_mwh
    obj_discharge = -(signal_prices - params.fee_eur_mwh - params.degradation_eur_mwh)
    c_vec = np.concatenate([obj_charge, obj_discharge])

    # Inequality constraints A_ub @ x <= b_ub
    # For each hour t:
    # 1) SoC_t <= max_soc:  sum_{k<=t} (eta * c_k - (1/eta) * d_k) <= max_soc - soc0
    # 2) SoC_t >= min_soc:  sum_{k<=t} (-eta * c_k + (1/eta) * d_k) <= soc0 - min_soc
    # 3) Daily cycle cap:   sum_k d_k <= max_daily_cycles * usable_mwh
    # 4) Terminal neutrality (SoC_end >= soc0): sum_k (-eta * c_k + (1/eta) * d_k) <= 0
    a_rows = []
    b_vals = []
    inv_eta = 1.0 / eta

    for t in range(n):
        row_upper = np.zeros(2 * n, dtype=float)
        row_upper[: t + 1] = eta
        row_upper[n : n + t + 1] = -inv_eta
        a_rows.append(row_upper)
        b_vals.append(params.max_soc_mwh - soc0)

        row_lower = -row_upper
        a_rows.append(row_lower)
        b_vals.append(soc0 - params.min_soc_mwh)

    # Max daily cycle constraint
    row_cyc = np.zeros(2 * n, dtype=float)
    row_cyc[n:] = 1.0
    a_rows.append(row_cyc)
    b_vals.append(params.max_daily_cycles * params.usable_mwh)

    # Terminal SoC neutrality constraint: end SoC >= start SoC (cannot liquidate initial stored energy)
    row_term = np.zeros(2 * n, dtype=float)
    row_term[:n] = -eta
    row_term[n:] = inv_eta
    a_rows.append(row_term)
    b_vals.append(0.0)

    bounds = [(0.0, params.power_mw)] * (2 * n)
    res = linprog(
        c=c_vec,
        A_ub=np.vstack(a_rows),
        b_ub=np.array(b_vals, dtype=float),
        bounds=bounds,
        method="highs",
    )

    if not res.success or res.x is None:
        zeros = np.zeros(n, dtype=float)
        soc_pct = np.full(n, round(soc0 / params.capacity_mwh * 100.0, 1))
        return DayDispatchResult(0.0, soc0, 0.0, zeros, zeros, soc_pct)

    charge = np.clip(res.x[:n], 0.0, params.power_mw)
    discharge = np.clip(res.x[n:], 0.0, params.power_mw)
    charge[charge < 1e-4] = 0.0
    discharge[discharge < 1e-4] = 0.0

    # Settle exact physical trajectory and P&L against real EPEX actual_prices
    soc = soc0
    soc_pcts = np.zeros(n, dtype=float)
    gross_arb = 0.0
    fee_cost = 0.0
    deg_cost = 0.0
    for t in range(n):
        c_t = float(charge[t])
        d_t = float(discharge[t])
        # Prevent simultaneous charge/discharge noise
        if c_t > 1e-4 and d_t > 1e-4:
            net = c_t - d_t
            c_t, d_t = (net, 0.0) if net > 0 else (0.0, -net)
            charge[t], discharge[t] = c_t, d_t

        soc = min(params.max_soc_mwh, max(params.min_soc_mwh, soc + eta * c_t - inv_eta * d_t))
        soc_pcts[t] = round(soc / params.capacity_mwh * 100.0, 1)
        p_t = float(actual_prices[t])
        gross_arb += d_t * p_t - c_t * p_t
        fee_cost += (c_t + d_t) * params.fee_eur_mwh
        deg_cost += d_t * params.degradation_eur_mwh

    pnl = gross_arb - fee_cost - deg_cost
    cycles = float(np.sum(discharge)) / params.usable_mwh
    return DayDispatchResult(
        pnl_eur=round(pnl, 2),
        soc_end_mwh=soc,
        cycles_used=cycles,
        charge_mw=np.round(charge, 2),
        discharge_mw=np.round(discharge, 2),
        soc_pct_trajectory=soc_pcts,
        gross_arbitrage_eur=round(gross_arb, 2),
        fee_cost_eur=round(fee_cost, 2),
        degradation_cost_eur=round(deg_cost, 2),
    )
