import { useSignalStore } from "../store/signalStore";
import type { Direction } from "../types";

function Field({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-b border-border/40 py-1 text-xs last:border-b-0">
      <span className="text-muted">{label}</span>
      <span className="font-mono text-slate-200">
        {value}
        {hint && <span className="ml-1 text-[10px] text-slate-500">{hint}</span>}
      </span>
    </div>
  );
}

function Panel({
  title,
  children,
}: {
  title: string;
  children: React.ReactNode;
}) {
  return (
    <div className="rounded border border-border bg-panel p-3">
      <h4 className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-muted">
        {title}
      </h4>
      <div>{children}</div>
    </div>
  );
}

const dirChip = (d: Direction) => {
  if (d === "LONG") return <span className="text-long">LONG</span>;
  if (d === "SHORT") return <span className="text-short">SHORT</span>;
  return <span className="text-muted">—</span>;
};

export function SubScoreDetails() {
  const selected = useSignalStore((s) => s.getSelected());
  if (!selected) return null;

  const cd = selected.correlation_detail;
  const rd = selected.regime_detail;
  const dd = selected.derivatives_detail;
  const md = selected.momentum_detail;
  const mt = selected.mtf_detail;

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
      {/* Correlation */}
      <Panel title="Correlation (Section 04/05)">
        {cd ? (
          <>
            <Field label="ρ (Spearman)" value={cd.rho.toFixed(3)} />
            <Field label="Stability" value={cd.stability.toFixed(2)} hint="0-1" />
            <Field label="Lag" value={`${cd.lag} candles`} />
            <Field
              label="Breakdown"
              value={cd.is_breakdown ? "YES" : "no"}
            />
          </>
        ) : (
          <div className="text-xs text-muted">No data.</div>
        )}
      </Panel>

      {/* Regime */}
      <Panel title="Regime (Section 06)">
        {rd ? (
          <>
            <Field label="ADX(14)" value={rd.adx.toFixed(1)} />
            <Field label="BB Width" value={rd.bb_width.toFixed(4)} />
            <Field label="Z-Volume" value={rd.z_volume.toFixed(2)} />
            <Field
              label="Conviction"
              value={`${rd.conviction_pct.toFixed(0)}%`}
            />
          </>
        ) : (
          <div className="text-xs text-muted">No data.</div>
        )}
      </Panel>

      {/* Derivatives */}
      <Panel title="Derivatives (Section 08)">
        {dd ? (
          <>
            <Field
              label="Funding"
              value={`${(dd.funding_rate * 100).toFixed(4)}%`}
              hint={`s ${dd.funding_score.toFixed(0)}`}
            />
            <Field
              label="OI Δ"
              value={`${(dd.oi_change * 100).toFixed(2)}%`}
              hint={`s ${dd.oi_score.toFixed(0)}`}
            />
            <Field
              label="L/S Ratio"
              value={dd.long_short_ratio.toFixed(2)}
              hint={`s ${dd.ls_score.toFixed(0)}`}
            />
            <Field
              label="Liq Spike"
              value={`${dd.liq_spike.toFixed(2)}×`}
              hint={`s ${dd.liq_score.toFixed(0)}`}
            />
          </>
        ) : (
          <div className="text-xs text-muted">No data.</div>
        )}
      </Panel>

      {/* Momentum */}
      <Panel title="Momentum (Section 09)">
        {md ? (
          <>
            <Field label="RSI(14)" value={md.rsi.toFixed(1)} />
            <Field label="MACD Hist" value={md.macd_hist.toFixed(4)} />
            <Field
              label="VWAP diff"
              value={`${md.vwap_diff_pct.toFixed(3)}%`}
            />
            <Field label="OBV slope" value={md.obv_slope.toFixed(4)} />
          </>
        ) : (
          <div className="text-xs text-muted">No data.</div>
        )}
      </Panel>

      {/* MTF */}
      <Panel title="MTF Confluence (Section 10)">
        {mt ? (
          <>
            <Field
              label="Primary 5m"
              value={mt.primary_score.toFixed(1)}
            />
            <div className="flex items-center justify-between border-b border-border/40 py-1 text-xs">
              <span className="text-muted">15m direction</span>
              <span className="font-mono">{dirChip(mt.tf_15m_dir)}</span>
            </div>
            <div className="flex items-center justify-between border-b border-border/40 py-1 text-xs">
              <span className="text-muted">1h direction</span>
              <span className="font-mono">{dirChip(mt.tf_1h_dir)}</span>
            </div>
            <Field
              label="Agreement"
              value={`${mt.agreement_count}/2`}
            />
          </>
        ) : (
          <div className="text-xs text-muted">No data.</div>
        )}
      </Panel>
    </div>
  );
}
