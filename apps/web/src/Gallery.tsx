/**
 * Dev-only gallery (`#/gallery`): every component in every fixture state, at phone, tablet and
 * desktop widths, in dark and light. A component without fixtures isn't finished (dev-frontend).
 */
import type { ComponentType } from "preact";
import { DistanceReadout } from "./ui/DistanceReadout";
import { distanceFixtures } from "./ui/DistanceReadout.fixtures";
import { EStop } from "./ui/EStop";
import { estopFixtures } from "./ui/EStop.fixtures";
import { EventLog } from "./ui/EventLog";
import type { Fixtures } from "./ui/fixtures";
import { Joystick } from "./ui/Joystick";
import { joystickFixtures } from "./ui/Joystick.fixtures";
import { LeaseControl } from "./ui/LeaseControl";
import { leaseFixtures } from "./ui/LeaseControl.fixtures";
import { eventFixtures, panelFixtures, stripFixtures } from "./ui/scenarioFixtures";
import { StatusChip } from "./ui/StatusChip";
import { chipFixtures } from "./ui/StatusChip.fixtures";
import { StatusStrip } from "./ui/StatusStrip";
import { TelemetryPanel } from "./ui/TelemetryPanel";
import { TiltControl } from "./ui/TiltControl";
import { tiltFixtures } from "./ui/TiltControl.fixtures";
import { VideoPane } from "./ui/VideoPane";
import { videoFixtures } from "./ui/VideoPane.fixtures";

interface Entry {
  name: string;
  // Each entry pairs a component with fixtures typed against its own props.
  render: (props: unknown) => preact.JSX.Element;
  fixtures: Fixtures<unknown>;
}

function entry<P>(name: string, Component: ComponentType<P>, fixtures: Fixtures<P>): Entry {
  return {
    name,
    render: (props) => <Component {...(props as P & object)} />,
    fixtures: fixtures as Fixtures<unknown>,
  };
}

const entries: Entry[] = [
  entry("EStop", EStop, estopFixtures),
  entry("LeaseControl", LeaseControl, leaseFixtures),
  entry("Joystick", Joystick, joystickFixtures),
  entry("TiltControl", TiltControl, tiltFixtures),
  entry("VideoPane", VideoPane, videoFixtures),
  entry("StatusStrip", StatusStrip, stripFixtures),
  entry("TelemetryPanel", TelemetryPanel, panelFixtures),
  entry("EventLog", EventLog, eventFixtures),
  entry("DistanceReadout", DistanceReadout, distanceFixtures),
  entry("StatusChip", StatusChip, chipFixtures),
];

const WIDTHS = [390, 768, 1280];
const THEMES = ["theme-dark", "theme-light"];

export function Gallery() {
  return (
    <main class="gallery">
      <h1 class="name">Component gallery</h1>
      <p class="muted">Every component × fixture state × width × theme. Dev only.</p>
      {entries.map((e) => (
        <section key={e.name} class="gallery-component">
          <h2>{e.name}</h2>
          {Object.entries(e.fixtures).map(([state, props]) => (
            <div key={state} class="gallery-state">
              <h3 class="muted">{state}</h3>
              <div class="gallery-row">
                {THEMES.flatMap((theme) =>
                  WIDTHS.map((width) => (
                    <div key={`${theme}-${width}`} class={`gallery-cell ${theme}`} style={{ width: `${width}px` }}>
                      <span class="gallery-label">
                        {width}px · {theme.replace("theme-", "")}
                      </span>
                      {e.render(props)}
                    </div>
                  )),
                )}
              </div>
            </div>
          ))}
        </section>
      ))}
    </main>
  );
}
