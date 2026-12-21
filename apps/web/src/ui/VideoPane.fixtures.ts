import type { Fixtures } from "./fixtures";
import type { VideoPaneProps } from "./VideoPane";

export const videoFixtures: Fixtures<VideoPaneProps> = {
  default: { state: "playing", stream: null, mock: true },
  loading: { state: "connecting", stream: null },
  error: { state: "lost", stream: null },
  empty: { state: "none", stream: null },
  hostile: { state: "lost", stream: null },
};
