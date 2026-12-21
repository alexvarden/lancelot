export interface EStopProps {
  active: boolean;
  canClear: boolean;
  onStop(): void;
  onClear(): void;
}

/** Always visible, one tap to stop. Clearing is a separate, deliberate button. */
export function EStop({ active, canClear, onStop, onClear }: EStopProps) {
  if (active) {
    return (
      <div class="estop-latched" role="status">
        <span class="estop-label">Stopped</span>
        <button class="btn" disabled={!canClear} onClick={onClear}>
          Clear stop
        </button>
      </div>
    );
  }
  return (
    <button class="estop" onClick={onStop} aria-keyshortcuts="Space">
      Stop
    </button>
  );
}
