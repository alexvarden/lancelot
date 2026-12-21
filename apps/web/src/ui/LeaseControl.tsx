import type { LeaseHolder } from "../gen/protocol";

export interface LeaseControlProps {
  lease: LeaseHolder | undefined;
  disabled: boolean;
  onAcquire(): void;
  onRelease(): void;
}

/** Take or give back control. Explains why controls are off when someone else is driving. */
export function LeaseControl({ lease, disabled, onAcquire, onRelease }: LeaseControlProps) {
  if (lease === "you") {
    return (
      <button class="btn btn-quiet" disabled={disabled} onClick={onRelease}>
        Release control
      </button>
    );
  }
  if (lease === "other") {
    return <p class="lease-note">Someone else is driving. You're watching.</p>;
  }
  return (
    <button class="btn btn-signal" disabled={disabled} onClick={onAcquire}>
      Take control
    </button>
  );
}
