import type { Telemetry } from "../gen/protocol";

export interface DistanceReadoutProps {
  telemetry: Telemetry | null;
  /** The robot's stop distance in metres (0: the stop is off). */
  stopM: number;
}

const CLOSE_M = 0.4;

/** Distance ahead, large: calm when clear, amber when close, red when the stop is holding. */
export function DistanceReadout({ telemetry, stopM }: DistanceReadoutProps) {
  const metres = telemetry?.range?.distance_m ?? null;
  const blocked = telemetry?.obstacle != null;
  const tone = blocked ? "danger" : metres != null && metres < CLOSE_M ? "warn" : "ok";
  const label = telemetry?.obstacle === "no_reading" ? "no reading" : metres == null ? "–" : `${Math.round(metres * 100)} cm`;
  return (
    <div class={`distance tone-${tone}`} role="status" aria-label={`Distance ahead ${label}`}>
      <span class="distance-value readout">{label}</span>
      <span class="distance-caption">{blocked ? "forward blocked" : stopM > 0 ? "ahead" : "ahead · stop off"}</span>
    </div>
  );
}
