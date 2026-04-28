import { ScoreBreakdown } from "./ScoreBreakdown";
import { RiskPanel } from "./RiskPanel";
import { SubScoreDetails } from "./SubScoreDetails";
import { useSignalStore } from "../store/signalStore";

export function SignalDetail() {
  const selected = useSignalStore((s) => s.getSelected());
  const scan = useSignalStore((s) => s.scan);

  if (!selected) {
    return (
      <div className="flex h-full items-center justify-center p-6 text-center text-sm text-muted">
        {scan && scan.coins.length === 0
          ? "No coin scored — see the top bar for the reason."
          : "Select a coin from the scan list."}
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col gap-3 overflow-y-auto p-3">
      <ScoreBreakdown />
      <SubScoreDetails />
      <RiskPanel />
    </div>
  );
}
