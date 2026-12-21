import { render } from "preact";
import { useEffect, useState } from "preact/hooks";
import { scenarios } from "./fixtures/scenarios";
import { Gallery } from "./Gallery";
import { Harness } from "./harness";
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
  const scenario = scenarios.find((s) => s.id === id) ?? scenarios[0];
  if (!scenario) return <StatesIndex />;
  return <MockRobotScreen key={scenario.id} view={scenario.view} />;
}

function MockRobotScreen({ view }: { view: (typeof scenarios)[number]["view"] }) {
  return <ControlScreen robot={useMockRobot(view)} mock />;
}

function LiveScreen() {
  return <ControlScreen robot={useLiveRobot()} />;
}

/** Routes: `#/` (or no hash) the live robot, `#/states` and `#/mock/<state>` the prototype, `#/harness`, `#/gallery`. */
function App() {
  const hash = useHash();
  if (hash.startsWith("#/mock/")) return <MockScreen id={hash.slice("#/mock/".length)} />;
  if (hash === "#/states") return <StatesIndex />;
  if (hash === "#/harness") return <Harness />;
  if (hash === "#/gallery") return <Gallery />;
  return <LiveScreen />;
}

render(<App />, document.getElementById("app") as HTMLElement);
