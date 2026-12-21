import type { RobotView } from "../robot/model";
import { leaseStatus, linkStatus, powerStatus, temperature } from "./status";

export interface StatusStripProps {
  view: RobotView;
  onOpen(): void;
}

/** One line of the essentials on a phone; tap for the full panel. */
export function StatusStrip({ view, onOpen }: StatusStripProps) {
  const link = linkStatus(view.link);
  const power = powerStatus(view.telemetry?.power);
  const lease = leaseStatus(view.telemetry);
  if (view.link !== "open") {
    return (
      <button class="strip" onClick={onOpen} aria-label="Show robot status">
        <span class={`dot tone-${link.tone}`} />
        <span class={`tone-${link.tone}`}>{link.text}</span>
        <span class="strip-more" aria-hidden="true">
          ▴
        </span>
      </button>
    );
  }
  return (
    <button class="strip" onClick={onOpen} aria-label="Show robot status">
      <span class={`dot tone-${link.tone}`} aria-label={link.text} />
      <span class={`tone-${power.tone}`}>{power.text}</span>
      <span class="readout">{temperature(view.telemetry)}</span>
      <span class={`tone-${lease.tone} strip-lease`}>{lease.text}</span>
      <span class="strip-more" aria-hidden="true">
        ▴
      </span>
    </button>
  );
}
