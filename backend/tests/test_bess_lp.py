"""Unit tests for the exact HiGHS LP BESS optimizer and German nationwide public holiday calendar."""

from datetime import date

import numpy as np

from app.ml.bess_lp import BessParams, solve_daily_bess_lp
from app.ml.holidays import is_german_bridge_day, is_german_holiday


def test_bess_lp_respects_all_physical_constraints():
    params = BessParams(
        capacity_mwh=20.0,
        power_mw=10.0,
        efficiency=0.88,
        fee_eur_mwh=2.0,
        degradation_eur_mwh=8.0,
        max_daily_cycles=1.5,
    )
    # Realistic volatile EPEX day: low night/midday prices, high morning/evening peaks
    prices = np.array(
        [
            45, 38, 32, 28, 35, 55, 85, 130, 145, 120, 95, 70,
            40, 25, 30, 65, 105, 155, 180, 160, 125, 95, 75, 55,
        ],
        dtype=float,
    )
    soc_start = 10.0  # 50%
    res = solve_daily_bess_lp(prices, prices, params, soc_start)

    assert res.pnl_eur > 0.0
    assert np.all(res.charge_mw >= -1e-6)
    assert np.all(res.charge_mw <= params.power_mw + 1e-6)
    assert np.all(res.discharge_mw >= -1e-6)
    assert np.all(res.discharge_mw <= params.power_mw + 1e-6)
    assert np.all(res.soc_pct_trajectory >= params.min_soc_ratio * 100.0 - 0.15)
    assert np.all(res.soc_pct_trajectory <= params.max_soc_ratio * 100.0 + 0.15)
    assert res.cycles_used <= params.max_daily_cycles + 1e-4
    assert res.soc_end_mwh >= soc_start - 1e-3
    # Exact P&L bridge accounting identity: Gross - Fee - Degradation == Net P&L
    assert abs((res.gross_arbitrage_eur - res.fee_cost_eur - res.degradation_cost_eur) - res.pnl_eur) < 0.05
    assert res.fee_cost_eur > 0.0
    assert res.degradation_cost_eur > 0.0


def test_bess_lp_skips_unprofitable_flat_day():
    params = BessParams(capacity_mwh=20.0, power_mw=10.0, fee_eur_mwh=2.0, degradation_eur_mwh=8.0)
    # Spread is only 4 EUR/MWh -> well below efficiency loss + fees + 8 EUR degradation
    flat_prices = np.array([80.0 + (h % 4) for h in range(24)], dtype=float)
    res = solve_daily_bess_lp(flat_prices, flat_prices, params, soc_start_mwh=10.0)

    assert res.pnl_eur == 0.0
    assert res.cycles_used == 0.0
    assert np.all(res.charge_mw == 0.0)
    assert np.all(res.discharge_mw == 0.0)


def test_bess_lp_cannot_dump_initial_charge_for_fake_profit():
    params = BessParams(capacity_mwh=20.0, power_mw=10.0, fee_eur_mwh=2.0, degradation_eur_mwh=8.0)
    # Constant high price: without terminal SoC neutrality, a naive solver would empty the battery
    const_high = np.full(24, 150.0, dtype=float)
    res = solve_daily_bess_lp(const_high, const_high, params, soc_start_mwh=14.0)

    assert res.pnl_eur == 0.0
    assert res.soc_end_mwh >= 14.0 - 1e-3


def test_german_holidays_calendar():
    # Fixed nationwide holidays + Christmas Eve / New Year's Eve
    assert is_german_holiday(date(2026, 1, 1))
    assert is_german_holiday(date(2026, 5, 1))
    assert is_german_holiday(date(2026, 10, 3))
    assert is_german_holiday(date(2026, 12, 24))
    assert is_german_holiday(date(2026, 12, 25))
    assert is_german_holiday(date(2026, 12, 26))
    assert is_german_holiday(date(2026, 12, 31))
    # Movable Easter holidays in 2026 (Easter Sunday = 2026-04-05)
    assert is_german_holiday(date(2026, 4, 3))   # Karfreitag
    assert is_german_holiday(date(2026, 4, 6))   # Ostermontag
    assert is_german_holiday(date(2026, 5, 14))  # Christi Himmelfahrt
    assert is_german_holiday(date(2026, 5, 25))  # Pfingstmontag
    # Regular workdays
    assert not is_german_holiday(date(2026, 3, 18))
    assert not is_german_holiday(date(2026, 12, 16))
    # Bridge days (Brückentage): Fri after Christi Himmelfahrt (2026-05-15) & Dec 28
    assert is_german_bridge_day(date(2026, 5, 15))
    assert is_german_bridge_day(date(2026, 12, 28))
    assert not is_german_bridge_day(date(2026, 3, 18))
