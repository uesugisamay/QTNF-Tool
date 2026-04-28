"""
QTNF Tool — Data feed (Binance primary, Bybit fallback per Section 02).

REST: tries Binance Futures first; on any error/geo-block falls back
to Bybit V5 (category=linear). After the first Binance failure for an
endpoint family, Bybit becomes the default to keep logs quiet.

WebSocket: Binance combined stream (kline 5m/15m/1h + forceOrder) for
all 14 symbols (13 watchlist + BTC).
"""

import asyncio
import json
from typing import Awaitable, Callable

import httpx
import websockets

from constants import TIMEFRAMES
from qtnf_types import Candle

BINANCE_REST = "https://fapi.binance.com"
BINANCE_WS = "wss://fstream.binance.com/stream"
BYBIT_REST = "https://api.bybit.com"
OKX_REST = "https://www.okx.com"

# Per-endpoint upstream blocking flags — once a venue fails, skip it.
_blocked: dict[str, set[str]] = {
    "klines":  set(),  # populated with "binance" / "bybit" as they fail
    "funding": set(),
    "oi":      set(),
    "ls":      set(),
}

_active_source: dict[str, str] = {
    "klines": "—",
    "funding": "—",
    "oi": "—",
    "ls": "—",
    "ws": "—",
}


def get_active_sources() -> dict[str, str]:
    return dict(_active_source)

BYBIT_INTERVAL = {"1m": "1", "5m": "5", "15m": "15", "1h": "60", "4h": "240"}
OKX_INTERVAL = {"1m": "1m", "5m": "5m", "15m": "15m", "1h": "1H", "4h": "4H"}


def _coin_from_symbol(symbol: str) -> str:
    """ETHUSDT -> ETH"""
    return symbol[:-4] if symbol.endswith("USDT") else symbol


def _okx_inst(symbol: str) -> str:
    """ETHUSDT -> ETH-USDT-SWAP"""
    return f"{_coin_from_symbol(symbol)}-USDT-SWAP"


# ─────────────────────────────────────────────
# REST: HISTORICAL OHLCV
# ─────────────────────────────────────────────

async def _binance_klines(
    client: httpx.AsyncClient, symbol: str, interval: str, limit: int
) -> list[Candle]:
    url = f"{BINANCE_REST}/fapi/v1/klines"
    params = {"symbol": symbol, "interval": interval, "limit": limit}
    r = await client.get(url, params=params, timeout=10.0)
    r.raise_for_status()
    rows = r.json()
    return [
        Candle(
            open_time=int(x[0]),
            open=float(x[1]),
            high=float(x[2]),
            low=float(x[3]),
            close=float(x[4]),
            volume=float(x[5]),
        )
        for x in rows
    ]


async def _bybit_klines(
    client: httpx.AsyncClient, symbol: str, interval: str, limit: int
) -> list[Candle]:
    url = f"{BYBIT_REST}/v5/market/kline"
    params = {
        "category": "linear",
        "symbol": symbol,
        "interval": BYBIT_INTERVAL.get(interval, "5"),
        "limit": min(limit, 1000),
    }
    r = await client.get(url, params=params, timeout=10.0)
    r.raise_for_status()
    body = r.json()
    if body.get("retCode") != 0:
        raise RuntimeError(f"Bybit kline error: {body.get('retMsg')}")
    rows = body["result"]["list"]
    # Bybit returns DESCENDING (newest first) — reverse
    rows = list(reversed(rows))
    return [
        Candle(
            open_time=int(x[0]),
            open=float(x[1]),
            high=float(x[2]),
            low=float(x[3]),
            close=float(x[4]),
            volume=float(x[5]),
        )
        for x in rows
    ]


async def _okx_klines(
    client: httpx.AsyncClient, symbol: str, interval: str, limit: int
) -> list[Candle]:
    url = f"{OKX_REST}/api/v5/market/candles"
    params = {
        "instId": _okx_inst(symbol),
        "bar": OKX_INTERVAL.get(interval, "5m"),
        "limit": min(limit, 300),
    }
    r = await client.get(url, params=params, timeout=10.0)
    r.raise_for_status()
    body = r.json()
    if body.get("code") != "0":
        raise RuntimeError(f"OKX kline error: {body.get('msg')}")
    rows = body.get("data") or []
    if not rows:
        raise RuntimeError(f"OKX kline empty for {symbol}")
    rows = list(reversed(rows))  # OKX returns DESCENDING
    out: list[Candle] = []
    for x in rows:
        # Skip unconfirmed candle (last bar may be live)
        if len(x) >= 9 and x[8] != "1":
            continue
        out.append(
            Candle(
                open_time=int(x[0]),
                open=float(x[1]),
                high=float(x[2]),
                low=float(x[3]),
                close=float(x[4]),
                volume=float(x[5]),
            )
        )
    return out


