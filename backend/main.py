"""
QTNF Tool — FastAPI server + WebSocket hub.

Boots:
  1. Loads historical OHLCV for all 13 coins × 3 timeframes
  2. Subscribes to combined Binance WebSocket (kline + forceOrder)
  3. Polls funding (8h), OI (1m), L/S ratio (5m)
  4. Pushes ScanResult JSON to all connected frontend clients
"""

import asyncio
import os
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from constants import CANDLE_LIMIT, SYMBOLS, TIMEFRAMES
from data_feed import (
    fetch_historical,
    poll_funding_rates,
    poll_ls_ratio,
    poll_open_interest,
    subscribe_all_streams,
)
from state import AppState

state = AppState()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with httpx.AsyncClient(timeout=30.0) as client:
        # 1. Load historical candles
        print(f"[Init] Loading historical data for {len(SYMBOLS)} symbols × {len(TIMEFRAMES)} timeframes...")
        for symbol in SYMBOLS + ["BTCUSDT"]:
            for tf in TIMEFRAMES:
                try:
                    candles = await fetch_historical(client, symbol, tf, CANDLE_LIMIT)
                    state.set_candles(symbol, tf, candles)
                except Exception as e:
                    print(f"[Init] {symbol}/{tf}: {e}")
        print("[Init] Historical data loaded")

        # 2. Background tasks
        ws_task = asyncio.create_task(
            subscribe_all_streams(
                SYMBOLS + ["BTCUSDT"],
                state.on_candle_close,
                state.on_liquidation,
            )
        )
        funding_task = asyncio.create_task(poll_funding_rates(client, SYMBOLS, state))
        oi_task = asyncio.create_task(poll_open_interest(client, SYMBOLS, state))
        ls_task = asyncio.create_task(poll_ls_ratio(client, SYMBOLS, state))

        try:
            yield
        finally:
            for t in (ws_task, funding_task, oi_task, ls_task):
                t.cancel()


app = FastAPI(lifespan=lifespan, title="QTNF Tool API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Connected frontend WebSocket clients
connected_clients: list[WebSocket] = []


@app.get("/health")
async def health():
    return {"status": "ok", "symbols": len(SYMBOLS), "clients": len(connected_clients)}


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket):
    await websocket.accept()
    connected_clients.append(websocket)
    print(f"[WS-Client] Connected (total: {len(connected_clients)})")
    try:
        while True:
            await websocket.receive_text()  # keep alive
    except WebSocketDisconnect:
        if websocket in connected_clients:
            connected_clients.remove(websocket)
        print(f"[WS-Client] Disconnected (total: {len(connected_clients)})")


async def broadcast(scan_result_dict: dict):
    """Called by pipeline after each scan run."""
    for client in connected_clients.copy():
        try:
            await client.send_json(scan_result_dict)
        except Exception:
            if client in connected_clients:
                connected_clients.remove(client)


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", 8000))
    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
