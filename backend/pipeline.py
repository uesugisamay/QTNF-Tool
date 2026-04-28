"""
QTNF Tool — Pipeline orchestrator (Section 01 — 8 sequential gates).

  GATE 1: BTC Event Engine     — no event = STOP all coins
  GATE 2: Session Filter       — off-hours = STOP entire pipeline
  GATE 3: Watchlist Scanner    — score all 13 coins
  GATE 4: Correlation Engine   — breakdown per coin = SKIP
  GATE 5: Regime Engine        — SIDEWAYS = STOP
  GATE 6: MTF Confluence       — FAILED per coin = SKIP
  GATE 7: Score Engine + Gate  — score < 70 = no entry
  GATE 8: Risk of Ruin Gate    — RoR > 5% = STOP all new
  → Risk Engine (sizing, ATR stops) for top picks
"""

from datetime import datetime, timezone
from time import time as _now_ms

from btc_engine import detect_btc_event
from constants import (
    ASIAN_MIN_CORR_SCORE,
    DAILY_LOSS_LIMIT_PCT,
    DEFAULT_TF,
    ROR_WARNING_LIMIT,
    SCORE_VALID,
    SYMBOLS,
    WATCHLIST,
)
from correlation import compute_correlation
from derivatives import compute_derivatives_score
from false_signal_filter import collect_false_signal_flags, is_blocking
from momentum import compute_momentum_score
from mtf import evaluate_mtf
from qtnf_types import (
    CoinSignal,
    Decision,
    Direction,
    MtfResult,
    Regime,
    RoRStatus,
    ScanResult,
    Session,
    SignalType,
)
from regime import classify_regime
from risk import build_trade_levels, compute_atr, compute_risk_of_ruin
from score import (
    classify_signal_type,
    composite_score,
    decide,
    update_signal_confirmation,
)
from session import get_current_session, is_session_blocked


TF_SECONDS = {"5m": 300, "15m": 900, "1h": 3600}


def _build_observation_signal(
    coin: str,
    state,
    btc_candles,
    primary_dir_hint: Direction,
    session: Session,
    btc_regime: Regime,
) -> CoinSignal:
    """Compute per-coin live metrics with no trade decision (observation mode).
    Always returns a CoinSignal so the UI can show live prices/scores.
    """
    symbol = f"{coin}USDT"
    cs = state.coins[symbol]
    candles_5m = state.get_candles(symbol, "5m")
    candles_15m = state.get_candles(symbol, "15m")
    candles_1h = state.get_candles(symbol, "1h")

    live_price, change_24h, price_src = state.get_live_price(coin)

    if len(candles_5m) < 60:
        sig = CoinSignal(
            coin=coin,
            score=composite_score(0, 0, 0, 0, 0),
            direction=Direction.NoTrade,
            decision=Decision.NoTrade,
            mtf=MtfResult.Weak,
            flags=["INSUFFICIENT_DATA"],
            reason="Building history… need 60+ 5m candles.",
        )
        sig.last_price = live_price or (
            candles_5m[-1].close if candles_5m else 0.0
        )
        sig.price_change_24h_pct = change_24h
        sig.price_source = price_src
        return sig

    corr_score, corr_flags, corr_detail = compute_correlation(
        btc_candles, candles_5m, cs.rho_history
    )
    regime_coin, _, regime_coin_score, regime_coin_detail = classify_regime(
        candles_5m, regime_history=cs.regime_history
    )
    deriv_score, deriv_flags, deriv_detail = compute_derivatives_score(
        coin, primary_dir_hint, cs.derivatives
    )
    mom_score, mom_detail = compute_momentum_score(candles_5m, primary_dir_hint)
    mtf_result, mtf_adj, mtf_flags, mtf_detail = evaluate_mtf(
        primary_dir_hint,
        primary_score=0.0,
        candles_15m=candles_15m,
        candles_1h=candles_1h,
    )
    regime_score_final = max(regime_coin_score, 0.0)
    score = composite_score(
        corr_score, regime_score_final, deriv_score, mom_score, mtf_adj
    )
    mtf_detail.primary_score = score.composite

    all_flags = list(
        dict.fromkeys(corr_flags + deriv_flags + mtf_flags + ["OBSERVATION"])
    )

    sig = CoinSignal(
        coin=coin,
        score=score,
        direction=Direction.NoTrade,
        decision=Decision.NoTrade,
        mtf=mtf_result,
        flags=all_flags,
        signal_type=SignalType.Nothing,
        trade_levels=None,
        confirmed_candles=cs.signal_confirmed_for,
        entry_allowed=False,
        correlation_detail=corr_detail,
        regime_detail=regime_coin_detail,
        derivatives_detail=deriv_detail,
        momentum_detail=mom_detail,
        mtf_detail=mtf_detail,
        reason=(
            f"LIVE: composite {score.composite:.1f}/100 "
            f"(corr {corr_score:.0f}, reg {regime_score_final:.0f}, "
            f"der {deriv_score:.0f}, mom {mom_score:.0f}). "
            f"No trade — awaiting BTC event."
        ),
    )
    sig.last_price = live_price or candles_5m[-1].close
    sig.price_change_24h_pct = change_24h
    sig.price_source = price_src
    return sig


