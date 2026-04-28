import { useEffect, useRef } from "react";
import { useSignalStore } from "../store/signalStore";
import type { ScanResult } from "../types";

/**
 * Connects to the FastAPI /ws endpoint and pushes ScanResult JSON
 * payloads into the Zustand store. Auto-reconnects on disconnect.
 */
export function useWebSocket() {
  const setScan = useSignalStore((s) => s.setScan);
  const setConnected = useSignalStore((s) => s.setConnected);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectTimer = useRef<number | null>(null);

  useEffect(() => {
    let stopped = false;

    const connect = () => {
      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const url = `${proto}//${window.location.host}/ws`;
      const ws = new WebSocket(url);
      wsRef.current = ws;

      ws.onopen = () => {
        setConnected(true);
        // keep-alive ping
        ws.send("ping");
      };

      ws.onmessage = (ev) => {
        try {
          const data = JSON.parse(ev.data) as ScanResult;
          setScan(data);
        } catch (err) {
          console.error("[WS] parse error", err);
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (!stopped) {
          reconnectTimer.current = window.setTimeout(connect, 3000);
        }
      };

      ws.onerror = () => ws.close();
    };

    connect();

    return () => {
      stopped = true;
      if (reconnectTimer.current) window.clearTimeout(reconnectTimer.current);
      wsRef.current?.close();
    };
  }, [setScan, setConnected]);
}
