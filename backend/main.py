"""
QTNF Tool — FastAPI server + WebSocket hub.

Boot sequence:
  1. Backfill historical OHLCV for all 13 coins + BTC × 3 timeframes
     (Binance primary, Bybit fallback per Section 02)
  2. Subscribe to combined Binance WebSocket (kline 5m/15m/1h + forceOrder)
  3. Poll funding (8 h), OI (1 min), L/S ratio (5 min) — Bybit fallback
  4. On every BTC 5 m candle close → run full pipeline → broadcast
     ScanResult JSON to all connected frontend clients.
"""

import asyncio
import json
import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from enum import Enum

import httpx
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from starlette.background import BackgroundTask

from constants import CANDLE_LIMIT, SYMBOLS, TIMEFRAMES
from data_feed import (
    fetch_historical,
    get_active_sources,
    poll_funding_rates,
    poll_live_prices,
    poll_ls_ratio,
    poll_open_interest,
    subscribe_all_streams,
)
from state import AppState

state = AppState()

ALL_SYMBOLS = ["BTCUSDT"] + SYMBOLS


def _json_default(obj):
    if isinstance(obj, Enum):
        return obj.value
    raise TypeError(f"Type {type(obj)} not serialisable")


def to_jsonable(scan_dict: dict) -> dict:
    """Round-trip through json with our default serialiser to coerce Enums."""
    return json.loads(json.dumps(scan_dict, default=_json_default))


@asynccontextmanager
async def lifespan(app: FastAPI):
    state.loop = asyncio.get_running_loop()

    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. Historical bootstrap
        print(
            f"[Init] Loading historical data for {len(ALL_SYMBOLS)} symbols "
            f"× {len(TIMEFRAMES)} timeframes..."
        )
        ok = 0
        for symbol in ALL_SYMBOLS:
            for tf in TIMEFRAMES:
                try:
                    candles = await fetch_historical(client, symbol, tf, CANDLE_LIMIT)
                    if candles:
                        state.set_candles(symbol, tf, candles)
                        ok += 1
                except Exception as e:
                    print(f"[Init] {symbol}/{tf}: {e}")
        print(f"[Init] Historical loaded: {ok}/{len(ALL_SYMBOLS)*len(TIMEFRAMES)} series")

        # 2 + 3. Background tasks
        ws_task = asyncio.create_task(
            subscribe_all_streams(
                ALL_SYMBOLS, state.on_candle_close, state.on_liquidation
            )
        )
        funding_task = asyncio.create_task(
            poll_funding_rates(client, ALL_SYMBOLS, state)
        )
        oi_task = asyncio.create_task(
            poll_open_interest(client, ALL_SYMBOLS, state)
        )
        ls_task = asyncio.create_task(poll_ls_ratio(client, ALL_SYMBOLS, state))
        ticker_task = asyncio.create_task(
            poll_live_prices(client, ALL_SYMBOLS, state, interval_s=4.0)
        )

        # Periodic pipeline scan — keeps the UI fed with live data
        async def periodic_scan():
            while True:
                try:
                    for feed, src in get_active_sources().items():
                        state.set_feed_status(feed, src)
                    state.trigger_pipeline()
                except Exception as e:
                    print(f"[PeriodicScan] {e}")
                await asyncio.sleep(5)

        scan_task = asyncio.create_task(periodic_scan())

        # Run a first pipeline pass once historical data is in place
        try:
            state.trigger_pipeline()
        except Exception as e:
            print(f"[Init] Initial pipeline run skipped: {e}")

        try:
            yield
        finally:
            for t in (ws_task, funding_task, oi_task, ls_task, ticker_task, scan_task):
                t.cancel()


app = FastAPI(lifespan=lifespan, title="QTNF Tool API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

connected_clients: list[WebSocket] = []


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "symbols": len(SYMBOLS),
        "clients": len(connected_clients),
        "has_scan": state.last_scan is not None,
    }


@app.get("/scan")
async def latest_scan():
    """Returns the latest ScanResult snapshot (or 204 if none)."""
    if state.last_scan is None:
        return {"status": "warming_up"}
    return to_jsonable(asdict(state.last_scan))


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.append(websocket)
    print(f"[WS-Client] Connected (total: {len(connected_clients)})")

    # Push current snapshot immediately so the UI has data before next 5m close
    if state.last_scan is not None:
        try:
            await websocket.send_json(to_jsonable(asdict(state.last_scan)))
        except Exception:
            pass

    try:
        while True:
            await websocket.receive_text()  # keep alive
    except WebSocketDisconnect:
        pass
    finally:
        if websocket in connected_clients:
            connected_clients.remove(websocket)
        print(f"[WS-Client] Disconnected (total: {len(connected_clients)})")


async def broadcast(scan_result_dict: dict):
    """Called by pipeline after each scan run."""
    payload = to_jsonable(scan_result_dict)
    for client in connected_clients.copy():
        try:
            await client.send_json(payload)
        except Exception:
            if client in connected_clients:
                connected_clients.remove(client)


# ---------------------------------------------------------------------------
# Reverse-proxy to Vite dev server (so the user's preview at externalPort 80
# serves the UI without needing :5000 in the URL).
# ---------------------------------------------------------------------------
FRONTEND_PORT = int(os.environ.get("FRONTEND_PORT", 5000))
FRONTEND_BASE = f"http://127.0.0.1:{FRONTEND_PORT}"
_proxy_client: httpx.AsyncClient | None = None


def _get_proxy_client() -> httpx.AsyncClient:
    global _proxy_client
    if _proxy_client is None:
        _proxy_client = httpx.AsyncClient(timeout=30.0, follow_redirects=False)
    return _proxy_client


@app.api_route(
    "/{full_path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"],
)
async def proxy_to_vite(full_path: str, request: Request):
    client = _get_proxy_client()
    url = f"{FRONTEND_BASE}/{full_path}"
    if request.url.query:
        url = f"{url}?{request.url.query}"

    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower() not in ("host", "content-length")
    }
    body = await request.body()

    try:
        upstream = await client.request(
            request.method,
            url,
            headers=headers,
            content=body,
        )
    except httpx.ConnectError:
        return Response(
            content=b"<h1>Frontend dev server unavailable</h1>"
            b"<p>Vite (port 5000) is not responding. Is the Frontend workflow running?</p>",
            status_code=502,
            media_type="text/html",
        )

    response_headers = {
        k: v
        for k, v in upstream.headers.items()
        if k.lower()
        not in ("content-encoding", "content-length", "transfer-encoding", "connection")
    }
    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=response_headers,
    )


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
