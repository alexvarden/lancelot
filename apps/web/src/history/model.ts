/**
 * History as the robot will serve it (plan 0009): one time column and named numeric channels.
 * Channels the page doesn't know still draw, in their group or under "Other": that's the space to
 * add sensors later without touching this code.
 */

import type { Channel, HistoryEvent, HistoryResponse } from "../gen/protocol";

export type { Channel, HistoryEvent };

/** A run of samples on one time base: the robot's history, or this browser's own pings. */
export type History = Pick<HistoryResponse, "t" | "channels" | "events">;

export type GroupKind = "line" | "flags";

export interface GroupStyle {
  title: string;
  kind: GroupKind;
  /** Fixed y range where the meaning is fixed (speeds, flags); otherwise auto. */
  range?: [number, number];
  order: number;
}

/** How known groups are drawn. Unknown groups get `OTHER`. */
export const GROUPS: Record<string, GroupStyle> = {
  tracks: { title: "Track speeds (applied)", kind: "line", range: [-1, 1], order: 1 },
  joints: { title: "Joints", kind: "line", order: 2 },
  system: { title: "CPU temperature", kind: "line", order: 3 },
  power: { title: "Power flags", kind: "flags", range: [0, 1], order: 4 },
  control: { title: "Stop and control", kind: "flags", range: [0, 1], order: 5 },
  link: { title: "Link round trip (this browser)", kind: "line", order: 6 },
  video: { title: "Video", kind: "line", order: 7 },
};

export const OTHER: GroupStyle = { title: "Other", kind: "line", order: 99 };

export function groupStyle(group: string): GroupStyle {
  return GROUPS[group] ?? { ...OTHER, title: group };
}

/** Append newer samples; channels new to `into` are padded with nulls for the samples before. */
export function appendHistory(into: History, more: History, keepSeconds: number): History {
  if (more.t.length === 0) return into;
  const t = [...into.t, ...more.t];
  const names = new Set([...Object.keys(into.channels), ...Object.keys(more.channels)]);
  const channels: Record<string, Channel> = {};
  for (const name of names) {
    const old = into.channels[name];
    const fresh = more.channels[name];
    const info = old ?? fresh;
    if (!info) continue;
    channels[name] = {
      unit: info.unit,
      group: info.group,
      values: [...(old?.values ?? into.t.map(() => null)), ...(fresh?.values ?? more.t.map(() => null))],
    };
  }
  return lastSeconds({ t, channels, events: [...into.events, ...more.events] }, keepSeconds);
}

/** Channels grouped and ordered for drawing: [group, channel names][] */
export function groupChannels(history: History): [string, string[]][] {
  const groups = new Map<string, string[]>();
  for (const [name, channel] of Object.entries(history.channels)) {
    const list = groups.get(channel.group) ?? [];
    list.push(name);
    groups.set(channel.group, list);
  }
  return [...groups.entries()].sort(([a], [b]) => groupStyle(a).order - groupStyle(b).order);
}

/** The last `seconds` of history (time and every channel sliced together). */
export function lastSeconds(history: History, seconds: number): History {
  const end = history.t.at(-1) ?? 0;
  const start = history.t.findIndex((t) => t >= end - seconds);
  const from = start < 0 ? 0 : start;
  const channels: Record<string, Channel> = {};
  for (const [name, c] of Object.entries(history.channels)) {
    channels[name] = { ...c, values: c.values.slice(from) };
  }
  return { t: history.t.slice(from), channels, events: history.events.filter((e) => e.t >= end - seconds) };
}
