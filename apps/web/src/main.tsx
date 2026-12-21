import { render } from "preact";
import { useEffect, useState } from "preact/hooks";
import { scenarios } from "./fixtures/scenarios";
import { Gallery } from "./Gallery";
import { Harness } from "./harness";
import { syntheticDrive } from "./fixtures/history";
import { HistoryPage } from "./history/HistoryPage";
import { useLiveHistory } from "./history/useLiveHistory";
import { useLiveRobot } from "./robot/useLiveRobot";
import { useMockRobot } from "./robot/useMockRobot";
import { StatesIndex } from "./StatesIndex";
import { ControlScreen } from "./ui/ControlScreen";
import "./tokens.css";
import "./styles.css";

function useHash(): string {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const onChange = () => setHash(location.hash);
    addEventListener("hashchange", onChange);
    return () => removeEventListener("hashchange", onChange);
  }, []);
  return hash;
}

function MockScreen({ id }: { id: string }) {
  const [scenarioId, mode] = id.split("/");
  const scenario = scenarios.find((s) => s.id === scenarioId) ?? scenarios[0];
  if (!scenario) return <StatesIndex />;
  return <MockRobotScreen key={id} view={scenario.view} drive={mode === "drive"} />;
}

function MockRobotScreen({ view, drive }: { view: (typeof scenarios)[number]["view"]; drive: boolean }) {
  return <ControlScreen robot={useMockRobot(view)} mock startInDrive={drive} />;
}

const mockSessions = [
  { id: "2026-12-21-120000", started_at: 1766318400, duration_seconds: 115, size_bytes: 38_900 },
  { id: "2026-12-21-114210", started_at: 1766317330, duration_seconds: 642, size_bytes: 205_800 },
];

function MockHistory() {
  return <HistoryPage robotName="lancelot" sources={[syntheticDrive()]} sessions={mockSessions} live={false} />;
}

function LiveHistory() {
  const { robot, link, sessions } = useLiveHistory();
  return <HistoryPage robotName="lancelot" sources={[robot, link]} sessions={sessions} live />;
}

function LiveScreen() {
  return <ControlScreen robot={useLiveRobot()} />;
}

/** Routes: `#/` (or no hash) the live robot, `#/states` and `#/mock/<state>` the prototype, `#/history`, `#/harness`, `#/gallery`. */
function App() {
  const hash = useHash();
  if (hash === "#/mock/history") return <MockHistory />;
  if (hash === "#/history") return <LiveHistory />;
  if (hash.startsWith("#/mock/")) return <MockScreen id={hash.slice("#/mock/".length)} />;
  if (hash === "#/states") return <StatesIndex />;
  if (hash === "#/harness") return <Harness />;
  if (hash === "#/gallery") return <Gallery />;
  return <LiveScreen />;
}

render(<App />, document.getElementById("app") as HTMLElement);
