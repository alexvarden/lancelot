import { useEffect, useMemo, useRef, useState } from "preact/hooks";
import type { ClientMessage, Inventory, ServerMessage } from "../gen/protocol";
import { playWhep } from "../whep";
import type { Robot, RobotView } from "./model";

const RECONNECT_MS = 1000;
const VIDEO_RETRY_MS = 2000;
const EVENTS_KEPT = 200;

const initial: RobotView = { link: "connecting", video: "connecting", stream: null, inventory: null, telemetry: null, events: [] };

/** The real robot: inventory over HTTP, control and telemetry over WebSocket, video over WHEP. */
export function useLiveRobot(): Robot {
  const [view, setView] = useState<RobotView>(initial);
  const socket = useRef<WebSocket | null>(null);

  useEffect(() => {
    let stopped = false;
    const loadInventory = async () => {
      while (!stopped) {
        try {
          const inventory = (await (await fetch("/api/inventory")).json()) as Inventory;
          setView((v) => ({ ...v, inventory, video: inventory.video ? v.video : "none" }));
          return;
        } catch {
          await new Promise((r) => setTimeout(r, RECONNECT_MS));
        }
      }
    };
    void loadInventory();
    return () => {
      stopped = true;
    };
  }, []);

  useEffect(() => {
    let stopped = false;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const connect = () => {
      const scheme = location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${scheme}://${location.host}/ws`);
      socket.current = ws;
      ws.onopen = () => setView((v) => ({ ...v, link: "open" }));
      ws.onclose = () => {
        setView((v) => ({ ...v, link: "closed" }));
        if (!stopped) retry = setTimeout(connect, RECONNECT_MS);
      };
      ws.onmessage = (event: MessageEvent<string>) => {
        const message = JSON.parse(event.data) as ServerMessage;
        if (message.type === "telemetry") {
          setView((v) => ({ ...v, telemetry: message }));
        } else if (message.type === "event") {
          setView((v) => ({ ...v, events: [...v.events, { atMs: Date.now(), code: message.code, detail: message.detail }].slice(-EVENTS_KEPT) }));
        }
      };
    };
    connect();
    return () => {
      stopped = true;
      clearTimeout(retry);
      socket.current?.close();
    };
  }, []);

  const video = view.inventory?.video;
  useEffect(() => {
    if (!video) return;
    let stopped = false;
    let peer: RTCPeerConnection | undefined;
    let retry: ReturnType<typeof setTimeout> | undefined;
    const lost = () => {
      setView((v) => ({ ...v, video: "lost" }));
      peer?.close();
      if (!stopped) retry = setTimeout(start, VIDEO_RETRY_MS);
    };
    const start = () => {
      const url = `${location.protocol}//${location.hostname}:${video.whep_port}/${video.path}/whep`;
      playWhep(url, (stream) => setView((v) => ({ ...v, stream, video: "playing" })))
        .then((p) => {
          peer = p;
          p.onconnectionstatechange = () => {
            if (p.connectionState === "failed" || p.connectionState === "disconnected") lost();
          };
        })
        .catch(lost);
    };
    start();
    return () => {
      stopped = true;
      clearTimeout(retry);
      peer?.close();
    };
  }, [video?.whep_port, video?.path]);

  const actions = useMemo(() => {
    const send = (message: ClientMessage) => {
      if (socket.current?.readyState === WebSocket.OPEN) socket.current.send(JSON.stringify(message));
    };
    return {
      acquire: () => send({ type: "acquire" }),
      release: () => send({ type: "release" }),
      move: (forward: number, turn: number) => send({ type: "move", forward, turn }),
      joint: (name: string, deg: number) => send({ type: "joint", name, deg }),
      estop: () => send({ type: "estop" }),
      clearEstop: () => send({ type: "clear_estop" }),
    };
  }, []);

  return { view, actions };
}
