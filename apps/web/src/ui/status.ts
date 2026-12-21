/** Wording and tone for each status, shared by the strip and the panel. Formatting only. */
import type { PowerStatus, Telemetry } from "../gen/protocol";
import type { LinkState, VideoState } from "../robot/model";

export type Tone = "ok" | "warn" | "danger" | "muted";

export interface Status {
  text: string;
  tone: Tone;
}

export function linkStatus(link: LinkState): Status {
  if (link === "open") return { text: "Connected", tone: "ok" };
  if (link === "connecting") return { text: "Connecting…", tone: "muted" };
  return { text: "Link lost: robot stopped", tone: "danger" };
}

export function videoStatus(video: VideoState): Status {
  if (video === "playing") return { text: "Live", tone: "ok" };
  if (video === "connecting") return { text: "Video connecting…", tone: "muted" };
  if (video === "none") return { text: "No camera fitted", tone: "muted" };
  return { text: "Video lost, reconnecting…", tone: "warn" };
}

export function powerStatus(power: PowerStatus | null | undefined): Status {
  if (!power) return { text: "Power unknown", tone: "muted" };
  if (power.under_voltage_now) return { text: "Power low now", tone: "danger" };
  if (power.throttled_now) return { text: "Throttled", tone: "warn" };
  if (power.under_voltage_since_boot) return { text: "Power dipped earlier", tone: "warn" };
  return { text: "Power ok", tone: "ok" };
}

export function leaseStatus(telemetry: Telemetry | null): Status {
  const lease = telemetry?.lease;
  if (lease === "you") return { text: "You're driving", tone: "ok" };
  if (lease === "other") return { text: "Someone else driving", tone: "warn" };
  return { text: "Nobody driving", tone: "muted" };
}

/** The one thing that needs attention now, if anything: link lost, then obstacle, then power. */
export function alertFor(link: LinkState, power: PowerStatus | null | undefined, telemetry?: Telemetry | null): string | null {
  if (link === "closed") return "Link lost. The robot has stopped itself; reconnecting…";
  if (telemetry?.obstacle === "near") return `Obstacle ${distanceText(telemetry)} ahead: forward blocked. Reverse or turn away.`;
  if (telemetry?.obstacle === "no_reading") return "No reading from the distance sensor: forward blocked.";
  if (power?.under_voltage_now) return "Power low now: batteries flat or sagging. Stop and charge.";
  return null;
}

export function distanceText(telemetry: Telemetry | null | undefined): string {
  const metres = telemetry?.range?.distance_m;
  return metres == null ? "–" : `${Math.round(metres * 100)} cm`;
}

export function obstacleStatus(telemetry: Telemetry | null): Status {
  if (telemetry?.obstacle === "near") return { text: "Blocking forward", tone: "danger" };
  if (telemetry?.obstacle === "no_reading") return { text: "Blocking: no reading", tone: "danger" };
  return { text: "Clear", tone: "ok" };
}

export function temperature(telemetry: Telemetry | null): string {
  const temp = telemetry?.cpu_temp_c;
  return temp == null ? "–" : `${temp.toFixed(1)}°C`;
}
