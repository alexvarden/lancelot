import type { LoggedEvent } from "../robot/model";

export interface EventLogProps {
  events: LoggedEvent[];
}

const SHOWN = 12;

/** The most recent events, newest first. */
export function EventLog({ events }: EventLogProps) {
  const recent = events.slice(-SHOWN).reverse();
  return (
    <div class="events">
      <h3 class="events-title">Events</h3>
      {recent.length === 0 ? (
        <p class="muted">None yet.</p>
      ) : (
        <ol class="event-list">
          {recent.map((e, i) => (
            <li key={`${e.atMs}-${i}`}>
              <span class="event-code">{e.code.replace(/_/g, " ")}</span>
              {e.detail && <span class="muted"> · {e.detail}</span>}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
