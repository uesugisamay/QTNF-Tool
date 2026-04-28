"""
QTNF Tool — Shared AppState (thread-safe coin state + pipeline trigger).
"""

import asyncio
import threading
from collections import defaultdict, deque
from typing import Optional

from constants import (
    BTC_EVENT_EXPIRY_CANDLES,
    LIQ_BUFFER_SIZE,
    RHO_HISTORY_FOR_BREAKDOWN,
    TIMEFRAMES,
)
from qtnf_types import Candle, DerivativesData, Direction, ScanResult


class CoinState:
    """Per-symbol mutable state."""

    def __init__(self):
        # OHLCV by timeframe
        self.candles: dict[str, deque] = {tf: deque(maxlen=300) for tf in TIMEFRAMES}
        # Derivatives snapshot (funding, OI change, L/S ratio, liq spike)
        self.derivatives = DerivativesData()
        # Last raw OI value to compute % change
        self.last_oi: float | None = None
        # Recent liquidation USD sizes
        self.liq_buffer: deque = deque(maxlen=LIQ_BUFFER_SIZE)
        # Rolling history of correlation ρ (used for stability + breakdown)
        self.rho_history: deque = deque(maxlen=RHO_HISTORY_FOR_BREAKDOWN)
        # Rolling history of regime classifications (for confirmation count)
        self.regime_history: deque = deque(maxlen=20)
        # Signal confirmation tracking (Section 11)
        self.last_direction: Direction = Direction.NoTrade
        self.signal_confirmed_for: int = 0


class AppState:
    """Thread-safe global app state."""

    def __init__(self):
        self._lock = threading.Lock()
        self.coins: dict[str, CoinState] = defaultdict(CoinState)

        # BTC event memory (Section 11 — signal expires after 3 BTC candles)
        self.btc_event_candles_remaining = 0
        self.btc_last_direction: Optional[str] = None
        self.btc_last_magnitude: Optional[float] = None
        self.btc_last_return_pct: float = 0.0
        self.btc_last_theta: float = 0.003

        # Risk / circuit breaker state
        self.daily_loss_pct: float = 0.0
        self.open_positions: int = 0
        self.trade_history: list = []
        self.circuit_breaker: bool = False
        self.circuit_breaker_reason: str = ""

        # Latest scan result (snapshot for new WebSocket clients)
        self.last_scan: Optional[ScanResult] = None

        # asyncio loop reference (set in main on startup)
        self.loop: Optional[asyncio.AbstractEventLoop] = None

        # ── Live ticker overlay ──────────────────────────────
        # Keyed by coin symbol w/o USDT (e.g. "ETH", "BTC")
        self.live_prices: dict[str, float] = {}
        self.live_price_change_24h: dict[str, float] = {}
        self.live_price_source: dict[str, str] = {}
        # Per-feed health status surfaced to UI
        self.feed_status: dict[str, str] = {
            "klines": "—",
            "funding": "—",
            "oi": "—",
            "ls": "—",
            "ws": "—",
            "ticker": "—",
        }

    # ── candles ──────────────────────────────────────────
    def set_candles(self, symbol: str, tf: str, candles: list[Candle]):
        with self._lock:
            self.coins[symbol].candles[tf].clear()
            self.coins[symbol].candles[tf].extend(candles)

    def push_candle(self, symbol: str, tf: str, candle: Candle):
        with self._lock:
            self.coins[symbol].candles[tf].append(candle)

    def get_candles(self, symbol: str, tf: str = "5m") -> list[Candle]:
        with self._lock:
            return list(self.coins[symbol].candles[tf])

    # ── derivatives ──────────────────────────────────────
    def update_funding_rate(self, symbol: str, rate: float):
        with self._lock:
            self.coins[symbol].derivatives.funding_rate = rate

    def update_oi(self, symbol: str, oi_value: float):
        """Stores raw OI and computes % change vs previous."""
        with self._lock:
            cs = self.coins[symbol]
            if cs.last_oi is not None and cs.last_oi > 0:
                cs.derivatives.oi_change = (oi_value - cs.last_oi) / cs.last_oi
            cs.last_oi = oi_value

    def update_ls_ratio(self, symbol: str, ratio: float):
        with self._lock:
            self.coins[symbol].derivatives.long_short_ratio = ratio

    def push_liquidation(self, symbol: str, size_usd: float):
        with self._lock:
            self.coins[symbol].liq_buffer.append(size_usd)
            buf = self.coins[symbol].liq_buffer
            if len(buf) >= 5:
                avg = sum(list(buf)[:-1]) / max(1, len(buf) - 1)
                self.coins[symbol].derivatives.liq_spike = (
                    size_usd / avg if avg > 0 else 0.0
                )

    # ── live ticker prices ──────────────────────────────
    def update_live_price(
        self, coin: str, price: float, change_24h_pct: float, source: str
    ):
        with self._lock:
            self.live_prices[coin] = price
            self.live_price_change_24h[coin] = change_24h_pct
            self.live_price_source[coin] = source

    def get_live_price(self, coin: str) -> tuple[float, float, str]:
        with self._lock:
            return (
                self.live_prices.get(coin, 0.0),
                self.live_price_change_24h.get(coin, 0.0),
                self.live_price_source.get(coin, ""),
            )

    def set_feed_status(self, feed: str, source: str):
        with self._lock:
            self.feed_status[feed] = source

    def get_feed_status(self) -> dict:
        with self._lock:
            return dict(self.feed_status)

    # ── BTC event tracking ──────────────────────────────
    def register_btc_event(
        self, direction: str, magnitude: float, r_pct: float, theta: float
    ):
        with self._lock:
            self.btc_last_direction = direction
            self.btc_last_magnitude = magnitude
            self.btc_last_return_pct = r_pct
            self.btc_last_theta = theta
            self.btc_event_candles_remaining = BTC_EVENT_EXPIRY_CANDLES

    def decay_btc_event(self):
        """Called once per BTC 5m close — counts down expiry."""
        with self._lock:
            if self.btc_event_candles_remaining > 0:
                self.btc_event_candles_remaining -= 1
            if self.btc_event_candles_remaining == 0:
                self.btc_last_direction = None
                self.btc_last_magnitude = None

    # ── async callbacks ─────────────────────────────────
    async def on_candle_close(self, symbol: str, tf: str, candle: Candle):
        """WS handler: every confirmed candle close."""
        self.push_candle(symbol, tf, candle)
        # Also surface the close as a live price snapshot
        coin = symbol[:-4] if symbol.endswith("USDT") else symbol
        self.update_live_price(
            coin, float(candle.close),
            self.live_price_change_24h.get(coin, 0.0),
            self.live_price_source.get(coin, "binance_ws"),
        )
        # Pipeline triggers on BTC 5m close (in addition to periodic scan)
        if symbol == "BTCUSDT" and tf == "5m":
            self.trigger_pipeline()

    async def on_liquidation(self, symbol: str, size_usd: float):
        self.push_liquidation(symbol, size_usd)

    # ── pipeline trigger ────────────────────────────────
    def trigger_pipeline(self):
        try:
            from pipeline import run_full_pipeline
            result = run_full_pipeline(self)
            if result:
                with self._lock:
                    self.last_scan = result
                from main import broadcast
                if self.loop is not None:
                    asyncio.run_coroutine_threadsafe(
                        broadcast(result.to_dict()), self.loop
                    )
        except Exception as e:
            import traceback
            print(f"[Pipeline] ERROR: {e}")
            traceback.print_exc()
