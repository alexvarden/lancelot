import { useRef, useState } from "preact/hooks";

export interface JoystickProps {
  disabled: boolean;
  /** Called on every movement and once with (0, 0) on release. Values in -1..1. */
  onChange(forward: number, turn: number): void;
}

const DEAD_ZONE = 0.08;

/** A thumb stick: drag to drive, let go to stop. Up is forward, sideways is turn. */
export function Joystick({ disabled, onChange }: JoystickProps) {
  const pad = useRef<HTMLDivElement>(null);
  const [knob, setKnob] = useState({ x: 0, y: 0 });
  const [active, setActive] = useState(false);

  const update = (event: PointerEvent) => {
    const box = pad.current?.getBoundingClientRect();
    if (!box) return;
    const radius = box.width / 2;
    let x = (event.clientX - box.left - radius) / radius;
    let y = (event.clientY - box.top - radius) / radius;
    const length = Math.hypot(x, y);
    if (length > 1) {
      x /= length;
      y /= length;
    }
    setKnob({ x, y });
    const forward = Math.abs(y) < DEAD_ZONE ? 0 : -y;
    const turn = Math.abs(x) < DEAD_ZONE ? 0 : x;
    onChange(forward, turn);
  };

  const release = () => {
    setActive(false);
    setKnob({ x: 0, y: 0 });
    onChange(0, 0);
  };

  return (
    <div
      ref={pad}
      class={`joystick${active ? " is-active" : ""}${disabled ? " is-disabled" : ""}`}
      role="application"
      aria-label="Drive joystick: drag to drive, release to stop"
      aria-disabled={disabled}
      onPointerDown={(e) => {
        if (disabled) return;
        (e.currentTarget as HTMLElement).setPointerCapture(e.pointerId);
        setActive(true);
        update(e);
      }}
      onPointerMove={(e) => active && update(e)}
      onPointerUp={release}
      onPointerCancel={release}
    >
      <div class="joystick-cross" />
      <div
        class="joystick-knob"
        style={{ transform: `translate(${knob.x * 50}%, ${knob.y * 50}%)` }}
      />
    </div>
  );
}
