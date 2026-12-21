import { useEffect, useRef } from "preact/hooks";
import uPlot from "uplot";
import "uplot/dist/uPlot.min.css";
import type { GroupStyle, HistoryEvent } from "./model";
import type { ChartTheme } from "./useChartTheme";

export interface ChartSeries {
  name: string;
  unit: string;
  values: (number | null)[];
}

export interface ChartProps {
  style: GroupStyle;
  t: number[];
  series: ChartSeries[];
  events: HistoryEvent[];
  theme: ChartTheme;
  width: number;
  syncKey: string;
  /** Every chart shows the same window, so the synced cursor lines up across them. */
  xRange: [number, number];
}

const LINE_HEIGHT = 150;
const FLAGS_HEIGHT = 80;

function eventColour(code: string, theme: ChartTheme): string {
  if (code.startsWith("estop")) return theme.danger;
  if (code.startsWith("power")) return theme.warn;
  return theme.axis;
}

/** Vertical markers for events, drawn under the series on every chart. */
function eventMarkers(events: HistoryEvent[], theme: ChartTheme): uPlot.Plugin {
  return {
    hooks: {
      drawAxes: (u: uPlot) => {
        const { ctx } = u;
        const { top, height } = u.bbox;
        ctx.save();
        ctx.setLineDash([4, 4]);
        ctx.lineWidth = devicePixelRatio;
        for (const e of events) {
          const x = Math.round(u.valToPos(e.t, "x", true));
          if (x < u.bbox.left || x > u.bbox.left + u.bbox.width) continue;
          ctx.strokeStyle = eventColour(e.code, theme);
          ctx.beginPath();
          ctx.moveTo(x, top);
          ctx.lineTo(x, top + height);
          ctx.stroke();
        }
        ctx.restore();
      },
    },
  };
}

const timeOfDay = (seconds: number) => new Date(seconds * 1000).toLocaleTimeString("en-GB");

function formatValue(v: number | null, unit: string, flags: boolean): string {
  if (v == null) return "–";
  if (flags) return v ? "on" : "off";
  return unit === "speed" ? v.toFixed(2) : `${v} ${unit}`;
}

function options(props: ChartProps): uPlot.Options {
  const { style, series, theme, width, syncKey, events } = props;
  const flags = style.kind === "flags";
  const base = { stroke: theme.axis, grid: { stroke: theme.grid, width: 1 }, ticks: { stroke: theme.grid, width: 1 }, font: `11px ${theme.mono}` };
  // One y scale (and axis) per unit, so fps and kbit/s don't share a range.
  const units = [...new Set(series.map((s) => s.unit))];
  const scales: uPlot.Scales = { x: { time: true } };
  for (const unit of units) scales[unit] = style.range ? { range: style.range } : { auto: true };
  const yAxes: uPlot.Axis[] = units.map((unit, i) => ({
    ...base,
    scale: unit,
    side: i === 0 ? 3 : 1,
    size: i === 0 ? 68 : 84,
    grid: i === 0 ? base.grid : { show: false },
    values: (_u, ticks) => ticks.map((v) => (flags ? (v === 1 ? "on" : v === 0 ? "off" : "") : unit === "speed" ? `${v}` : `${v} ${unit}`)),
    splits: flags ? () => [0, 1] : undefined,
  }));
  return {
    width,
    height: flags ? FLAGS_HEIGHT : LINE_HEIGHT,
    cursor: { sync: { key: syncKey }, points: { size: 6 } },
    legend: { live: true },
    scales,
    axes: [{ ...base, space: 90, values: (_u, ticks) => ticks.map((t) => timeOfDay(t).slice(0, 5 + (ticks.length > 1 && (ticks[1] ?? 0) - (ticks[0] ?? 0) < 60 ? 3 : 0))) }, ...yAxes],
    series: [
      { value: (_u, v) => (v == null ? "–" : timeOfDay(v)) },
      ...series.map((s, i) => {
        const seriesColour = theme.series[i % theme.series.length] ?? theme.text;
        const colour = flags && style.alarm ? (i === 0 ? theme.danger : theme.warn) : seriesColour;
        return {
          label: s.name,
          scale: s.unit,
          stroke: colour,
          width: 1.5,
          fill: flags ? `${colour}33` : undefined,
          paths: flags ? uPlot.paths.stepped?.({ align: 1 }) : undefined,
          value: (_u: uPlot, v: number | null) => formatValue(v, s.unit, flags),
        };
      }),
    ],
    plugins: [eventMarkers(events, theme)],
  };
}

/** One uPlot chart. Rebuilt when its shape or theme changes; otherwise only its data updates. */
export function Chart(props: ChartProps) {
  const host = useRef<HTMLDivElement>(null);
  const plot = useRef<uPlot | null>(null);
  const shape = `${props.series.map((s) => s.name).join(",")}|${props.width}|${JSON.stringify(props.theme)}|${props.events.length}`;
  const data: uPlot.AlignedData = [props.t, ...props.series.map((s) => s.values)];

  useEffect(() => {
    if (!host.current || props.width <= 0) return;
    plot.current = new uPlot(options(props), data, host.current);
    plot.current.setScale("x", { min: props.xRange[0], max: props.xRange[1] });
    return () => {
      plot.current?.destroy();
      plot.current = null;
    };
    // Rebuild only when the shape changes; data changes go through setData below.
  }, [shape]);

  useEffect(() => {
    const p = plot.current;
    if (!p) return;
    p.batch(() => {
      p.setData(data, false);
      p.setScale("x", { min: props.xRange[0], max: props.xRange[1] });
    });
  });

  return <div ref={host} class="chart" />;
}
