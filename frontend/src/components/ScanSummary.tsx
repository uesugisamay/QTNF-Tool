import { useSignalStore } from "../store/signalStore";
import type { CoinSignal } from "../types";

const directionColor = (d: string) =>
  d === "Long"
    ? "text-long"
    : d === "Short"
      ? "text-short"
      : "text-muted";

const mtfBadge = (m: string) => {
  if (m === "Confirmed") return "bg-long/20 text-long";
  if (m === "Failed") return "bg-short/20 text-short";
  return "bg-slate-500/20 text-slate-300";
};

function ScoreBar({ value }: { value: number }) {
  const pct = Math.max(0, Math.min(100, value));
  const color =
    pct >= 75 ? "bg-long" : pct >= 50 ? "bg-amber-400" : "bg-slate-500";
  return (
    <div className="flex items-center gap-2">
      <div className="h-1.5 w-16 rounded-full bg-slate-700">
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
        Awaiting first scan…
      </div>
    );
  }

  return (
    <div className="overflow-y-auto">
      <table className="w-full text-sm">
        <thead className="sticky top-0 bg-panel text-xs uppercase text-muted">
          <tr>
            <th className="px-3 py-2 text-left">#</th>
            <th className="px-3 py-2 text-left">Coin</th>
            <th className="px-3 py-2 text-left">Dir</th>
            <th className="px-3 py-2 text-left">Score</th>
            <th className="px-3 py-2 text-left">MTF</th>
            <th className="px-3 py-2 text-left">Flags</th>
          </tr>
        </thead>
        <tbody>
          {scan.coins.map((c: CoinSignal) => {
            const active = c.coin === selectedCoin;
            return (
              <tr
                key={c.coin}
                onClick={() => selectCoin(c.coin)}
                className={`cursor-pointer border-b border-border/40 transition hover:bg-white/5 ${
                  active ? "bg-accent/10" : ""
                }`}
              >
                <td className="px-3 py-2 font-mono text-muted">{c.rank}</td>
                <td className="px-3 py-2 font-medium">{c.coin}</td>
                <td
                  className={`px-3 py-2 font-mono ${directionColor(c.direction)}`}
                >
                  {c.direction === "NoTrade" ? "—" : c.direction.toUpperCase()}
                </td>
                <td className="px-3 py-2">
                  <ScoreBar value={c.score.composite} />
                </td>
                <td className="px-3 py-2">
                  <span
                    className={`rounded px-1.5 py-0.5 text-xs ${mtfBadge(c.mtf)}`}
                  >
                    {c.mtf}
                  </span>
                </td>
                <td className="px-3 py-2 font-mono text-xs text-muted">
                  {c.flags.join(", ") || "—"}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
