/**
 * Named robot states for the prototype and the gallery. Typed against the generated protocol, so a
 * protocol change that breaks them fails the build.
 */
import type { Inventory, PowerStatus, Telemetry } from "../gen/protocol";
import type { RobotView } from "../robot/model";

export const inventory: Inventory = {
  name: "lancelot",
  drive: { max_speed: 0.6 },
  joints: [{ name: "camera_tilt", min_deg: 5, max_deg: 80, centre_deg: 40, inverted: true }],
  video: { path: "cam", whep_port: 8889, rtsp_port: 8554 },
  deadman_seconds: 0.3,
  sensors: { range: true, line: true, obstacle_stop_m: 0.15 },
};

const powerOk: PowerStatus = {
  under_voltage_now: false,
  throttled_now: false,
  under_voltage_since_boot: false,
  throttled_since_boot: false,
};

const telemetry: Telemetry = {
  type: "telemetry",
  seq: 1042,
  lease: "you",
  estop: false,
  drive: { left: 0, right: 0 },
  joints: { camera_tilt: 40 },
  cpu_temp_c: 57.4,
  power: powerOk,
  video: { bitrate_kbps: 2010, viewers: 1 },
  range: { distance_m: 0.84 },
  line: { left: false, middle: false, right: false },
  obstacle: null,
};

const base: RobotView = {
  link: "open",
  video: "playing",
  stream: null,
  inventory,
  telemetry,
  events: [{ atMs: 0, code: "lease_granted", detail: "" }],
};

export interface Scenario {
  id: string;
  title: string;
  note: string;
  view: RobotView;
}

export const scenarios: Scenario[] = [
  {
    id: "in-control",
    title: "In control",
    note: "You hold the lease; everything works.",
    view: base,
  },
  {
    id: "no-control",
    title: "Not in control",
    note: "Connected, nobody driving. Take control to drive.",
    view: { ...base, telemetry: { ...telemetry, lease: "none" }, events: [] },
  },
  {
    id: "someone-else",
    title: "Someone else driving",
    note: "Another browser or script holds the lease: watch only.",
    view: { ...base, telemetry: { ...telemetry, lease: "other" } },
  },
  {
    id: "estopped",
    title: "E-stopped",
    note: "Latched stop. Driving refused until cleared.",
    view: {
      ...base,
      telemetry: { ...telemetry, estop: true },
      events: [...base.events, { atMs: 4200, code: "estop_set", detail: "" }],
    },
  },
  {
    id: "link-lost",
    title: "Link lost",
    note: "WebSocket closed: the robot has stopped itself (deadman). Reconnecting.",
    view: { ...base, link: "closed", video: "lost" },
  },
  {
    id: "video-lost",
    title: "Video lost",
    note: "Control works, video reconnecting.",
    view: { ...base, video: "lost" },
  },
  {
    id: "power-low",
    title: "Power low now",
    note: "Pi reports under-voltage right now: batteries flat or sagging.",
    view: {
      ...base,
      telemetry: {
        ...telemetry,
        power: { ...powerOk, under_voltage_now: true, under_voltage_since_boot: true },
      },
    },
  },
  {
    id: "power-dipped",
    title: "Power dipped since boot",
    note: "Fine now, but it dipped low earlier.",
    view: {
      ...base,
      telemetry: { ...telemetry, power: { ...powerOk, under_voltage_since_boot: true, throttled_since_boot: true } },
    },
  },
  {
    id: "obstacle-near",
    title: "Obstacle ahead",
    note: "Something 12 cm ahead: forward blocked, reverse and turning still work.",
    view: {
      ...base,
      telemetry: { ...telemetry, range: { distance_m: 0.12 }, obstacle: "near" },
      events: [...base.events, { atMs: 5100, code: "obstacle_stop", detail: "" }],
    },
  },
  {
    id: "close",
    title: "Getting close",
    note: "32 cm ahead: amber, not yet blocking.",
    view: { ...base, telemetry: { ...telemetry, range: { distance_m: 0.32 } } },
  },
  {
    id: "no-reading",
    title: "No distance reading",
    note: "Ultrasonic silent for a second: forward blocked until it reads again.",
    view: { ...base, telemetry: { ...telemetry, range: { distance_m: null }, obstacle: "no_reading" } },
  },
  {
    id: "loading",
    title: "Connecting",
    note: "First load: nothing known yet.",
    view: { link: "connecting", video: "connecting", stream: null, inventory: null, telemetry: null, events: [] },
  },
  {
    id: "nothing-fitted",
    title: "Nothing fitted",
    note: "robot.toml lists no drive, servos or camera: no controls to show.",
    view: {
      ...base,
      video: "none",
      inventory: { ...inventory, drive: null, joints: [], video: null },
      telemetry: { ...telemetry, drive: null, joints: {} },
    },
  },
  {
    id: "hostile",
    title: "Hostile: long names, many events",
    note: "Longest realistic name, a second joint, and a full event log.",
    view: {
      ...base,
      inventory: {
        ...inventory,
        name: "lancelot-workshop-prototype-with-a-very-long-name",
        joints: [...inventory.joints, { name: "camera_pan_experimental_bracket", min_deg: 0, max_deg: 180, centre_deg: 90, inverted: false }],
      },
      telemetry: { ...telemetry, cpu_temp_c: 79.96, joints: { camera_tilt: 5, camera_pan_experimental_bracket: 180 } },
      events: Array.from({ length: 40 }, (_, i) => ({
        atMs: i * 750,
        code: i % 3 === 0 ? "not_lease_holder" : i % 3 === 1 ? "lease_granted" : "estop_cleared",
        detail: i % 5 === 0 ? "another client holds the lease and has done for quite some time now" : "",
      })),
    },
  },
];
