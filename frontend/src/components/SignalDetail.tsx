import { ScoreBreakdown } from "./ScoreBreakdown";
import { RiskPanel } from "./RiskPanel";
import { PriceChart } from "./PriceChart";
import { useSignalStore } from "../store/signalStore";

export function SignalDetail() {
  const selected = useSignalStore((s) => s.getSelected());

  return (
    <div className="flex h-full flex-col gap-3 overflow-y-auto p-3">
      {selected ? (
        <>
          <PriceChart />
          <ScoreBreakdown />
          <RiskPanel />
        </>
      ) : (
        <div className="flex flex-1 items-center justify-center text-sm text-muted">
          Select a coin from the scan list.
        </div>
      )}
    </div>
  );
}
