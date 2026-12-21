import { type Fixtures, noop } from "./fixtures";
import type { JoystickProps } from "./Joystick";

export const joystickFixtures: Fixtures<JoystickProps> = {
  default: { disabled: false, onChange: noop },
  disabled: { disabled: true, onChange: noop },
  hostile: { disabled: true, onChange: noop },
};
