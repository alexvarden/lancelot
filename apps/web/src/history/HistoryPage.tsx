import { useEffect, useRef, useState } from "preact/hooks";
import { ThemeToggle } from "../ui/ThemeToggle";
import { Chart } from "./Chart";
import type { SessionSummary } from "../gen/protocol";
import { type History, groupChannels, groupStyle, lastSeconds, latestValues } from "./model";
import { useChartTheme } from "./useChartTheme";

export interface HistoryPageProps {
  robotName: string;
  /** The robot's history first (its events are drawn), then anything measured here, like pings. */
  sources: History[];
  sessions: SessionSummary[];
  /** Live pages follow new samples; pausing freezes the view while data keeps arriving. */
  live: boolean;
}

const WINDOWS: [string, number][] = [
  ["1 min", 60],
  ["5 min", 300],
  ["10 min", 600],
];

function useWidth(): [preact.RefObject<HTMLDivElement | null>, number] {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry?.contentRect.width ?? 0)));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, width];
}

/** The history page: one chart per channel group on a shared, synced time axis, plus sessions. */
export function HistoryPage({ robotName, sources, sessions, live }: HistoryPageProps) {
  const [windowSeconds, setWindowSeconds] = useState(300);
  const [paused, setPaused] = useState(false);
  const [frozen, setFrozen] = useState<History[] | null>(null);
  const theme = useChartTheme();
  const [area, width] = useWidth();
  const shownSources = (paused && frozen ? frozen : sources).map((s) => lastSeconds(s, windowSeconds));
  const end = Math.max(...shownSources.map((s) => s.t.at(-1) ?? 0));
  const xRange: [number, number] = [end - windowSeconds, end];
  const events = shownSources[0]?.events ?? [];
  const charts = shownSources
    .flatMap((source) => groupChannels(source).map(([group, names]) => ({ group, names, source })))
    .sort((a, b) => groupStyle(a.group).order - groupStyle(b.group).order);
  const sampleCount = shownSources[0]?.t.length ?? 0;

  return (
    <div class="history">
      <header class="bar">
        <h1 class="name">{robotName}: history</h1>
        <nav class="history-nav">
          <a class="btn btn-quiet" href="#/">
            Control
          </a>
          <ThemeToggle />
        </nav>
      </header>

      <div class="history-tools" role="toolbar" aria-label="History view">
        <div class="segmented" role="group" aria-label="Time window">
          {WINDOWS.map(([label, seconds]) => (
            <button key={label} class={`btn${seconds === windowSeconds ? " is-on" : ""}`} aria-pressed={seconds === windowSeconds} onClick={() => setWindowSeconds(seconds)}>
              {label}
            </button>
          ))}
        </div>
        {live && (
          <button
            class="btn"
            aria-pressed={paused}
            onClick={() => {
              setFrozen(paused ? null : sources);
              setPaused(!paused);
            }}
          >
            {paused ? "Resume live" : "Pause"}
          </button>
        )}
        <span class="muted history-span readout">{sampleCount} samples</span>
      </div>

      <section class="panel latest" aria-label="Latest readings">
        <h2 class="panel-title">Now</h2>
        <dl class="latest-grid">
          {latestValues(shownSources).map((v) => (
            <div class="latest-item" key={v.name}>
              <dt>{v.name}</dt>
              <dd class="readout">{v.text}</dd>
            </div>
          ))}
        </dl>
      </section>

      <div class="history-charts" ref={area}>
        {charts.length === 0 && <p class="muted">Waiting for the robot's history…</p>}
        {charts.map(({ group, names, source }) => (
          <section class="chart-card" key={group} aria-label={groupStyle(group).title}>
            <h2 class="chart-title">{groupStyle(group).title}</h2>
            <Chart
              style={groupStyle(group)}
              t={source.t}
              series={names.map((name) => ({ name, unit: source.channels[name]?.unit ?? "", values: source.channels[name]?.values ?? [] }))}
              events={events}
              theme={theme}
              width={width - 2}
              syncKey="history"
              xRange={xRange}
            />
          </section>
        ))}
      </div>

      <section class="panel" aria-label="Events">
        <h2 class="panel-title">Events in view</h2>
        {events.length === 0 ? (
          <p class="muted">None.</p>
        ) : (
          <ol class="event-list history-events">
            {events.map((e) => (
              <li key={`${e.t}-${e.code}`}>
                <span class="readout muted">{new Date(e.t * 1000).toLocaleTimeString("en-GB")}</span>{" "}
                <span class={`event-code ${e.code.startsWith("estop") ? "tone-danger" : e.code.startsWith("power") ? "tone-warn" : ""}`}>
                  {e.code.replace(/_/g, " ")}
                </span>
                {e.detail && <span class="muted"> · {e.detail}</span>}
              </li>
            ))}
          </ol>
        )}
      </section>

      <section class="panel sessions" aria-label="Saved sessions">
        <h2 class="panel-title">Saved sessions</h2>
        {sessions.length === 0 ? (
          <p class="muted">No sessions yet. One is saved each time someone takes control.</p>
        ) : (
          <table class="sessions-table">
            <thead>
              <tr>
                <th>Started</th>
                <th>Length</th>
                <th>Size</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {sessions.map((s) => (
                <tr key={s.id}>
                  <td class="readout">{new Date(s.started_at * 1000).toLocaleString("en-GB")}</td>
                  <td class="readout">
                    {Math.floor(s.duration_seconds / 60)}m {Math.round(s.duration_seconds % 60)}s
                  </td>
                  <td class="readout">{Math.max(1, Math.round(s.size_bytes / 1024))} KB</td>
                  <td>
                    <a href={`/api/sessions/${s.id}`}>Download</a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </div>
  );
}
