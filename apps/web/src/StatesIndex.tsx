import { scenarios } from "./fixtures/scenarios";
import { ThemeToggle } from "./ui/ThemeToggle";

/** Prototype index: every designed state, one click away. */
export function StatesIndex() {
  return (
    <main class="index">
      <header class="bar">
        <h1 class="name">Lancelot UI: states</h1>
        <ThemeToggle />
      </header>
      <p class="muted">
        Prototype for plan 0005, on mock data. Each state is clickable: take control, drag the joystick, tilt, stop.
      </p>
      <ul class="index-list">
        {scenarios.map((s) => (
          <li key={s.id}>
            <a href={`#/mock/${s.id}`}>{s.title}</a> (<a href={`#/mock/${s.id}/drive`}>drive mode</a>)
            <span class="muted"> · {s.note}</span>
          </li>
        ))}
      </ul>
      <p>
        <a href="#/">Live robot</a> · <a href="#/mock/history">History (prototype)</a> · <a href="#/harness">Harness (dev)</a> · <a href="#/gallery">Gallery (dev)</a>
      </p>
    </main>
  );
}
