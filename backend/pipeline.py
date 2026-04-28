"""
QTNF Tool — Full scoring pipeline orchestrator.

Triggered on every BTC 5m candle close. Runs:
  BTC event → Session → Correlation → Regime → Derivatives → Momentum → MTF → Score → Risk

Returns ScanResult to be broadcast to all WebSocket clients.

NOTE: Glue is in place. Module internals (btc_engine, correlation, regime, etc.)
are placeholders to be filled from the next message.
"""

from collections import deque
from datetime import datetime, timezone

from constants import (
    BTC_EVENT_EXPIRY_CANDLES,
    NO_FUTURES_DATA,
    ROLLING_CORRELATION_HISTORY,
    SYMBOLS,
    WATCHLIST,
)
from qtnf_types import (
    CoinSignal,
    Direction,
    Regime,
    ScanResult,
)
from btc_engine import detect_btc_event
from correlation import compute_correlation_score
from regime import classify_regime
from derivatives import compute_derivatives_score
from momentum import compute_momentum_score
from mtf import compute_mtf
from score import compose_score
from risk import compute_trade_levels
from session import get_current_session


# Per-coin rolling ρ history (last N correlation values)
_rho_history: dict[str, deque] = {
    s: deque(maxlen=ROLLING_CORRELATION_HISTORY) for s in SYMBOLS
}


def run_full_pipeline(state, trigger_symbol: str) -> ScanResult | None:
    """
    Runs the full pipeline for ALL coins on every candle close.
    Returns ScanResult with per-coin signals + top pick.
    """
    btc_state = state.coins.get("BTCUSDT")
    if not btc_state:
        return None

    btc_5m = list(btc_state.candles["5m"])
    if len(btc_5m) < 2:
        return None

    # 1. BTC event detection (only meaningful when BTC just closed)
    if trigger_symbol == "BTCUSDT":
        triggered, direction, magnitude = detect_btc_event(btc_5m)
        if triggered:
            state.btc_event_candles_remaining = BTC_EVENT_EXPIRY_CANDLES
            state.btc_last_direction = direction
            state.btc_last_magnitude = magnitude
        elif state.btc_event_candles_remaining > 0:
            state.btc_event_candles_remaining -= 1

    btc_event_active = state.btc_event_candles_remaining > 0

    # 2. Session
    session = get_current_session()

    # 3. Per-coin scoring
    signals: list[CoinSignal] = []

    for coin_name in WATCHLIST:
        symbol = f"{coin_name}USDT"
        coin = state.coins.get(symbol)
        if not coin:
            continue

        c5 = list(coin.candles["5m"])
        c15 = list(coin.candles["15m"])
        c1h = list(coin.candles["1h"])

        if len(c5) < 50:
            continue

        # Correlation vs BTC
        corr_score = compute_correlation_score(btc_5m, c5, _rho_history[symbol])

        # Regime
        regime, regime_candles, regime_score = classify_regime(c5)

        # Derivatives
        has_futures = coin_name not in NO_FUTURES_DATA
        derivs_score, derivs_flags = compute_derivatives_score(
            coin.derivatives, coin.liq_buffer, has_futures
        )

        # Momentum
        mom_score, direction, _mom_breakdown = compute_momentum_score(c5)

        # MTF confluence
        mtf_result, mtf_adj = compute_mtf(c5, c15, c1h, direction)

        # Composite score
        breakdown = compose_score(
            correlation=corr_score,
            regime=regime_score,
            derivatives=derivs_score,
            momentum=mom_score,
            mtf_adjustment=mtf_adj,
        )

        # Risk levels
        levels = compute_trade_levels(c5, direction)

        signals.append(
            CoinSignal(
                coin=coin_name,
                score=breakdown,
                direction=direction,
                mtf=mtf_result,
                flags=derivs_flags,
                trade_levels=levels,
            )
        )

    # 4. Rank by composite score
    signals.sort(key=lambda s: s.score.composite, reverse=True)
    for i, sig in enumerate(signals):
        sig.rank = i + 1

    top_pick = signals[0] if signals else None

    # 5. Build scan result
    btc_regime, btc_regime_candles, _ = classify_regime(btc_5m)

    return ScanResult(
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        timeframe="5m",
        btc_event=btc_event_active,
        btc_direction=state.btc_last_direction if btc_event_active else None,
        btc_magnitude=state.btc_last_magnitude if btc_event_active else None,
        regime=btc_regime,
        regime_candles=btc_regime_candles,
        session=session,
        coins=signals,
        top_pick=top_pick,
        daily_loss_pct=state.daily_loss_pct,
        open_positions=state.open_positions,
        ror_pct=0.0,  # TODO: from spec
        circuit_breaker=False,  # TODO: from spec
    )
