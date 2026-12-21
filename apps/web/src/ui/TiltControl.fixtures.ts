import { inventory } from "../fixtures/scenarios";
import { type Fixtures, noop } from "./fixtures";
import type { TiltControlProps } from "./TiltControl";

const tilt = inventory.joints[0] ?? { name: "camera_tilt", min_deg: 5, max_deg: 80, centre_deg: 40, inverted: true };

export const tiltFixtures: Fixtures<TiltControlProps> = {
  default: { joint: tilt, servoDeg: 40, disabled: false, onChange: noop },
  normal: { joint: { ...tilt, inverted: false }, servoDeg: 70, disabled: false, onChange: noop },
  loading: { joint: tilt, servoDeg: undefined, disabled: true, onChange: noop },
  hostile: {
    joint: { name: "camera_pan_experimental_bracket_left", min_deg: 0, max_deg: 180, centre_deg: 90, inverted: false },
    servoDeg: 180,
    disabled: true,
    onChange: noop,
  },
};
