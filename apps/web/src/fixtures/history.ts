/**
 * A synthetic two-minute drive for the history prototype, from a fixed seed so screenshots are
 * stable. Replaced by a real recorded drive once the batteries are charged (plan 0009 log).
 */
import type { Channel, History, HistoryEvent } from "../history/model";

const START = Date.UTC(2026, 11, 21, 12, 0, 0) / 1000;
const HZ = 10;
const SECONDS = 120;

/** mulberry32: small, seeded, deterministic. */
function random(seed: number): () => number {
  let a = seed;
  return () => {
    a = (a + 0x6d2b79f5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** What the driver was doing at each second: [from, to, forward, turn]. */
const SCRIPT: [number, number, number, number][] = [
  [12, 27, 1, 0],
  [27, 32, 0, 1],
  [32, 44, 1, 0],
  [44, 52, 0.8, -0.6],
  [52, 60, 1, 0],
  [70, 78, -1, 0],
  [80, 86, 0, -1],
  [90, 104, 0.6, 0.2],
];

function mix(forward: number, turn: number): [number, number] {
  const left = forward + turn;
  const right = forward - turn;
  const largest = Math.max(Math.abs(left), Math.abs(right), 1);
  const effort = Math.abs(forward) + Math.abs(turn);
  const cap = 0.6 + 0.4 * (effort ? Math.abs(turn) / effort : 0);
  return [(left / largest) * cap, (right / largest) * cap];
}

function channel(unit: string, group: string): Channel {
  return { unit, group, values: [] };
}

export function syntheticDrive(seed = 7): History {
  const rand = random(seed);
  const t: number[] = [];
  const c = {
    "drive.left": channel("speed", "tracks"),
    "drive.right": channel("speed", "tracks"),
    "joint.camera_tilt": channel("°", "joints"),
    "range.distance_m": channel("m", "range"),
    "line.left": channel("flag", "line"),
    "line.middle": channel("flag", "line"),
    "line.right": channel("flag", "line"),
    obstacle: channel("flag", "control"),
    cpu_temp_c: channel("°C", "system"),
    "power.under_voltage_now": channel("flag", "power"),
    "power.throttled_now": channel("flag", "power"),
    "link.rtt_ms": channel("ms", "link"),
    "video.fps": channel("fps", "video"),
    "video.bitrate_kbps": channel("kbit/s", "video"),
  };
  let temp = 55.2;
  for (let i = 0; i < SECONDS * HZ; i++) {
    const s = i / HZ;
    t.push(START + s);
    const step = SCRIPT.find(([from, to]) => s >= from && s < to);
    const stopped = s >= 60 && s < 66;
    const [left, right] = step && !stopped ? mix(step[2], step[3]) : [0, 0];
    c["drive.left"].values.push(+left.toFixed(3));
    c["drive.right"].values.push(+right.toFixed(3));
    // Driving towards a box: distance falls while moving forward, the stop holds at 60 s.
    const ahead = s < 12 ? 1.4 : s < 60 ? Math.max(0.12, 1.4 - (s - 12) * 0.027) : s < 78 ? 0.12 + (s - 66) * 0.05 : 0.9;
    // The robot reports the median distance, so dropouts don't reach the history.
    c["range.distance_m"].values.push(+(Math.max(0.12, ahead) + (rand() - 0.5) * 0.01).toFixed(3));
    c.obstacle.values.push(s >= 58 && s < 67 ? 1 : 0);
    c["line.left"].values.push(s >= 90 && s < 96 ? 1 : 0);
    c["line.middle"].values.push(s >= 94 && s < 100 ? 1 : 0);
    c["line.right"].values.push(s >= 98 && s < 104 ? 1 : 0);
    const tilt = s < 20 ? 40 : s < 35 ? 40 - (s - 20) * 1.5 : s < 95 ? 17.5 : 17.5 + (s - 95) * 2;
    c["joint.camera_tilt"].values.push(+Math.min(80, tilt).toFixed(1));
    temp += (step ? 0.012 : -0.004) + (rand() - 0.5) * 0.04;
    c.cpu_temp_c.values.push(+temp.toFixed(2));
    const sagging = (s >= 28 && s < 30) || (s >= 81 && s < 82.5);
    c["power.under_voltage_now"].values.push(sagging ? 1 : 0);
    c["power.throttled_now"].values.push(sagging && s >= 28.5 ? 1 : 0);
    const spike = rand() < 0.01 ? 60 + rand() * 120 : 0;
    c["link.rtt_ms"].values.push(+(14 + rand() * 8 + spike).toFixed(1));
    c["video.fps"].values.push(+(29.5 + rand() - (spike ? 6 : 0)).toFixed(1));
    c["video.bitrate_kbps"].values.push(Math.round(1850 + rand() * 300 + (step ? 250 : 0)));
  }
  const events: HistoryEvent[] = [
    { t: START + 5, code: "lease_granted", detail: "" },
    { t: START + 29, code: "power_low", detail: "under-voltage during spin" },
    { t: START + 60, code: "estop_set", detail: "" },
    { t: START + 66, code: "estop_cleared", detail: "" },
    { t: START + 115, code: "lease_released", detail: "" },
  ];
  return { t, channels: c, events };
}
