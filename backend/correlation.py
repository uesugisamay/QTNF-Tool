"""
QTNF Tool — Sections 04 & 05: Correlation Engine + Score.

Per-coin (independent for each of the 13 watchlist coins):
  ρ           = corr(r_BTC last 50, r_coin last 50)
  ρ_instant   = corr(r_BTC this candle, r_coin this candle)        # actually
                we use last-1 vs current as the "instant" element
  ρ_lag1      = corr(r_BTC previous candle, r_coin this candle)
  lag         = 0 if ρ_instant >= ρ_lag1 else 1   (lag=1 → 30% penalty)
  S           = 1 − std(ρ over last 10 windows)   (stability)
  z_score     = (ρ_current − ρ_mean) / ρ_std       (over last 20 windows)

Flags:
  ρ_current < 0.4   → LOW_CORRELATION
  z_score < −2.0    → CORRELATION_BREAKDOWN
  S < 0.6           → LOW_STABILITY  (skip coin)

Score:
  rho_points       = clamp(ρ × 40, 0, 40)
  lag_points       = (1 − lag × 0.30) × 30
  stability_points = S × 20
  raw              = rho_points + lag_points + stability_points  [max=90]
  Correlation Score = clamp(raw × (100/90), 0, 100)
"""

from collections import deque
from statistics import mean, pstdev

import numpy as np

from constants import (
    BREAKDOWN_Z_SCORE,
    CORRELATION_WINDOW,
    LOW_CORRELATION_THRESHOLD,
    LOW_STABILITY_THRESHOLD,
    RHO_HISTORY_FOR_BREAKDOWN,
    RHO_HISTORY_FOR_STABILITY,
)
from qtnf_types import Candle, CorrelationDetail


def _returns(candles: list[Candle]) -> np.ndarray:
    closes = np.array([c.close for c in candles], dtype=float)
    if len(closes) < 2:
        return np.array([])
    return np.diff(closes) / closes[:-1]


def _safe_corr(a: np.ndarray, b: np.ndarray) -> float:
    n = min(len(a), len(b))
    if n < 3:
        return 0.0
    a = a[-n:]
    b = b[-n:]
    if np.std(a) == 0 or np.std(b) == 0:
        return 0.0
    c = np.corrcoef(a, b)[0, 1]
    if np.isnan(c):
        return 0.0
    return float(c)


def compute_correlation(
    btc_candles: list[Candle],
    coin_candles: list[Candle],
    rho_history: deque,
) -> tuple[float, list[str], CorrelationDetail]:
    """
    Returns (correlation_score [0..100], flags, detail).
    Mutates rho_history (appends current ρ).
    """
    detail = CorrelationDetail()
    flags: list[str] = []

    btc_ret = _returns(btc_candles)
    coin_ret = _returns(coin_candles)

    if len(btc_ret) < CORRELATION_WINDOW or len(coin_ret) < CORRELATION_WINDOW:
        # Insufficient data — neutral score, no flags
        return (50.0, flags, detail)

    # Rolling Pearson (last 50 returns)
    a = btc_ret[-CORRELATION_WINDOW:]
    b = coin_ret[-CORRELATION_WINDOW:]
    rho = _safe_corr(a, b)

    # ρ_instant (uses last 50 returns, current alignment) and ρ_lag1
    # ρ_instant = corr aligned;  ρ_lag1 = btc shifted back by 1
    if len(btc_ret) >= CORRELATION_WINDOW + 1 and len(coin_ret) >= CORRELATION_WINDOW + 1:
        a_inst = btc_ret[-CORRELATION_WINDOW:]
        b_inst = coin_ret[-CORRELATION_WINDOW:]
        rho_instant = _safe_corr(a_inst, b_inst)

        a_lag = btc_ret[-(CORRELATION_WINDOW + 1):-1]   # btc shifted back 1
        b_lag = coin_ret[-CORRELATION_WINDOW:]
        rho_lag1 = _safe_corr(a_lag, b_lag)
    else:
        rho_instant = rho
        rho_lag1 = rho

    lag = 0 if rho_instant >= rho_lag1 else 1

    # Update rolling ρ history
    rho_history.append(rho)

    # Stability: 1 − std(ρ over last 10 windows)
    last10 = list(rho_history)[-RHO_HISTORY_FOR_STABILITY:]
    if len(last10) >= 2:
        std10 = pstdev(last10)
        stability = max(0.0, 1.0 - std10)
    else:
        stability = 1.0

    # Z-score over last 20 windows for breakdown detection
    last20 = list(rho_history)[-RHO_HISTORY_FOR_BREAKDOWN:]
    if len(last20) >= 5:
        rho_mean = mean(last20)
        rho_std = pstdev(last20)
        z_score = (rho - rho_mean) / rho_std if rho_std > 1e-9 else 0.0
    else:
        rho_mean = rho
        rho_std = 0.0
        z_score = 0.0

    # Flags
    if rho < LOW_CORRELATION_THRESHOLD:
        flags.append("LOW_CORRELATION")
    if z_score < BREAKDOWN_Z_SCORE:
        flags.append("CORRELATION_BREAKDOWN")
    if stability < LOW_STABILITY_THRESHOLD:
        flags.append("LOW_STABILITY")

    # Detail
    detail.rho = rho
    detail.rho_instant = rho_instant
    detail.rho_lag1 = rho_lag1
    detail.lag = lag
    detail.stability = stability
    detail.z_score = z_score
    detail.rho_mean = rho_mean
    detail.rho_std = rho_std

    # Section 05 — score formula
    rho_points = max(0.0, min(40.0, rho * 40.0))
    lag_points = (1.0 - lag * 0.30) * 30.0
    stability_points = stability * 20.0
    raw = rho_points + lag_points + stability_points    # max 90
    score = max(0.0, min(100.0, raw * (100.0 / 90.0)))

    return (score, flags, detail)