def _scan_with_observation(
    state,
    session: Session,
    btc_event: bool,
    btc_dir: str | None,
    btc_mag: float | None,
    btc_r_pct: float,
    btc_theta: float,
    btc_regime: Regime,
    regime_candles: int,
    reason: str,
    btc_candles,
) -> ScanResult:
    """Build a ScanResult with all coins populated as live observations."""
    primary_dir_hint = (
        Direction.Long if btc_r_pct > 0
        else Direction.Short if btc_r_pct < 0
        else Direction.NoTrade
    )
    coin_signals: list[CoinSignal] = []
    for coin in WATCHLIST:
        coin_signals.append(
            _build_observation_signal(
                coin, state, btc_candles, primary_dir_hint, session, btc_regime
            )
        )
    coin_signals.sort(key=lambda s: s.score.composite, reverse=True)
    for i, s in enumerate(coin_signals, start=1):
        s.rank = i

    # Live BTC price for the top bar
    btc_live, btc_change, _ = state.get_live_price("BTC")

    ror = compute_risk_of_ruin(trades_logged=len(state.trade_history))
    return ScanResult(
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
        timeframe=DEFAULT_TF,
        btc_event=btc_event,
        btc_direction=btc_dir,
        btc_magnitude=btc_mag,
        btc_return_pct=btc_r_pct,
        btc_theta=btc_theta,
        regime=btc_regime,
        regime_candles=regime_candles,
        session=session,
        coins=coin_signals,
        top_pick=None,
        daily_loss_pct=state.daily_loss_pct,
        open_positions=state.open_positions,
        ror=ror,
        circuit_breaker=state.circuit_breaker,
        circuit_breaker_reason=state.circuit_breaker_reason,
        pipeline_stopped_reason=reason,
        last_update_ms=int(_now_ms() * 1000),
        feed_status=state.get_feed_status(),
    )


# Backwards compat alias used in earlier code paths
_fallback_scan = _scan_with_observation


