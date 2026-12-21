import { useState } from "preact/hooks";
import type { Robot } from "../robot/model";
import { DistanceReadout } from "./DistanceReadout";
import { EStop } from "./EStop";
import { Joystick } from "./Joystick";
import { LeaseControl } from "./LeaseControl";
import { StatusChip } from "./StatusChip";
import { TelemetryPanel } from "./TelemetryPanel";
import { TiltControl } from "./TiltControl";
import { alertFor } from "./status";
import { useDriveInput } from "./useDriveInput";
import { useWakeLock } from "./useWakeLock";
import { VideoPane } from "./VideoPane";

export interface DriveModeProps {
  robot: Robot;
  mock?: boolean;
  onExit(): void;
}

/**
 * Full-screen driving on a phone held upright (plan 0010): black stage, video as large as it fits
 * (Fit) or cropped to fill (Fill), controls in the space around it and over its edges.
 */
export function DriveMode({ robot, mock = false, onExit }: DriveModeProps) {
  const { view, actions } = robot;
  const [fill, setFill] = useState(false);
  const [sheetOpen, setSheetOpen] = useState(false);
  const t = view.telemetry;
  const linked = view.link === "open";
  const inControl = linked && t?.lease === "you" && !t.estop;
  const drive = useDriveInput(inControl, actions.move, actions.estop);
  useWakeLock(inControl);
  const fitted = view.inventory;
  const alert = alertFor(view.link, t?.power, t);

  return (
    // Always the dark tokens: the controls sit over black video, which is never themed.
    <div class={`drive theme-dark${fill ? " is-fill" : ""}`} role="region" aria-label="Drive mode">
      <div class="drive-top">
        <StatusChip view={view} onOpen={() => setSheetOpen(true)} />
        <div class="drive-top-actions">
          <button class="chip" onClick={() => setFill(!fill)} aria-pressed={fill}>
            {fill ? "Fill" : "Fit"}
          </button>
          <button class="chip" onClick={onExit}>
            Exit
          </button>
        </div>
        <EStop active={t?.estop ?? false} canClear={linked && t?.lease !== "other"} onStop={actions.estop} onClear={actions.clearEstop} />
      </div>

      {alert && (
        <p class="drive-alert" role="alert">
          {alert}
        </p>
      )}

      <div class="drive-video">
        <VideoPane state={view.video} stream={view.stream} mock={mock} />
        {fitted?.sensors.range && (
          <div class="drive-distance">
            <DistanceReadout telemetry={t} stopM={fitted.sensors.obstacle_stop_m} />
          </div>
        )}
      </div>

      <div class="drive-controls">
        {fitted?.drive && <Joystick disabled={!inControl} onChange={drive.set} />}
        <div class="drive-lease">
          {t?.lease !== "you" && <LeaseControl lease={t?.lease} disabled={!linked} onAcquire={actions.acquire} onRelease={actions.release} />}
        </div>
        <div class="drive-tilt">
          {fitted?.joints.map((joint) => (
            <TiltControl key={joint.name} joint={joint} servoDeg={t?.joints[joint.name]} disabled={!inControl} onChange={(deg) => actions.joint(joint.name, deg)} />
          ))}
        </div>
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
