import { scenarios } from "../fixtures/scenarios";
import { type Fixtures, noop } from "./fixtures";
import type { StatusChipProps } from "./StatusChip";

const viewOf = (id: string) => {
  const found = scenarios.find((s) => s.id === id);
  if (!found) throw new Error(`no scenario ${id}`);
  return found.view;
};

export const chipFixtures: Fixtures<StatusChipProps> = {
  default: { view: viewOf("in-control"), onOpen: noop },
  loading: { view: viewOf("loading"), onOpen: noop },
  error: { view: viewOf("link-lost"), onOpen: noop },
  hostile: { view: viewOf("power-low"), onOpen: noop },
};
