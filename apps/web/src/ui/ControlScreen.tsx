import { useState } from "preact/hooks";
import type { Robot } from "../robot/model";
import { DriveMode } from "./DriveMode";
import { EStop } from "./EStop";
import { Joystick } from "./Joystick";
import { LeaseControl } from "./LeaseControl";
import { StatusStrip } from "./StatusStrip";
import { TelemetryPanel } from "./TelemetryPanel";
import { ThemeToggle } from "./ThemeToggle";
import { TiltControl } from "./TiltControl";
import { alertFor } from "./status";
import { useDriveInput } from "./useDriveInput";
import { VideoPane } from "./VideoPane";

export interface ControlScreenProps {
  robot: Robot;
  mock?: boolean;
  /** Open straight into drive mode (prototype links). */
  startInDrive?: boolean;
}

function enterFullscreen(): void {
  // Not every browser allows it (iPhone Safari doesn't for pages): drive mode works either way.
  document.documentElement.requestFullscreen?.().catch(() => undefined);
}

function leaveFullscreen(): void {
  if (document.fullscreenElement) document.exitFullscreen().catch(() => undefined);
}

/** The control page: video, drive, tilt, stop and status. Layout per DESIGN.md. */
export function ControlScreen({ robot, mock = false, startInDrive = false }: ControlScreenProps) {
  const [driving, setDriving] = useState(startInDrive);
  if (driving) {
    return (
      <DriveMode
        robot={robot}
        mock={mock}
        onExit={() => {
          leaveFullscreen();
          setDriving(false);
        }}
      />
    );
  }
  return (
    <Dashboard
      robot={robot}
      mock={mock}
      onDrive={() => {
        enterFullscreen();
        setDriving(true);
      }}
    />
  );
}

function Dashboard({ robot, mock, onDrive }: { robot: Robot; mock: boolean; onDrive(): void }) {
  const { view, actions } = robot;
  const [sheetOpen, setSheetOpen] = useState(false);
  const t = view.telemetry;
  const linked = view.link === "open";
  const inControl = linked && t?.lease === "you" && !t.estop;
  const drive = useDriveInput(inControl, actions.move, actions.estop);
  const fitted = view.inventory;
  const canClear = linked && t?.lease !== "other";
  const alert = alertFor(view.link, t?.power, t);

  return (
    <div class="screen">
      <div class="top">
        <header class="bar">
          <h1 class="name">{fitted?.name ?? "Lancelot"}</h1>
          <button class="btn btn-signal drive-link" onClick={onDrive}>
            Drive
          </button>
          <a class="btn btn-quiet history-link" href="#/history">
            History
          </a>
          <ThemeToggle />
        </header>
        {alert && (
          <p class="alert" role="alert">
            {alert}
          </p>
        )}
      </div>

      <div class="stage">
        <VideoPane state={view.video} stream={view.stream} mock={mock} />
        <div class="estop-slot">
          <EStop active={t?.estop ?? false} canClear={canClear} onStop={actions.estop} onClear={actions.clearEstop} />
        </div>
      </div>

      <section class="controls" aria-label="Controls">
        {fitted?.drive ? (
          <Joystick disabled={!inControl} onChange={drive.set} />
        ) : (
          fitted && <p class="muted">No drive fitted.</p>
        )}
        <div class="side">
          {fitted?.joints.map((joint) => (
            <TiltControl
              key={joint.name}
              joint={joint}
              servoDeg={t?.joints[joint.name]}
              disabled={!inControl}
              onChange={(deg) => actions.joint(joint.name, deg)}
            />
          ))}
        </div>
        <div class="lease">
          <LeaseControl lease={t?.lease} disabled={!linked} onAcquire={actions.acquire} onRelease={actions.release} />
        </div>
      </section>

      <div class="strip-slot">
        <StatusStrip view={view} onOpen={() => setSheetOpen(true)} />
      </div>

      <aside class={`side-panel${sheetOpen ? " is-open" : ""}`}>
        <button class="btn btn-quiet sheet-close" onClick={() => setSheetOpen(false)}>
          Close
        </button>
        <TelemetryPanel view={view} />
      </aside>
    </div>
  );
}
