import type { RobotView } from "../robot/model";
import { distanceText, leaseStatus, linkStatus, obstacleStatus, powerStatus, temperature, videoStatus } from "./status";
import { EventLog } from "./EventLog";

export interface TelemetryPanelProps {
  view: RobotView;
}

/** Everything the robot reports, as label / value rows, then recent events. */
export function TelemetryPanel({ view }: TelemetryPanelProps) {
  const t = view.telemetry;
  const rows: [string, string, string][] = [
    ["Link", linkStatus(view.link).text, linkStatus(view.link).tone],
    ["Video", videoStatus(view.video).text, videoStatus(view.video).tone],
    ["Control", leaseStatus(t).text, leaseStatus(t).tone],
    ["Power", powerStatus(t?.power).text, powerStatus(t?.power).tone],
    ["CPU", temperature(t), "muted"],
  ];
  if (view.inventory?.sensors.range) {
    rows.push(["Distance ahead", distanceText(t), "muted"]);
    rows.push(["Obstacle stop", obstacleStatus(t).text, obstacleStatus(t).tone]);
  }
  if (t?.drive) {
    rows.push(["Tracks L / R", `${t.drive.left.toFixed(2)} / ${t.drive.right.toFixed(2)}`, "muted"]);
  }
  for (const [name, deg] of Object.entries(t?.joints ?? {})) {
    rows.push([name.replace(/_/g, " "), `${Math.round(deg)}°`, "muted"]);
  }
  return (
    <section class="panel" aria-label="Robot status">
      <h2 class="panel-title">{view.inventory?.name ?? "Robot"}</h2>
      <dl class="rows">
        {rows.map(([label, value, tone]) => (
          <div class="row" key={label}>
            <dt>{label}</dt>
            <dd class={`readout tone-${tone}`}>{value}</dd>
          </div>
        ))}
      </dl>
      <EventLog events={view.events} />
    </section>
  );
}
