/**
 * Dev harness (plan 0001): proves video, telemetry and control end to end.
 * The real control UI is plan 0005.
 */
import { render } from "preact";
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

function App() {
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
      (m) => (m.type === "telemetry" ? setTelemetry(m) : setLastEvent(m)),
      setConnected,
    );
    return () => link.current?.close();
  }, []);

  useEffect(() => {
    const v = inventory?.video;
    if (!v || !video.current) return;
    const url = `${location.protocol}//${location.hostname}:${v.whep_port}/${v.path}/whep`;
    let peer: RTCPeerConnection | undefined;
    playWhep(url, video.current)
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
      <p>
        video: {videoState} · link: {connected ? "open" : "closed"} · lease:{" "}
        {telemetry?.lease ?? "?"} · estop: {String(telemetry?.estop ?? "?")}
      </p>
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
    addEventListener("keydown", down);
    addEventListener("keyup", up);
    return () => {
      clearInterval(timer);
      removeEventListener("keydown", down);
      removeEventListener("keyup", up);
    };
  }, [link]);
}

render(<App />, document.getElementById("app") as HTMLElement);
