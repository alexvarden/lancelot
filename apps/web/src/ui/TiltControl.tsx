import type { JointInventory } from "../gen/protocol";

export interface TiltControlProps {
  joint: JointInventory;
  /** The joint's current servo angle from telemetry. */
  servoDeg: number | undefined;
  disabled: boolean;
  onChange(servoDeg: number): void;
}

/**
 * A vertical slider where up is always up. For an inverted joint the slider position and the
 * servo angle run opposite ways (the inventory says which).
 */
export function TiltControl({ joint, servoDeg, disabled, onChange }: TiltControlProps) {
  const flip = (deg: number) => (joint.inverted ? joint.min_deg + joint.max_deg - deg : deg);
  const position = flip(servoDeg ?? joint.centre_deg);
  const label = joint.name.replace(/_/g, " ");
  return (
    <div class="tilt">
      <input
        class="tilt-slider"
        type="range"
        aria-label={label}
        min={joint.min_deg}
        max={joint.max_deg}
        value={position}
        disabled={disabled}
        onInput={(e) => onChange(flip(Number((e.currentTarget as HTMLInputElement).value)))}
      />
      <span class="tilt-label">{label}</span>
      <span class="readout">{Math.round(servoDeg ?? joint.centre_deg)}°</span>
    </div>
  );
}
