import { useEffect, useRef } from "react";
import { createChart, type IChartApi } from "lightweight-charts";
import { useSignalStore } from "../store/signalStore";

/**
 * Live price chart for the selected coin.
 * NOTE: candle data feed will be wired in once the backend
 * exposes the OHLCV snapshot — placeholder area chart for now.
 */
export function PriceChart() {
  const selected = useSignalStore((s) => s.getSelected());
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);

  useEffect(() => {
    if (!containerRef.current) return;

    const chart = createChart(containerRef.current, {
      layout: { background: { color: "#121826" }, textColor: "#94a3b8" },
      grid: {
        vertLines: { color: "#1f2937" },
        horzLines: { color: "#1f2937" },
      },
      timeScale: { borderColor: "#1f2937", timeVisible: true },
      rightPriceScale: { borderColor: "#1f2937" },
      width: containerRef.current.clientWidth,
      height: 320,
    });
    chartRef.current = chart;

    const handleResize = () => {
      if (containerRef.current && chartRef.current) {
        chartRef.current.applyOptions({
          width: containerRef.current.clientWidth,
        });
      }
    };
    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      chart.remove();
    };
  }, []);

  return (
    <div className="rounded border border-border bg-panel">
      <div className="flex items-center justify-between border-b border-border px-4 py-2">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">
          Price Chart
        </h3>
        <span className="font-mono text-sm">{selected?.coin ?? "—"}</span>
      </div>
      <div ref={containerRef} className="h-[320px] w-full" />
    </div>
  );
}
