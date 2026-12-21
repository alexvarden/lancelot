import { scenarios } from "../fixtures/scenarios";
import type { DistanceReadoutProps } from "./DistanceReadout";
import type { Fixtures } from "./fixtures";

const telemetryOf = (id: string) => scenarios.find((s) => s.id === id)?.view.telemetry ?? null;

export const distanceFixtures: Fixtures<DistanceReadoutProps> = {
  default: { telemetry: telemetryOf("in-control"), stopM: 0.15 },
  close: { telemetry: telemetryOf("close"), stopM: 0.15 },
  error: { telemetry: telemetryOf("obstacle-near"), stopM: 0.15 },
  loading: { telemetry: null, stopM: 0.15 },
  hostile: { telemetry: telemetryOf("no-reading"), stopM: 0 },
};
