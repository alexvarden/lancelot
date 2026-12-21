import { useEffect, useRef } from "preact/hooks";

const REPEAT_MS = 100; // well inside the robot's 300 ms deadman
const KEYS: Record<string, [number, number]> = {
  w: [1, 0],
  arrowup: [1, 0],
  s: [-1, 0],
  arrowdown: [-1, 0],
  a: [0, -1],
  arrowleft: [0, -1],
  d: [0, 1],
  arrowright: [0, 1],
};

export interface DriveInput {
  /** Feed joystick changes here. */
  set(forward: number, turn: number): void;
}

/**
 * Repeats the current move while it is non-zero, sends one stop when it returns to zero, and adds
 * keyboard driving (WASD / arrows, space to e-stop). Nothing is sent while `enabled` is false.
 */
export function useDriveInput(
  enabled: boolean,
  move: (forward: number, turn: number) => void,
  estop: () => void,
): DriveInput {
  const current = useRef<[number, number]>([0, 0]);
  const held = useRef(new Set<string>());

  useEffect(() => {
    const timer = setInterval(() => {
      const [forward, turn] = current.current;
      if (enabled && (forward !== 0 || turn !== 0)) move(forward, turn);
    }, REPEAT_MS);
    return () => clearInterval(timer);
  }, [enabled, move]);

  useEffect(() => {
    const fromKeys = () => {
      let forward = 0;
      let turn = 0;
      for (const key of held.current) {
        const [f, t] = KEYS[key] ?? [0, 0];
        forward += f;
        turn += t;
      }
      set(Math.max(-1, Math.min(1, forward)), Math.max(-1, Math.min(1, turn)));
    };
    const down = (e: KeyboardEvent) => {
      if (e.key === " ") {
        e.preventDefault();
        estop();
        return;
      }
      const key = e.key.toLowerCase();
      if (KEYS[key] && !(e.target instanceof HTMLInputElement)) {
        e.preventDefault();
        held.current.add(key);
        fromKeys();
      }
    };
    const up = (e: KeyboardEvent) => {
      if (held.current.delete(e.key.toLowerCase())) fromKeys();
    };
    // A key released while the window is unfocused never sends keyup.
    const releaseAll = () => {
      held.current.clear();
      fromKeys();
    };
    addEventListener("keydown", down);
    addEventListener("keyup", up);
    addEventListener("blur", releaseAll);
    document.addEventListener("visibilitychange", releaseAll);
    return () => {
      removeEventListener("keydown", down);
      removeEventListener("keyup", up);
      removeEventListener("blur", releaseAll);
      document.removeEventListener("visibilitychange", releaseAll);
    };
  });

  function set(forward: number, turn: number) {
    const wasMoving = current.current[0] !== 0 || current.current[1] !== 0;
    current.current = [forward, turn];
    if (!enabled) return;
    if (forward !== 0 || turn !== 0) move(forward, turn);
    else if (wasMoving) move(0, 0);
  }

  return { set };
}
