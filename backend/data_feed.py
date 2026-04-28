"""
QTNF Tool — Binance Public API data feed.

REST endpoints:  https://fapi.binance.com
WebSocket:       wss://fstream.binance.com/stream

All endpoints are public — no auth required.
"""

import asyncio
import json
from typing import Callable

import httpx
import websockets

from qtnf_types import Candle

BINANCE_REST = "https://fapi.binance.com"
BINANCE_WS = "wss://fstream.binance.com/stream"


# ─────────────────────────────────────────────
# REST: HISTORICAL OHLCV
# ─────────────────────────────────────────────
# GET /fapi/v1/klines
# Returns: [ [openTime, open, high, low, close, volume, ...], ... ]
# Binance returns ASCENDING order (oldest first) — no reversal needed.

async def fetch_historical(
    client: httpx.AsyncClient,
    symbol: str,    # e.g. "ETHUSDT"
    interval: str,  # "5m", "15m", "1h"
    limit: int = 200,
) -> list[Candle]:
    url = f"{BINANCE_REST}/fapi/v1/klines"
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    rows = resp.json()
    return [
        Candle(
            open_time=int(row[0]),
            open=float(row[1]),
            high=float(row[2]),
            low=float(row[3]),
            close=float(row[4]),
            volume=float(row[5]),
        )
        for row in rows
    ]


# ─────────────────────────────────────────────
# REST: FUNDING RATE — poll every 8h
# ─────────────────────────────────────────────
async def fetch_funding_rate(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{BINANCE_REST}/fapi/v1/fundingRate"
    params = {"symbol": symbol, "limit": 1}
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    data = resp.json()
    return float(data[0]["fundingRate"])


# ─────────────────────────────────────────────
# REST: OPEN INTEREST — poll every 1 min
# ─────────────────────────────────────────────
async def fetch_open_interest(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{BINANCE_REST}/fapi/v1/openInterest"
    params = {"symbol": symbol}
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    data = resp.json()
    return float(data["openInterest"])


# ─────────────────────────────────────────────
# REST: LONG/SHORT RATIO — poll every 5 min
# ─────────────────────────────────────────────
async def fetch_ls_ratio(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{BINANCE_REST}/futures/data/globalLongShortAccountRatio"
    params = {"symbol": symbol, "period": "5m", "limit": 1}
    resp = await client.get(url, params=params)
    resp.raise_for_status()
    data = resp.json()
    return float(data[0]["longShortRatio"])


# ─────────────────────────────────────────────
# WEBSOCKET: KLINE + LIQUIDATION STREAMS
# ─────────────────────────────────────────────
# Combined stream — ONE connection, ALL coins.
# Kline payload key: "x" == True means candle is CLOSED.

async def subscribe_all_streams(
    symbols: list[str],
    on_candle_close: Callable,   # async callback(symbol, Candle)
    on_liquidation: Callable,    # async callback(symbol, size_usd)
):
    kline_streams = [f"{s.lower()}@kline_5m" for s in symbols]
    liq_streams = [f"{s.lower()}@forceOrder" for s in symbols]
    all_streams = kline_streams + liq_streams

    url = f"{BINANCE_WS}?streams=" + "/".join(all_streams)

    while True:  # auto-reconnect loop
        try:
            async with websockets.connect(url, ping_interval=20) as ws:
                print(f"[WS] Connected — {len(all_streams)} streams")
                async for raw in ws:
                    msg = json.loads(raw)
                    stream = msg.get("stream", "")
                    data = msg.get("data", {})

                    if "@kline_" in stream:
                        k = data.get("k", {})
                        if k.get("x"):  # candle closed
                            symbol = k["s"]
                            candle = Candle(
                                open_time=int(k["t"]),
                                open=float(k["o"]),
                                high=float(k["h"]),
                                low=float(k["l"]),
                                close=float(k["c"]),
                                volume=float(k["v"]),
                            )
                            await on_candle_close(symbol, candle)

                    elif "@forceOrder" in stream:
                        o = data.get("o", {})
                        symbol = o.get("s", "")
                        size_usd = float(o.get("q", 0)) * float(o.get("p", 0))
                        await on_liquidation(symbol, size_usd)

        except Exception as e:
            print(f"[WS] Disconnected: {e} — reconnecting in 3s")
            await asyncio.sleep(3)


# ─────────────────────────────────────────────
# POLLING TASKS
# ─────────────────────────────────────────────

async def poll_funding_rates(client: httpx.AsyncClient, symbols: list[str], state):
    while True:
        for symbol in symbols:
            try:
                rate = await fetch_funding_rate(client, symbol)
                state.update_funding_rate(symbol, rate)
            except Exception as e:
                print(f"[Funding] {symbol}: {e}")
        await asyncio.sleep(8 * 3600)  # every 8 hours


async def poll_open_interest(client: httpx.AsyncClient, symbols: list[str], state):
    prev_oi: dict[str, float] = {}
    while True:
        for symbol in symbols:
            try:
                current_oi = await fetch_open_interest(client, symbol)
                prev = prev_oi.get(symbol)
                if prev and prev > 0:
                    oi_change = (current_oi - prev) / prev * 100.0
                    state.update_oi(symbol, oi_change)
                prev_oi[symbol] = current_oi
            except Exception as e:
                print(f"[OI] {symbol}: {e}")
        await asyncio.sleep(60)  # every 1 minute


async def poll_ls_ratio(client: httpx.AsyncClient, symbols: list[str], state):
    while True:
        for symbol in symbols:
            try:
                ratio = await fetch_ls_ratio(client, symbol)
                state.update_ls_ratio(symbol, ratio)
            except Exception as e:
                print(f"[L/S] {symbol}: {e}")
        await asyncio.sleep(300)  # every 5 minutes
