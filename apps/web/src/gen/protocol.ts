/* Generated from packages/protocol by `make gen`. Do not edit. */

export type ClientMessage = Acquire | Release | Drive | MoveJoint | EStop | ClearEStop;
export type Type = "acquire";
export type Type1 = "release";
export type Left = number;
export type Right = number;
export type Type2 = "drive";
export type Deg = number;
export type Name = string;
export type Type3 = "joint";
export type Type4 = "estop";
export type Type5 = "clear_estop";
export type DeadmanSeconds = number;
export type MaxSpeed = number;
export type CentreDeg = number;
export type Inverted = boolean;
export type MaxDeg = number;
export type MinDeg = number;
export type Name1 = string;
export type Joints = JointInventory[];
export type Name2 = string;
export type Path = string;
export type RtspPort = number;
export type WhepPort = number;
export type ServerMessage = Telemetry | Event;
export type CpuTempC = number | null;
export type Left1 = number;
export type Right1 = number;
export type Estop = boolean;
/**
 * Who holds the control lease, from the receiving client's point of view.
 */
export type LeaseHolder = "none" | "you" | "other";
export type Seq = number;
export type Type6 = "telemetry";
/**
 * Why a command was accepted or refused, or what changed.
 */
export type EventCode =
  | "lease_granted"
  | "lease_refused"
  | "lease_released"
  | "not_lease_holder"
  | "estop_active"
  | "estop_set"
  | "estop_cleared"
  | "unknown_joint"
  | "not_fitted"
  | "bad_message";
export type Detail = string;
export type Type7 = "event";

/**
 * Not sent on the wire: a single root so one schema file carries every shared type.
 *
 * Exported in serialization mode so fields with defaults (like `type`) are required in the
 * generated TypeScript, which lets the UI narrow unions on `type`.
 */
export interface Protocol {
  client_message: ClientMessage;
  inventory: Inventory;
  server_message: ServerMessage;
  [k: string]: unknown;
}
/**
 * Ask for the control lease. Only the lease holder may move the robot.
 */
export interface Acquire {
  type: Type;
}
/**
 * Give up the control lease; the robot stops.
 */
export interface Release {
  type: Type1;
}
/**
 * Track speeds, -1..1. Expires after the deadman time unless repeated.
 */
export interface Drive {
  left: Left;
  right: Right;
  type: Type2;
}
/**
 * Set a joint's target angle. The robot clamps it and slews towards it.
 */
export interface MoveJoint {
  deg: Deg;
  name: Name;
  type: Type3;
}
/**
 * Stop everything and latch. Any client may send it, lease or not.
 */
export interface EStop {
  type: Type4;
}
/**
 * Clear a latched e-stop. Only the lease holder, or anyone when no one holds it.
 */
export interface ClearEStop {
  type: Type5;
}
/**
 * Everything fitted to the robot, as `GET /api/inventory` returns it.
 */
export interface Inventory {
  deadman_seconds: DeadmanSeconds;
  drive: DriveInventory | null;
  joints: Joints;
  name: Name2;
  video: VideoInventory | null;
}
/**
 * The drive is fitted; speeds sent are scaled by `max_speed`.
 */
export interface DriveInventory {
  max_speed: MaxSpeed;
}
/**
 * A fitted joint and the range a client may ask for.
 */
export interface JointInventory {
  centre_deg: CentreDeg;
  inverted: Inverted;
  max_deg: MaxDeg;
  min_deg: MinDeg;
  name: Name1;
}
/**
 * Ports, not URLs: the client joins them to whatever host it reached the robot on.
 */
export interface VideoInventory {
  path: Path;
  rtsp_port: RtspPort;
  whep_port: WhepPort;
}
/**
 * Robot state, sent to every client at `telemetry_hz`.
 */
export interface Telemetry {
  cpu_temp_c: CpuTempC;
  drive: TrackSpeeds | null;
  estop: Estop;
  joints: Joints1;
  lease: LeaseHolder;
  seq: Seq;
  type: Type6;
}
/**
 * Speed of each track, -1..1, after the speed cap.
 */
export interface TrackSpeeds {
  left: Left1;
  right: Right1;
}
export interface Joints1 {
  [k: string]: number;
}
/**
 * A reply to one command, or a state change worth showing.
 */
export interface Event {
  code: EventCode;
  detail: Detail;
  type: Type7;
}
