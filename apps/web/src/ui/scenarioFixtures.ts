/** StatusStrip, TelemetryPanel and EventLog take a whole robot view: reuse the shared scenarios. */
import { scenarios } from "../fixtures/scenarios";
import type { RobotView } from "../robot/model";
import type { EventLogProps } from "./EventLog";
import { type Fixtures, noop } from "./fixtures";
import type { StatusStripProps } from "./StatusStrip";
import type { TelemetryPanelProps } from "./TelemetryPanel";

function view(id: string): RobotView {
  const found = scenarios.find((s) => s.id === id);
  if (!found) throw new Error(`no scenario ${id}`);
  return found.view;
}

export const stripFixtures: Fixtures<StatusStripProps> = {
  default: { view: view("in-control"), onOpen: noop },
  loading: { view: view("loading"), onOpen: noop },
  error: { view: view("link-lost"), onOpen: noop },
  warning: { view: view("power-low"), onOpen: noop },
  hostile: { view: view("hostile"), onOpen: noop },
};

export const panelFixtures: Fixtures<TelemetryPanelProps> = {
  default: { view: view("in-control") },
  loading: { view: view("loading") },
  empty: { view: view("nothing-fitted") },
  error: { view: view("link-lost") },
  hostile: { view: view("hostile") },
};

export const eventFixtures: Fixtures<EventLogProps> = {
  default: { events: view("estopped").events },
  empty: { events: [] },
  hostile: { events: view("hostile").events },
};
