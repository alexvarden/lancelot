import { useMemo, useState } from "preact/hooks";
import type { EventCode, Telemetry } from "../gen/protocol";
import type { Robot, RobotView } from "./model";

/**
 * A pretend robot for the prototype and the gallery: starts in a scenario's state and reacts to
 * clicks the way the real one would (lease, e-stop, joints). It shows the track speeds the robot
 * would choose, but the real mixing lives on the robot (plan 0005, `move`).
 */
export function useMockRobot(initial: RobotView): Robot {
  const [view, setView] = useState<RobotView>(initial);

  const actions = useMemo(() => {
    const log = (code: EventCode) =>
      setView((v) => ({ ...v, events: [...v.events, { atMs: Date.now() % 100000, code, detail: "" }] }));
    const patch = (change: Partial<Telemetry>) =>
      setView((v) => (v.telemetry ? { ...v, telemetry: { ...v.telemetry, ...change } } : v));
    return {
      acquire: () => {
        patch({ lease: "you" });
        log("lease_granted");
      },
      release: () => {
        patch({ lease: "none", drive: { left: 0, right: 0 } });
        log("lease_released");
      },
      move: (forward: number, turn: number) => {
        const left = Math.max(-1, Math.min(1, forward + turn)) * 0.6;
        const right = Math.max(-1, Math.min(1, forward - turn)) * 0.6;
        setView((v) => {
          if (!v.telemetry || v.telemetry.estop || v.telemetry.lease !== "you") return v;
          return { ...v, telemetry: { ...v.telemetry, drive: { left, right } } };
        });
      },
      joint: (name: string, deg: number) =>
        setView((v) =>
          v.telemetry ? { ...v, telemetry: { ...v.telemetry, joints: { ...v.telemetry.joints, [name]: deg } } } : v,
        ),
      estop: () => {
        patch({ estop: true, drive: { left: 0, right: 0 } });
        log("estop_set");
      },
      clearEstop: () => {
        patch({ estop: false });
        log("estop_cleared");
      },
    };
  }, []);

  return { view, actions };
}
