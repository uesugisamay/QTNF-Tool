import { useSignalStore } from "../store/signalStore";
import type { CoinSignal, Decision, Direction, MtfResult } from "../types";

const directionColor = (d: Direction) =>
  d === "LONG" ? "text-long" : d === "SHORT" ? "text-short" : "text-muted";

const decisionBadge = (d: Decision) => {
  switch (d) {
    case "STRONG_LONG":
      return "bg-long/30 text-long border border-long/40";
    case "LONG":
      return "bg-long/15 text-long border border-long/30";
    case "STRONG_SHORT":
      return "bg-short/30 text-short border border-short/40";
    case "SHORT":
      return "bg-short/15 text-short border border-short/30";
    default:
      return "bg-slate-700/40 text-slate-400 border border-slate-600/40";
  }
};

const decisionLabel = (d: Decision) => {
  switch (d) {
    case "STRONG_LONG":
      return "STRONG L";
    case "STRONG_SHORT":
      return "STRONG S";
    case "LONG":
      return "LONG";
    case "SHORT":
      return "SHORT";
    default:
      return "—";
  }
};

const mtfBadge = (m: MtfResult) =>
  m === "CONFIRMED"
    ? "bg-long/20 text-long"
    : m === "FAILED"
      ? "bg-short/20 text-short"
      : "bg-slate-500/20 text-slate-300";

function ScoreBar({ value }: { value: number }) {
  const pct = Math.max(0, Math.min(100, value));
  const color =
    pct >= 85
      ? "bg-long"
      : pct >= 70
        ? "bg-emerald-500/70"
        : pct >= 50
          ? "bg-amber-400"
          : "bg-slate-500";
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-14 rounded-full bg-slate-700">
        <div
          className={`h-full rounded-full ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <span className="font-mono text-xs">{pct.toFixed(0)}</span>
    </div>
  );
}

export function ScanSummary() {
  const scan = useSignalStore((s) => s.scan);
  const selectedCoin = useSignalStore((s) => s.selectedCoin);
  const selectCoin = useSignalStore((s) => s.selectCoin);

  if (!scan) {
    return (
      <div className="flex h-full items-center justify-center text-sm text-muted">
        Connecting to live feed…
      </div>
    );
  }

  const fmtPrice = (p: number) => {
    if (!p) return "—";
    if (p >= 1000) return p.toLocaleString(undefined, { maximumFractionDigits: 2 });
    if (p >= 1) return p.toFixed(3);
    if (p >= 0.01) return p.toFixed(4);
    return p.toFixed(6);
  };

  return (
    <div className="overflow-y-auto">
      <table className="w-full text-sm">
        <thead className="sticky top-0 bg-panel text-[10px] uppercase tracking-wide text-muted">
          <tr>
            <th className="px-2 py-2 text-left">#</th>
            <th className="px-2 py-2 text-left">Coin</th>
            <th className="px-2 py-2 text-right">Price</th>
            <th className="px-2 py-2 text-right">24h</th>
            <th className="px-2 py-2 text-left">Decision</th>
            <th className="px-2 py-2 text-left">Score</th>
            <th className="px-2 py-2 text-left">MTF</th>
            <th className="px-2 py-2 text-left">Conf</th>
          </tr>
        </thead>
        <tbody>
          {scan.coins.map((c: CoinSignal) => {
            const active = c.coin === selectedCoin;
            const ch = c.price_change_24h_pct ?? 0;
            const chColor =
              ch > 0 ? "text-long" : ch < 0 ? "text-short" : "text-muted";
            return (
              <tr
                key={c.coin}
                onClick={() => selectCoin(c.coin)}
                className={`cursor-pointer border-b border-border/40 transition hover:bg-white/5 ${
                  active ? "bg-accent/10" : ""
                }`}
              >
                <td className="px-2 py-2 font-mono text-muted">{c.rank}</td>
                <td className={`px-2 py-2 font-medium ${directionColor(c.direction)}`}>
                  {c.coin}
                </td>
                <td className="px-2 py-2 text-right font-mono text-xs">
                  {fmtPrice(c.last_price)}
                </td>
                <td className={`px-2 py-2 text-right font-mono text-xs ${chColor}`}>
                  {ch ? `${ch >= 0 ? "+" : ""}${ch.toFixed(2)}%` : "—"}
                </td>
                <td className="px-2 py-2">
                  <span
                    className={`rounded px-1.5 py-0.5 font-mono text-[10px] ${decisionBadge(c.decision)}`}
                  >
                    {decisionLabel(c.decision)}
                  </span>
                </td>
                <td className="px-2 py-2">
                  <ScoreBar value={c.score.composite} />
                </td>
                <td className="px-2 py-2">
                  <span className={`rounded px-1.5 py-0.5 text-[10px] ${mtfBadge(c.mtf)}`}>
                    {c.mtf}
                  </span>
                </td>
                <td className="px-2 py-2 font-mono text-xs">
                  <span className={c.entry_allowed ? "text-long" : "text-muted"}>
                    {c.confirmed_candles}/2
                  </span>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
