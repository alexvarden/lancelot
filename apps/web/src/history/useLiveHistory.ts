import { useEffect, useState } from "preact/hooks";
import type { HistoryResponse, SessionSummary } from "../gen/protocol";
import { type History, appendHistory } from "./model";

const POLL_MS = 1000;
const PING_MS = 1000;
const SESSIONS_MS = 30_000;
const KEEP_SECONDS = 600;

const empty: History = { t: [], channels: {}, events: [] };

/**
 * The robot's history (polled with `since`, so only new samples travel), this browser's own round
 * trip to the robot (one ping a second on its own WebSocket), and the saved sessions.
 */
export function useLiveHistory(): { robot: History; link: History; sessions: SessionSummary[] } {
  const [robot, setRobot] = useState<History>(empty);
  const [link, setLink] = useState<History>(empty);
  const [sessions, setSessions] = useState<SessionSummary[]>([]);

  useEffect(() => {
    let since = 0;
    let stopped = false;
    const poll = async () => {
      try {
        const body = (await (await fetch(`/api/history?since=${since}`)).json()) as HistoryResponse;
        // A smaller seq than we've seen means the robot restarted: start again from what it has.
        const restarted = body.seq < since;
        since = body.seq;
        setRobot((current) => appendHistory(restarted ? empty : current, body, KEEP_SECONDS));
      } catch {
        // Robot unreachable: keep what we have and try again next tick.
      }
      if (!stopped) timer = setTimeout(poll, POLL_MS);
    };
    let timer = setTimeout(poll, 0);
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, []);

  useEffect(() => {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${scheme}://${location.host}/ws`);
    const sent = new Map<number, number>();
    let id = 0;
    const timer = setInterval(() => {
      if (ws.readyState !== WebSocket.OPEN) return;
      id += 1;
      sent.set(id, performance.now());
      ws.send(JSON.stringify({ type: "ping", id }));
    }, PING_MS);
    ws.onmessage = (event: MessageEvent<string>) => {
      const message = JSON.parse(event.data) as { type: string; id?: number };
      const started = message.type === "pong" && message.id != null ? sent.get(message.id) : undefined;
      if (started === undefined || message.id == null) return;
      sent.delete(message.id);
      const rtt = Math.round((performance.now() - started) * 10) / 10;
      const sample: History = {
        t: [Date.now() / 1000],
        channels: { "link.rtt_ms": { unit: "ms", group: "link", values: [rtt] } },
        events: [],
      };
      setLink((current) => appendHistory(current, sample, KEEP_SECONDS));
    };
    return () => {
      clearInterval(timer);
      ws.close();
    };
  }, []);

  useEffect(() => {
    const load = async () => {
      try {
        setSessions((await (await fetch("/api/sessions")).json()) as SessionSummary[]);
      } catch {
        // Keep the last list.
      }
    };
    void load();
    const timer = setInterval(load, SESSIONS_MS);
    return () => clearInterval(timer);
  }, []);

  return { robot, link, sessions };
}
