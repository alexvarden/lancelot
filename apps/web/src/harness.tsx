/**
 * Dev harness (plan 0001): proves video, telemetry and control end to end.
 * The real control UI is plan 0005.
 */
import { useEffect, useRef, useState } from "preact/hooks";
import type { Event, Inventory, JointInventory, Telemetry } from "./gen/protocol";
import { RobotLink } from "./link";
import { playWhep } from "./whep";

const KEY_TRACKS: Record<string, [number, number]> = {
  w: [1, 1],
  s: [-1, -1],
  a: [-1, 1],
  d: [1, -1],
};
const DRIVE_REPEAT_MS = 100;

export function Harness() {
  const video = useRef<HTMLVideoElement>(null);
  const link = useRef<RobotLink | null>(null);
  const [inventory, setInventory] = useState<Inventory | null>(null);
  const [telemetry, setTelemetry] = useState<Telemetry | null>(null);
  const [lastEvent, setLastEvent] = useState<Event | null>(null);
  const [connected, setConnected] = useState(false);
  const [videoState, setVideoState] = useState("connecting");

  useEffect(() => {
    void fetch("/api/inventory").then(async (r) => setInventory((await r.json()) as Inventory));
    link.current = new RobotLink(
      (m) => (m.type === "telemetry" ? setTelemetry(m) : m.type === "event" ? setLastEvent(m) : undefined),
      setConnected,
    );
    return () => link.current?.close();
  }, []);

  useEffect(() => {
    const v = inventory?.video;
    if (!v || !video.current) return;
    const url = `${location.protocol}//${location.hostname}:${v.whep_port}/${v.path}/whep`;
    let peer: RTCPeerConnection | undefined;
    playWhep(url, (stream) => {
      if (video.current) video.current.srcObject = stream;
    })
      .then((p) => {
        peer = p;
        setVideoState("playing");
      })
      .catch((e: unknown) => setVideoState(String(e)));
    return () => peer?.close();
  }, [inventory]);

  useHoldToDrive(link);

  return (
    <main style={{ fontFamily: "system-ui", padding: 16, maxWidth: 680 }}>
      <h1 style={{ fontSize: 20 }}>{inventory?.name ?? "…"} harness</h1>
      <video ref={video} autoplay muted playsInline style={{ width: "100%", background: "#000" }} />
      <LatencyClock />
      <p>
        video: {videoState} · link: {connected ? "open" : "closed"} · lease:{" "}
        {telemetry?.lease ?? "?"} · estop: {String(telemetry?.estop ?? "?")}
      </p>
      <p data-testid="power">power: {powerText(telemetry)}</p>
      <p>
        <button onClick={() => link.current?.send({ type: "acquire" })}>Acquire</button>{" "}
        <button onClick={() => link.current?.send({ type: "release" })}>Release</button>{" "}
        <button onClick={() => link.current?.send({ type: "estop" })}>E-stop</button>{" "}
        <button onClick={() => link.current?.send({ type: "clear_estop" })}>Clear</button>
      </p>
      <p>Hold W/A/S/D to drive. Last event: {lastEvent ? lastEvent.code : "none"}</p>
      {inventory?.joints.map((joint) => (
        <JointSlider key={joint.name} joint={joint} link={link} />
      ))}
      <pre data-testid="telemetry">{JSON.stringify(telemetry, null, 2)}</pre>
    </main>
  );
}

/** The Pi's power flags: the only battery signal this HAT gives (no battery voltage sensing). */
function powerText(telemetry: Telemetry | null): string {
  const power = telemetry?.power;
  if (!power) return "unknown";
  if (power.under_voltage_now) return "LOW: under-voltage now (battery flat or sagging)";
  if (power.throttled_now) return "throttled now";
  if (power.under_voltage_since_boot) return "ok now (dipped low since boot)";
  return "ok";
}

/**
 * A millisecond clock for measuring video delay: point the webcam at this screen, take a
 * screenshot, and subtract the clock seen in the video from the clock on the page.
 */
function LatencyClock() {
  const [now, setNow] = useState(Date.now());
  useEffect(() => {
    let frame = requestAnimationFrame(function tick() {
      setNow(Date.now());
      frame = requestAnimationFrame(tick);
    });
    return () => cancelAnimationFrame(frame);
  }, []);
  return (
    <p data-testid="latency-clock" style={{ font: "700 40px ui-monospace, monospace", margin: "8px 0" }}>
      {String(now % 100000).padStart(5, "0")} ms
    </p>
  );
}

/**
 * One slider per joint. For an inverted joint the slider is flipped, so moving right is always
 * the joint's natural positive direction (for a tilt: up).
 */
function JointSlider({ joint, link }: { joint: JointInventory; link: { current: RobotLink | null } }) {
  const toServo = (value: number) => (joint.inverted ? joint.min_deg + joint.max_deg - value : value);
  const [value, setValue] = useState(toServo(joint.centre_deg));
  return (
    <label style={{ display: "block", margin: "8px 0" }}>
      {joint.name} ({joint.inverted ? "inverted" : "normal"}): {toServo(value)}°
      <input
        type="range"
        min={joint.min_deg}
        max={joint.max_deg}
        value={value}
        style={{ width: "100%" }}
        onInput={(e) => {
          const next = Number((e.target as HTMLInputElement).value);
          setValue(next);
          link.current?.send({ type: "joint", name: joint.name, deg: toServo(next) });
        }}
      />
    </label>
  );
}

/** While a drive key is held, repeat the command faster than the deadman expires. */
function useHoldToDrive(link: { current: RobotLink | null }) {
  useEffect(() => {
    const held = new Set<string>();
    const timer = setInterval(() => {
      const key = [...held].pop();
      const tracks = key ? KEY_TRACKS[key] : undefined;
      if (tracks) link.current?.send({ type: "drive", left: tracks[0], right: tracks[1] });
    }, DRIVE_REPEAT_MS);
    const down = (e: KeyboardEvent) => held.add(e.key.toLowerCase());
    const up = (e: KeyboardEvent) => held.delete(e.key.toLowerCase());
    // A key released while the window is unfocused never sends keyup: forget everything held.
    const releaseAll = () => held.clear();
    addEventListener("keydown", down);
    addEventListener("keyup", up);
    addEventListener("blur", releaseAll);
    document.addEventListener("visibilitychange", releaseAll);
    return () => {
      clearInterval(timer);
      removeEventListener("keydown", down);
      removeEventListener("keyup", up);
      removeEventListener("blur", releaseAll);
      document.removeEventListener("visibilitychange", releaseAll);
    };
  }, [link]);
}
