"""
QTNF Tool — Shared AppState (thread-safe coin state + pipeline trigger).
"""

import asyncio
import threading
from collections import defaultdict, deque

from qtnf_types import Candle, DerivativesData


class CoinState:
    def __init__(self):
        self.candles: dict[str, deque] = {
            tf: deque(maxlen=200) for tf in ["5m", "15m", "1h"]
        }
        self.derivatives = DerivativesData()
        self.liq_buffer: deque = deque(maxlen=20)


class AppState:
    def __init__(self):
        self._lock = threading.Lock()
        self.coins: dict[str, CoinState] = defaultdict(CoinState)
        self.btc_event_candles_remaining = 0
        self.btc_last_direction: str | None = None
        self.btc_last_magnitude: float | None = None
        self.daily_loss_pct = 0.0
        self.open_positions = 0
        self.trade_history: list = []

    # ── candles ──────────────────────────────
    def set_candles(self, symbol: str, tf: str, candles: list[Candle]):
        with self._lock:
            self.coins[symbol].candles[tf].extend(candles)

    def push_candle(self, symbol: str, candle: Candle):
        with self._lock:
            self.coins[symbol].candles["5m"].append(candle)

    # ── derivatives ──────────────────────────
    def update_funding_rate(self, symbol: str, rate: float):
        with self._lock:
            self.coins[symbol].derivatives.funding_rate = rate

    def update_oi(self, symbol: str, oi_change: float):
        with self._lock:
            self.coins[symbol].derivatives.oi_change = oi_change

    def update_ls_ratio(self, symbol: str, ratio: float):
        with self._lock:
            self.coins[symbol].derivatives.long_short_ratio = ratio

    def push_liquidation(self, symbol: str, size_usd: float):
        with self._lock:
            self.coins[symbol].liq_buffer.append(size_usd)

    # ── async callbacks ──────────────────────
    async def on_candle_close(self, symbol: str, candle: Candle):
        """Called by WebSocket handler on every confirmed candle close."""
        self.push_candle(symbol, candle)
        self.trigger_pipeline(symbol)

    async def on_liquidation(self, symbol: str, size_usd: float):
        self.push_liquidation(symbol, size_usd)

    # ── pipeline ─────────────────────────────
    def trigger_pipeline(self, symbol: str):
        """Run full scoring pipeline and broadcast results."""
        try:
            from pipeline import run_full_pipeline
            result = run_full_pipeline(self, symbol)
            if result:
                from main import broadcast
                asyncio.create_task(broadcast(result.to_dict()))
        except Exception as e:
            print(f"[Pipeline] {symbol}: {e}")