async def fetch_historical(
    client: httpx.AsyncClient,
    symbol: str,
    interval: str,
    limit: int = 200,
) -> list[Candle]:
    if "binance" not in _blocked["klines"]:
        try:
            r = await _binance_klines(client, symbol, interval, limit)
            _active_source["klines"] = "binance"
            return r
        except Exception:
            _blocked["klines"].add("binance")
            print("[Klines] Binance blocked — trying Bybit")
    if "bybit" not in _blocked["klines"]:
        try:
            r = await _bybit_klines(client, symbol, interval, limit)
            _active_source["klines"] = "bybit"
            return r
        except Exception:
            _blocked["klines"].add("bybit")
            print("[Klines] Bybit blocked — falling back to OKX")
    r = await _okx_klines(client, symbol, interval, limit)
    _active_source["klines"] = "okx"
    return r


# ─────────────────────────────────────────────
# REST: FUNDING RATE
# ─────────────────────────────────────────────

async def _binance_funding(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{BINANCE_REST}/fapi/v1/fundingRate"
    r = await client.get(url, params={"symbol": symbol, "limit": 1}, timeout=10.0)
    r.raise_for_status()
    return float(r.json()[0]["fundingRate"])


async def _bybit_funding(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{BYBIT_REST}/v5/market/funding/history"
    r = await client.get(
        url,
        params={"category": "linear", "symbol": symbol, "limit": 1},
        timeout=10.0,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("retCode") != 0 or not body["result"]["list"]:
        raise RuntimeError(f"Bybit funding error: {body.get('retMsg')}")
    return float(body["result"]["list"][0]["fundingRate"])


async def _okx_funding(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{OKX_REST}/api/v5/public/funding-rate"
    r = await client.get(
        url, params={"instId": _okx_inst(symbol)}, timeout=10.0
    )
    r.raise_for_status()
    body = r.json()
    if body.get("code") != "0" or not body.get("data"):
        raise RuntimeError(f"OKX funding error: {body.get('msg')}")
    return float(body["data"][0]["fundingRate"])


async def fetch_funding_rate(client: httpx.AsyncClient, symbol: str) -> float:
    if "binance" not in _blocked["funding"]:
        try:
            r = await _binance_funding(client, symbol)
            _active_source["funding"] = "binance"
            return r
        except Exception:
            _blocked["funding"].add("binance")
            print("[Funding] Binance blocked — trying Bybit")
    if "bybit" not in _blocked["funding"]:
        try:
            r = await _bybit_funding(client, symbol)
            _active_source["funding"] = "bybit"
            return r
        except Exception:
            _blocked["funding"].add("bybit")
            print("[Funding] Bybit blocked — falling back to OKX")
    r = await _okx_funding(client, symbol)
    _active_source["funding"] = "okx"
    return r


# ─────────────────────────────────────────────
# REST: OPEN INTEREST
# ─────────────────────────────────────────────

async def _binance_oi(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{BINANCE_REST}/fapi/v1/openInterest"
    r = await client.get(url, params={"symbol": symbol}, timeout=10.0)
    r.raise_for_status()
    return float(r.json()["openInterest"])


async def _bybit_oi(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{BYBIT_REST}/v5/market/open-interest"
    r = await client.get(
        url,
        params={
            "category": "linear",
            "symbol": symbol,
            "intervalTime": "5min",
            "limit": 1,
        },
        timeout=10.0,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("retCode") != 0 or not body["result"]["list"]:
        raise RuntimeError(f"Bybit OI error: {body.get('retMsg')}")
    return float(body["result"]["list"][0]["openInterest"])


async def _okx_oi(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{OKX_REST}/api/v5/public/open-interest"
    r = await client.get(
        url,
        params={"instType": "SWAP", "instId": _okx_inst(symbol)},
        timeout=10.0,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("code") != "0" or not body.get("data"):
        raise RuntimeError(f"OKX OI error: {body.get('msg')}")
    return float(body["data"][0]["oi"])


async def fetch_open_interest(client: httpx.AsyncClient, symbol: str) -> float:
    if "binance" not in _blocked["oi"]:
        try:
            r = await _binance_oi(client, symbol)
            _active_source["oi"] = "binance"
            return r
        except Exception:
            _blocked["oi"].add("binance")
            print("[OI] Binance blocked — trying Bybit")
    if "bybit" not in _blocked["oi"]:
        try:
            r = await _bybit_oi(client, symbol)
            _active_source["oi"] = "bybit"
            return r
        except Exception:
            _blocked["oi"].add("bybit")
            print("[OI] Bybit blocked — falling back to OKX")
    r = await _okx_oi(client, symbol)
    _active_source["oi"] = "okx"
    return r


# ─────────────────────────────────────────────
# REST: LONG/SHORT RATIO
# ─────────────────────────────────────────────

async def _binance_ls(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{BINANCE_REST}/futures/data/globalLongShortAccountRatio"
    r = await client.get(
        url,
        params={"symbol": symbol, "period": "5m", "limit": 1},
        timeout=10.0,
    )
    r.raise_for_status()
    return float(r.json()[0]["longShortRatio"])


async def _bybit_ls(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{BYBIT_REST}/v5/market/account-ratio"
    r = await client.get(
        url,
        params={
            "category": "linear",
            "symbol": symbol,
            "period": "5min",
            "limit": 1,
        },
        timeout=10.0,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("retCode") != 0 or not body["result"]["list"]:
        raise RuntimeError(f"Bybit L/S error: {body.get('retMsg')}")
    rec = body["result"]["list"][0]
    buy = float(rec["buyRatio"])
    sell = float(rec["sellRatio"])
    return buy / sell if sell > 0 else 1.0


async def _okx_ls(client: httpx.AsyncClient, symbol: str) -> float:
    url = f"{OKX_REST}/api/v5/rubik/stat/contracts/long-short-account-ratio"
    r = await client.get(
        url,
        params={"ccy": _coin_from_symbol(symbol), "period": "5m"},
        timeout=10.0,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("code") != "0" or not body.get("data"):
        raise RuntimeError(f"OKX L/S error: {body.get('msg')}")
    # data: [[ts, ratio_str], ...] — newest first
    return float(body["data"][0][1])


async def fetch_ls_ratio(client: httpx.AsyncClient, symbol: str) -> float:
    if "binance" not in _blocked["ls"]:
        try:
            r = await _binance_ls(client, symbol)
            _active_source["ls"] = "binance"
            return r
        except Exception:
            _blocked["ls"].add("binance")
            print("[L/S] Binance blocked — trying Bybit")
    if "bybit" not in _blocked["ls"]:
        try:
            r = await _bybit_ls(client, symbol)
            _active_source["ls"] = "bybit"
            return r
        except Exception:
            _blocked["ls"].add("bybit")
            print("[L/S] Bybit blocked — falling back to OKX")
    r = await _okx_ls(client, symbol)
    _active_source["ls"] = "okx"
    return r


# ─────────────────────────────────────────────
# WEBSOCKET: KLINE (5m/15m/1h) + LIQUIDATION
# ─────────────────────────────────────────────

async def subscribe_all_streams(
    symbols: list[str],
    on_candle_close: Callable[[str, str, Candle], Awaitable[None]],
    on_liquidation: Callable[[str, float], Awaitable[None]],
):
    """
    One combined Binance WS connection. Fires on_candle_close for every
    confirmed kline (`x: True`) on each timeframe, and on every liquidation.
    """
    streams: list[str] = []
    for s in symbols:
        for tf in TIMEFRAMES:
            streams.append(f"{s.lower()}@kline_{tf}")
        streams.append(f"{s.lower()}@forceOrder")

    url = f"{BINANCE_WS}?streams=" + "/".join(streams)

    while True:
        try:
            async with websockets.connect(url, ping_interval=20) as ws:
                _active_source["ws"] = "binance"
                print(f"[WS] Connected — {len(streams)} streams")
                async for raw in ws:
                    msg = json.loads(raw)
                    stream = msg.get("stream", "")
                    data = msg.get("data", {})

                    if "@kline_" in stream:
                        k = data.get("k", {})
                        if not k.get("x"):
                            continue
                        tf = k.get("i", "5m")
                        symbol = k["s"]
                        candle = Candle(
                            open_time=int(k["t"]),
                            open=float(k["o"]),
                            high=float(k["h"]),
                            low=float(k["l"]),
                            close=float(k["c"]),
                            volume=float(k["v"]),
                        )
                        await on_candle_close(symbol, tf, candle)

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
            except Exception:
                pass  # silently skip — coin keeps last known funding
        await asyncio.sleep(8 * 3600)  # every 8h


async def poll_open_interest(client: httpx.AsyncClient, symbols: list[str], state):
    while True:
        for symbol in symbols:
            try:
                oi = await fetch_open_interest(client, symbol)
                state.update_oi(symbol, oi)
            except Exception:
                pass
        await asyncio.sleep(60)  # every 1 min


async def poll_ls_ratio(client: httpx.AsyncClient, symbols: list[str], state):
    while True:
        for symbol in symbols:
            try:
                ratio = await fetch_ls_ratio(client, symbol)
                state.update_ls_ratio(symbol, ratio)
            except Exception:
                pass
        await asyncio.sleep(300)  # every 5 min


# ─────────────────────────────────────────────
# REST: LIVE TICKER PRICES
# Multi-source fallback: Binance → Bybit → OKX → CoinGecko → CoinCap
# Returns dict[coin → (price, change_24h_pct, source)]
# ─────────────────────────────────────────────

# CoinGecko ID map for our 13-coin watchlist (+ BTC)
_COINGECKO_IDS = {
    "BTC": "bitcoin", "ETH": "ethereum", "XRP": "ripple", "DOGE": "dogecoin",
    "BNB": "binancecoin", "SOL": "solana", "WBT": "whitebit",
    "ADA": "cardano", "BCH": "bitcoin-cash", "LINK": "chainlink",
    "AVAX": "avalanche-2", "LTC": "litecoin", "OKB": "okb", "TON": "the-open-network",
}

# CoinCap ID map (slugs)
_COINCAP_IDS = {
    "BTC": "bitcoin", "ETH": "ethereum", "XRP": "xrp", "DOGE": "dogecoin",
    "BNB": "binance-coin", "SOL": "solana", "WBT": "whitebit-token",
    "ADA": "cardano", "BCH": "bitcoin-cash", "LINK": "chainlink",
    "AVAX": "avalanche", "LTC": "litecoin", "OKB": "okb", "TON": "toncoin",
}


_ticker_blocked: set[str] = set()


def _coin(symbol: str) -> str:
    return symbol[:-4] if symbol.endswith("USDT") else symbol


async def _binance_tickers(
    client: httpx.AsyncClient, symbols: list[str]
) -> dict[str, tuple[float, float]]:
    url = f"{BINANCE_REST}/fapi/v1/ticker/24hr"
    r = await client.get(url, timeout=10.0)
    r.raise_for_status()
    rows = r.json()
    by_symbol = {row["symbol"]: row for row in rows}
    out: dict[str, tuple[float, float]] = {}
    for s in symbols:
        row = by_symbol.get(s)
        if row:
            out[_coin(s)] = (
                float(row.get("lastPrice", 0) or 0),
                float(row.get("priceChangePercent", 0) or 0),
            )
    return out


async def _bybit_tickers(
    client: httpx.AsyncClient, symbols: list[str]
) -> dict[str, tuple[float, float]]:
    url = f"{BYBIT_REST}/v5/market/tickers"
    r = await client.get(url, params={"category": "linear"}, timeout=10.0)
    r.raise_for_status()
    body = r.json()
    if body.get("retCode") != 0:
        raise RuntimeError(body.get("retMsg"))
    rows = body["result"]["list"]
    by_symbol = {row["symbol"]: row for row in rows}
    out: dict[str, tuple[float, float]] = {}
    for s in symbols:
        row = by_symbol.get(s)
        if row:
            out[_coin(s)] = (
                float(row.get("lastPrice", 0) or 0),
                float(row.get("price24hPcnt", 0) or 0) * 100.0,
            )
    return out


async def _okx_tickers(
    client: httpx.AsyncClient, symbols: list[str]
) -> dict[str, tuple[float, float]]:
    url = f"{OKX_REST}/api/v5/market/tickers"
    r = await client.get(url, params={"instType": "SWAP"}, timeout=10.0)
    r.raise_for_status()
    body = r.json()
    if body.get("code") != "0":
        raise RuntimeError(body.get("msg"))
    rows = body.get("data") or []
    by_inst = {row["instId"]: row for row in rows}
    out: dict[str, tuple[float, float]] = {}
    for s in symbols:
        row = by_inst.get(_okx_inst(s))
        if row:
            last = float(row.get("last", 0) or 0)
            open_24h = float(row.get("open24h", 0) or 0)
            change_pct = ((last - open_24h) / open_24h * 100.0) if open_24h > 0 else 0.0
            out[_coin(s)] = (last, change_pct)
    return out


async def _coingecko_tickers(
    client: httpx.AsyncClient, symbols: list[str]
) -> dict[str, tuple[float, float]]:
    coins = [_coin(s) for s in symbols]
    ids = [_COINGECKO_IDS[c] for c in coins if c in _COINGECKO_IDS]
    if not ids:
        return {}
    url = "https://api.coingecko.com/api/v3/simple/price"
    params = {
        "ids": ",".join(ids),
        "vs_currencies": "usd",
        "include_24hr_change": "true",
    }
    r = await client.get(url, params=params, timeout=10.0)
    r.raise_for_status()
    body = r.json()
    out: dict[str, tuple[float, float]] = {}
    inv = {v: k for k, v in _COINGECKO_IDS.items()}
    for cg_id, data in body.items():
        coin = inv.get(cg_id)
        if not coin:
            continue
        out[coin] = (
            float(data.get("usd", 0) or 0),
            float(data.get("usd_24h_change", 0) or 0),
        )
    return out


async def _coincap_tickers(
    client: httpx.AsyncClient, symbols: list[str]
) -> dict[str, tuple[float, float]]:
    coins = [_coin(s) for s in symbols]
    ids = [_COINCAP_IDS[c] for c in coins if c in _COINCAP_IDS]
    if not ids:
        return {}
    url = "https://api.coincap.io/v2/assets"
    r = await client.get(
        url, params={"ids": ",".join(ids), "limit": 100}, timeout=10.0
    )
    r.raise_for_status()
    rows = r.json().get("data") or []
    inv = {v: k for k, v in _COINCAP_IDS.items()}
    out: dict[str, tuple[float, float]] = {}
    for row in rows:
        coin = inv.get(row.get("id"))
        if not coin:
            continue
        out[coin] = (
            float(row.get("priceUsd", 0) or 0),
            float(row.get("changePercent24Hr", 0) or 0),
        )
    return out


async def fetch_live_tickers(
    client: httpx.AsyncClient, symbols: list[str]
) -> tuple[dict[str, tuple[float, float]], str]:
    """Try venues in order; return (data, source_label)."""
    chain = [
        ("binance", _binance_tickers),
        ("bybit", _bybit_tickers),
        ("okx", _okx_tickers),
        ("coingecko", _coingecko_tickers),
        ("coincap", _coincap_tickers),
    ]
    last_err: Exception | None = None
    for name, fn in chain:
        if name in _ticker_blocked:
            continue
        try:
            data = await fn(client, symbols)
            if data:
                return data, name
        except Exception as e:
            last_err = e
            _ticker_blocked.add(name)
            print(f"[Ticker] {name} blocked — trying next ({e})")
    # If everything failed, attempt the chain again ignoring blocks (recoverable)
    _ticker_blocked.clear()
    for name, fn in chain:
        try:
            data = await fn(client, symbols)
            if data:
                return data, name
        except Exception as e:
            last_err = e
    if last_err:
        raise last_err
    return {}, "none"


async def poll_live_prices(
    client: httpx.AsyncClient, symbols: list[str], state, interval_s: float = 4.0
):
    """Poll live ticker every interval_s seconds and update state.live_prices."""
    while True:
        try:
            data, source = await fetch_live_tickers(client, symbols)
            for coin, (price, change_pct) in data.items():
                if price > 0:
                    state.update_live_price(coin, price, change_pct, source)
            state.set_feed_status("ticker", source)
        except Exception as e:
            print(f"[Ticker] all sources failed: {e}")
            state.set_feed_status("ticker", "down")
        await asyncio.sleep(interval_s)