def run_full_pipeline(state) -> ScanResult | None:
    """
    Master orchestrator. Triggered on BTC 5m candle close.
    Returns a ScanResult (always — even if pipeline stops, we report why).
    """
    now = datetime.now(timezone.utc)

    # ── Reset circuit breaker at 00:00 UTC ───────────────────
    if now.hour == 0 and now.minute < 5:
        state.daily_loss_pct = 0.0
        state.circuit_breaker = False
        state.circuit_breaker_reason = ""

    # Daily-loss circuit breaker
    if state.daily_loss_pct <= -DAILY_LOSS_LIMIT_PCT:
        state.circuit_breaker = True
        state.circuit_breaker_reason = (
            f"Daily loss {state.daily_loss_pct:.2f}% ≤ −{DAILY_LOSS_LIMIT_PCT}%"
        )

    btc_candles = state.get_candles("BTCUSDT", "5m")

    # ── GATE 1: BTC Event Engine (Section 03) ────────────────
    triggered, btc_dir, btc_mag, btc_r_pct, btc_theta = detect_btc_event(
        btc_candles, DEFAULT_TF
    )

    # Always classify BTC regime so we can report it
    regime, regime_candles, _, regime_detail = classify_regime(
        btc_candles, regime_history=state.coins["BTCUSDT"].regime_history
    )
    state.decay_btc_event()

    if triggered and btc_dir is not None and btc_mag is not None:
        state.register_btc_event(btc_dir, btc_mag, btc_r_pct, btc_theta)

    session = get_current_session(now)

    # No live event AND no recent event memory → observation mode (live data, no trades)
    if not triggered and state.btc_event_candles_remaining == 0:
        return _scan_with_observation(
            state, session, False, None, None, btc_r_pct, btc_theta,
            regime, regime_candles,
            f"OBSERVATION MODE — no BTC event (|r_BTC|={abs(btc_r_pct):.3f}% ≤ θ={btc_theta*100:.2f}%)",
            btc_candles,
        )

    # Event direction we'll use (live event, or memory)
    active_btc_dir = btc_dir if triggered else state.btc_last_direction
    active_btc_mag = btc_mag if triggered else state.btc_last_magnitude

    # ── GATE 2: Session Filter (Section 07) ──────────────────
    if is_session_blocked(session):
        return _scan_with_observation(
            state, session, True, active_btc_dir, active_btc_mag,
            btc_r_pct, btc_theta, regime, regime_candles,
            f"SESSION_BLOCKED ({session.value})",
            btc_candles,
        )

    # Circuit breaker active → no new entries
    if state.circuit_breaker:
        return _scan_with_observation(
            state, session, True, active_btc_dir, active_btc_mag,
            btc_r_pct, btc_theta, regime, regime_candles,
            f"CIRCUIT_BREAKER_ACTIVE ({state.circuit_breaker_reason})",
            btc_candles,
        )

    # ── GATE 5: Regime (BTC-level) — SIDEWAYS = STOP ─────────
    if regime == Regime.Sideways:
        return _scan_with_observation(
            state, session, True, active_btc_dir, active_btc_mag,
            btc_r_pct, btc_theta, regime, regime_candles,
            "REGIME_SIDEWAYS (no trades during sideways markets)",
            btc_candles,
        )

    # ── GATE 8 (early): Risk-of-Ruin sanity check ────────────
    ror = compute_risk_of_ruin(trades_logged=len(state.trade_history))
    if ror.status == RoRStatus.Critical:
        return _scan_with_observation(
            state, session, True, active_btc_dir, active_btc_mag,
            btc_r_pct, btc_theta, regime, regime_candles,
            f"RISK_OF_RUIN_CRITICAL ({ror.ror_pct:.2f}%)",
            btc_candles,
        )

    # ── GATE 3 + 4 + 6 + 7: per-coin scoring ─────────────────
    primary_dir = (
        Direction.Long if active_btc_dir == "UP" else Direction.Short
    )

    coin_signals: list[CoinSignal] = []
    for coin in WATCHLIST:
        symbol = f"{coin}USDT"
        cs = state.coins[symbol]
        candles_5m = state.get_candles(symbol, "5m")
        candles_15m = state.get_candles(symbol, "15m")
        candles_1h = state.get_candles(symbol, "1h")

        # Insufficient data → register an empty/skip signal so UI shows it
        if len(candles_5m) < 60:
            sig = CoinSignal(
                coin=coin,
                score=composite_score(0, 0, 0, 0, 0),
                direction=Direction.NoTrade,
                decision=Decision.NoTrade,
                mtf=MtfResult.Weak,
                flags=["INSUFFICIENT_DATA"],
                reason="Building history… need 60+ 5m candles.",
            )
            coin_signals.append(sig)
            continue

        # Correlation (Sections 04/05)
        corr_score, corr_flags, corr_detail = compute_correlation(
            btc_candles, candles_5m, cs.rho_history
        )

        # Per-coin regime (we use BTC's regime for the coin, but score
        # also uses its own regime confirmation for added bonus)
        regime_coin, regime_coin_candles, regime_coin_score, regime_coin_detail = (
            classify_regime(candles_5m, regime_history=cs.regime_history)
        )

        # Derivatives (Section 08)
        deriv_score, deriv_flags, deriv_detail = compute_derivatives_score(
            coin, primary_dir, cs.derivatives
        )

        # Momentum (Section 09)
        mom_score, mom_detail = compute_momentum_score(candles_5m, primary_dir)

        # MTF Confluence (Section 10)
        mtf_result, mtf_adj, mtf_flags, mtf_detail = evaluate_mtf(
            primary_dir,
            primary_score=0.0,  # filled later for display
            candles_15m=candles_15m,
            candles_1h=candles_1h,
        )

        # False Signal Filter (Section 13) — uses BTC regime for coherence
        fs_flags = collect_false_signal_flags(
            coin=coin,
            session=session,
            regime=regime,                # BTC-level regime (Section 06 gate)
            mtf_result=mtf_result,
            correlation_flags=corr_flags,
            candles=candles_5m,
            tf_seconds=TF_SECONDS["5m"],
        )

        # Combine all flags, dedupe preserving order
        all_flags = list(
            dict.fromkeys(corr_flags + deriv_flags + mtf_flags + fs_flags)
        )

        # Composite score (Section 11) — note: regime score uses BTC-level
        # regime score (the dominant gate), with bonus from coin's confirmation.
        regime_score_final = max(regime_coin_score, 0.0)
        score = composite_score(
            corr_score, regime_score_final, deriv_score, mom_score, mtf_adj
        )
        mtf_detail.primary_score = score.composite

        # Determine direction & decision
        # Asian session requires Corr Score > 75
        eff_dir = primary_dir
        if (
            session == Session.Asian
            and corr_score < ASIAN_MIN_CORR_SCORE
        ):
            eff_dir = Direction.NoTrade
            all_flags.append("ASIAN_LOW_CORR")

        # Blocking flags → NoTrade
        if any(is_blocking(f) for f in all_flags):
            eff_dir = Direction.NoTrade

        decision = decide(score.composite, eff_dir)

        # Signal confirmation (Section 11)
        new_confirmed, entry_allowed = update_signal_confirmation(
            cs.last_direction, eff_dir, score.composite, cs.signal_confirmed_for
        )
        cs.last_direction = eff_dir
        cs.signal_confirmed_for = new_confirmed

        # Signal type (Section 12)
        sig_type = classify_signal_type(
            direction=eff_dir,
            btc_direction=active_btc_dir,
            regime=regime,
            funding_rate=cs.derivatives.funding_rate,
            long_short_ratio=cs.derivatives.long_short_ratio,
            oi_change=cs.derivatives.oi_change,
            liq_spike=cs.derivatives.liq_spike,
            correlation_score=corr_score,
            composite=score.composite,
        )

        # Trade levels (Section 15)
        atr = compute_atr(candles_5m)
        levels = None
        if (
            decision != Decision.NoTrade
            and entry_allowed
            and not state.circuit_breaker
        ):
            entry_price = candles_5m[-1].close
            levels = build_trade_levels(entry_price, eff_dir, atr, regime)
            if levels is None:
                all_flags.append("MIN_RR_NOT_MET")

        # Reason text (3 lines max — Section 00B)
        reason_parts = [
            f"Composite {score.composite:.1f}/100 "
            f"(corr {corr_score:.0f}, reg {regime_score_final:.0f}, "
            f"der {deriv_score:.0f}, mom {mom_score:.0f}, mtf {mtf_adj:+.0f}).",
            f"MTF {mtf_result.value}; ρ={corr_detail.rho:.2f}, "
            f"S={corr_detail.stability:.2f}, lag={corr_detail.lag}.",
            f"Confirmed {new_confirmed} candle(s); entry "
            f"{'ALLOWED' if entry_allowed else 'pending'}.",
        ]

        live_price, change_24h, price_src = state.get_live_price(coin)
        sig_obj = CoinSignal(
            coin=coin,
            score=score,
            direction=eff_dir,
            decision=decision,
            mtf=mtf_result,
            flags=all_flags,
            signal_type=sig_type,
            trade_levels=levels,
            confirmed_candles=new_confirmed,
            entry_allowed=entry_allowed,
            correlation_detail=corr_detail,
            regime_detail=regime_coin_detail,
            derivatives_detail=deriv_detail,
            momentum_detail=mom_detail,
            mtf_detail=mtf_detail,
            reason=" ".join(reason_parts),
        )
        sig_obj.last_price = live_price or candles_5m[-1].close
        sig_obj.price_change_24h_pct = change_24h
        sig_obj.price_source = price_src
        coin_signals.append(sig_obj)

    # Rank by composite (descending)
    coin_signals.sort(key=lambda s: s.score.composite, reverse=True)
    for i, s in enumerate(coin_signals, start=1):
        s.rank = i

    # Top pick: highest score with valid decision (≥70 + entry_allowed)
    top_pick = next(
        (
            s for s in coin_signals
            if s.decision != Decision.NoTrade and s.entry_allowed
        ),
        None,
    )

    return ScanResult(
        timestamp_utc=now.isoformat(),
        timeframe=DEFAULT_TF,
        btc_event=triggered or state.btc_event_candles_remaining > 0,
        btc_direction=active_btc_dir,
        btc_magnitude=active_btc_mag,
        btc_return_pct=btc_r_pct,
        btc_theta=btc_theta,
        regime=regime,
        regime_candles=regime_candles,
        session=session,
        coins=coin_signals,
        top_pick=top_pick,
        daily_loss_pct=state.daily_loss_pct,
        open_positions=state.open_positions,
        ror=ror,
        circuit_breaker=state.circuit_breaker,
        circuit_breaker_reason=state.circuit_breaker_reason,
        pipeline_stopped_reason="",
        last_update_ms=int(_now_ms() * 1000),
        feed_status=state.get_feed_status(),
    )
