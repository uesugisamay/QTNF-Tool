import { useSignalStore } from "../store/signalStore";

function Stat({
  label,
  value,
  highlight,
}: {
  label: string;
  value: string;
  highlight?: "long" | "short" | "muted" | "warn";
}) {
  const color =
    highlight === "long"
      ? "text-long"
      : highlight === "short"
        ? "text-short"
        : highlight === "warn"
          ? "text-amber-400"
          : "text-slate-200";
  return (
    <div>
      <div className="text-[10px] uppercase tracking-wide text-muted">
        {label}
      </div>
      <div className={`mt-0.5 font-mono text-sm ${color}`}>{value}</div>
    </div>
  );
}

export function RiskPanel() {
  const selected = useSignalStore((s) => s.getSelected());
  const scan = useSignalStore((s) => s.scan);

  if (!selected) return null;

  const lvl = selected.trade_levels;
  const ror = scan?.ror;

  return (
    <div className="rounded border border-border bg-panel p-4">
      <div className="mb-3 flex items-baseline justify-between">
        <h3 className="text-sm font-semibold uppercase tracking-wide text-muted">
          Risk &amp; Levels
        </h3>
        <div
          className={
            selected.direction === "LONG"
              ? "text-long font-mono text-xs"
              : selected.direction === "SHORT"
                ? "text-short font-mono text-xs"
                : "text-muted font-mono text-xs"
          }
        >
          {selected.direction.replace("_", " ")} ·{" "}
          {selected.signal_type !== "NONE" ? selected.signal_type : "—"}
        </div>
      </div>

      {lvl ? (
        <div className="grid grid-cols-2 gap-3">
          <Stat
            label="Entry Range"
            value={`${lvl.entry_low.toFixed(4)} – ${lvl.entry_high.toFixed(4)}`}
          />
          <Stat
            label="Stop Loss"
            value={lvl.stop_loss.toFixed(4)}
            highlight="short"
          />
          <Stat label="TP1 (50%)" value={lvl.tp1.toFixed(4)} highlight="long" />
          <Stat label="TP2 (30%)" value={lvl.tp2.toFixed(4)} highlight="long" />
          <Stat label="ATR(14)" value={lvl.atr.toFixed(4)} />
          <Stat
            label="R:R"
            value={`1 : ${lvl.rr_ratio.toFixed(2)}`}
            highlight={lvl.rr_ratio >= 2 ? "long" : "warn"}
          />
          <Stat
            label="Trail"
            value={`SL = price ∓ ${lvl.trail_atr_mult.toFixed(1)}×ATR`}
          />
          <Stat
            label="Confirmed"
            value={`${selected.confirmed_candles}/2 candles`}
            highlight={selected.entry_allowed ? "long" : "warn"}
          />
        </div>
      ) : (
        <div className="rounded bg-slate-800/60 p-3 text-xs text-muted">
          {selected.flags.includes("MIN_RR_NOT_MET")
            ? "Reward-to-risk below 1:1.5 — trade rejected."
            : `No trade levels — direction is ${selected.direction.replace("_", " ")}.`}
        </div>
      )}

      {ror && (
        <div className="mt-4 border-t border-border pt-3">
          <div className="mb-1 text-[10px] uppercase tracking-wide text-muted">
            Risk of Ruin
          </div>
          <div className="flex items-baseline justify-between">
            <span
              className={`font-mono text-lg ${
                ror.status === "SAFE"
                  ? "text-long"
                  : ror.status === "WARNING"
                    ? "text-amber-400"
                    : "text-short"
              }`}
            >
              {ror.ror_pct.toFixed(2)}%
            </span>
            <span className="text-xs text-muted">
              {ror.status} · Edge {ror.edge >= 0 ? "+" : ""}
              {ror.edge.toFixed(3)} R
            </span>
          </div>
          <div className="mt-1 text-[10px] leading-relaxed text-muted">
            W={ror.win_rate.toFixed(2)} · A={ror.avg_win_r.toFixed(2)} · L=
            {ror.avg_loss_r.toFixed(2)} · f={(ror.risk_per_trade * 100).toFixed(1)}%
          </div>
          <div className="mt-1 text-[10px] italic text-muted">{ror.note}</div>
        </div>
      )}

      {selected.flags.length > 0 && (
        <div className="mt-4 border-t border-border pt-3">
          <div className="mb-1 text-[10px] uppercase tracking-wide text-muted">
            Flags ({selected.flags.length})
          </div>
          <div className="flex flex-wrap gap-1">
            {selected.flags.map((f) => (
              <span
                key={f}
                className="rounded bg-amber-500/15 px-1.5 py-0.5 font-mono text-[10px] text-amber-300"
              >
                {f}
              </span>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
