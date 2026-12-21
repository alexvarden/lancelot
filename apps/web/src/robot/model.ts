import type { EventCode, Inventory, Telemetry } from "../gen/protocol";

export type LinkState = "connecting" | "open" | "closed";
export type VideoState = "connecting" | "playing" | "lost" | "none";

export interface LoggedEvent {
  atMs: number;
  code: EventCode;
  detail: string;
}

/** Everything the control screen shows. Comes from the live robot or a mock scenario. */
export interface RobotView {
  link: LinkState;
  video: VideoState;
  stream: MediaStream | null;
  inventory: Inventory | null;
  telemetry: Telemetry | null;
  events: LoggedEvent[];
}

/** Everything the control screen can ask the robot to do. */
export interface RobotActions {
  acquire(): void;
  release(): void;
  /** Forward and turn in -1..1. The robot mixes them into track speeds (plan 0005). */
  move(forward: number, turn: number): void;
  joint(name: string, deg: number): void;
  estop(): void;
  clearEstop(): void;
}

export interface Robot {
  view: RobotView;
  actions: RobotActions;
}
