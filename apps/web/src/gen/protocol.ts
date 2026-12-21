/* Generated from packages/protocol by `make gen`. Do not edit. */

export type ClientMessage = Acquire | Release | Drive | Move | MoveJoint | EStop | ClearEStop | Ping;
export type Type = "acquire";
export type Type1 = "release";
export type Left = number;
export type Right = number;
export type Type2 = "drive";
export type Forward = number;
export type Turn = number;
export type Type3 = "move";
export type Deg = number;
export type Name = string;
export type Type4 = "joint";
export type Type5 = "estop";
export type Type6 = "clear_estop";
export type Id = number;
export type Type7 = "ping";
export type Group = string;
export type Unit = string;
export type Values = (number | null)[];
export type Code = string;
export type Detail = string;
export type T = number;
export type Events = HistoryEvent[];
export type Seq = number;
export type T1 = number[];
export type DeadmanSeconds = number;
export type MaxSpeed = number;
export type CentreDeg = number;
export type Inverted = boolean;
export type MaxDeg = number;
export type MinDeg = number;
export type Name1 = string;
export type Joints = JointInventory[];
export type Name2 = string;
export type Line = boolean;
export type ObstacleStopM = number;
export type Range = boolean;
export type Path = string;
export type RtspPort = number;
export type WhepPort = number;
export type ServerMessage = Telemetry | Event | Pong;
export type CpuTempC = number | null;
export type Left1 = number;
export type Right1 = number;
export type Estop = boolean;
/**
 * Who holds the control lease, from the receiving client's point of view.
 */
export type LeaseHolder = "none" | "you" | "other";
export type Left2 = boolean;
export type Middle = boolean;
export type Right2 = boolean;
export type ObstacleReason = "near" | "no_reading";
export type ThrottledNow = boolean;
export type ThrottledSinceBoot = boolean;
export type UnderVoltageNow = boolean;
export type UnderVoltageSinceBoot = boolean;
export type DistanceM = number | null;
export type Seq1 = number;
export type Type8 = "telemetry";
export type BitrateKbps = number;
export type Viewers = number;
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
  | "bad_message"
  | "obstacle_stop"
  | "obstacle_clear";
export type Detail1 = string;
export type Type9 = "event";
export type Id1 = number;
export type Type10 = "pong";
export type DurationSeconds = number;
export type Id2 = string;
export type SizeBytes = number;
export type StartedAt = number;
export type Sessions = SessionSummary[];

/**
 * Not sent on the wire: a single root so one schema file carries every shared type.
 *
 * Exported in serialization mode so fields with defaults (like `type`) are required in the
 * generated TypeScript, which lets the UI narrow unions on `type`.
 */
export interface Protocol {
  client_message: ClientMessage;
  history: HistoryResponse;
  inventory: Inventory;
  server_message: ServerMessage;
  sessions: Sessions;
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
 * Forward (+) / back (-) and turn right (+) / left (-), each -1..1.
 *
 * The robot mixes these into track speeds with its own caps (plan 0005), so a joystick and a
 * script send the same simple command. Expires after the deadman time unless repeated.
 */
export interface Move {
  forward: Forward;
  turn: Turn;
  type: Type3;
}
/**
 * Set a joint's target angle. The robot clamps it and slews towards it.
 */
export interface MoveJoint {
  deg: Deg;
  name: Name;
  type: Type4;
}
/**
 * Stop everything and latch. Any client may send it, lease or not.
 */
export interface EStop {
  type: Type5;
}
/**
 * Clear a latched e-stop. Only the lease holder, or anyone when no one holds it.
 */
export interface ClearEStop {
  type: Type6;
}
/**
 * Answered at once with a `pong` carrying the same id: the client times the round trip.
 */
export interface Ping {
  id: Id;
  type: Type7;
}
/**
 * Column-oriented: `t` (unix seconds) and one value list per channel, aligned with `t`.
 *
 * `seq` is the last sample's sequence number: pass it back as `since` to get only newer samples.
 */
export interface HistoryResponse {
  channels: Channels;
  events: Events;
  seq: Seq;
  t: T1;
}
export interface Channels {
  [k: string]: Channel;
}
/**
 * One named numeric series. `group` decides which chart it is drawn on.
 */
export interface Channel {
  group: Group;
  unit: Unit;
  values: Values;
}
export interface HistoryEvent {
  code: Code;
  detail: Detail;
  t: T;
}
/**
 * Everything fitted to the robot, as `GET /api/inventory` returns it.
 */
export interface Inventory {
  deadman_seconds: DeadmanSeconds;
  drive: DriveInventory | null;
  joints: Joints;
  name: Name2;
  sensors: SensorsInventory;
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
 * Which sensors are fitted, and the obstacle stop distance (0 means off).
 */
export interface SensorsInventory {
  line: Line;
  obstacle_stop_m: ObstacleStopM;
  range: Range;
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
  line: LineReading | null;
  obstacle: ObstacleReason | null;
  power: PowerStatus | null;
  range: RangeReading | null;
  seq: Seq1;
  type: Type8;
  video: VideoStats | null;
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
 * True where that sensor is over a line.
 */
export interface LineReading {
  left: Left2;
  middle: Middle;
  right: Right2;
}
/**
 * The Pi's own power flags, the only power reading this robot has.
 *
 * The green HAT can't measure the batteries, but it feeds the Pi from them, so a sagging or flat
 * battery shows up here as under-voltage.
 */
export interface PowerStatus {
  throttled_now: ThrottledNow;
  throttled_since_boot: ThrottledSinceBoot;
  under_voltage_now: UnderVoltageNow;
  under_voltage_since_boot: UnderVoltageSinceBoot;
}
/**
 * Distance ahead (median of recent readings, for display); None when there's no reading.
 */
export interface RangeReading {
  distance_m: DistanceM;
}
/**
 * The video service as the robot sees it (from mediamtx).
 */
export interface VideoStats {
  bitrate_kbps: BitrateKbps;
  viewers: Viewers;
}
/**
 * A reply to one command, or a state change worth showing.
 */
export interface Event {
  code: EventCode;
  detail: Detail1;
  type: Type9;
}
export interface Pong {
  id: Id1;
  type: Type10;
}
export interface SessionSummary {
  duration_seconds: DurationSeconds;
  id: Id2;
  size_bytes: SizeBytes;
  started_at: StartedAt;
}
