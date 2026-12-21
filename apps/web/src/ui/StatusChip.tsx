import type { RobotView } from "../robot/model";
import { linkStatus, powerStatus } from "./status";

export interface StatusChipProps {
  view: RobotView;
  onOpen(): void;
}

/** Drive mode's corner chip: link and power at a glance; tap for the full status sheet. */
export function StatusChip({ view, onOpen }: StatusChipProps) {
  const link = linkStatus(view.link);
  const power = powerStatus(view.telemetry?.power);
  return (
    <button class="chip" onClick={onOpen} aria-label={`${link.text}. ${power.text}. Show status`}>
      <span class={`dot tone-${link.tone}`} />
      <span class={`tone-${power.tone}`}>{power.tone === "ok" ? "OK" : power.text}</span>
    </button>
  );
}
