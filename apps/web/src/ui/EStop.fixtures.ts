import type { EStopProps } from "./EStop";
import { type Fixtures, noop } from "./fixtures";

export const estopFixtures: Fixtures<EStopProps> = {
  default: { active: false, canClear: true, onStop: noop, onClear: noop },
  latched: { active: true, canClear: true, onStop: noop, onClear: noop },
  error: { active: true, canClear: false, onStop: noop, onClear: noop },
  hostile: { active: true, canClear: false, onStop: noop, onClear: noop },
};
