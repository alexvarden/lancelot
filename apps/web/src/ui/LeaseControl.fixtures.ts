import { type Fixtures, noop } from "./fixtures";
import type { LeaseControlProps } from "./LeaseControl";

export const leaseFixtures: Fixtures<LeaseControlProps> = {
  default: { lease: "none", disabled: false, onAcquire: noop, onRelease: noop },
  driving: { lease: "you", disabled: false, onAcquire: noop, onRelease: noop },
  loading: { lease: undefined, disabled: true, onAcquire: noop, onRelease: noop },
  hostile: { lease: "other", disabled: false, onAcquire: noop, onRelease: noop },
};
