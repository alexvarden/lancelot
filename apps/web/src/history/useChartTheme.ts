import { useEffect, useState } from "preact/hooks";

export interface ChartTheme {
  series: string[];
  danger: string;
  warn: string;
  grid: string;
  axis: string;
  text: string;
  mono: string;
}

const SERIES_TOKENS = ["--series-1", "--series-2", "--series-3", "--series-4"];

function read(): ChartTheme {
  const style = getComputedStyle(document.documentElement);
  const token = (name: string) => style.getPropertyValue(name).trim();
  return {
    series: SERIES_TOKENS.map(token),
    danger: token("--danger"),
    warn: token("--warn"),
    grid: token("--border"),
    axis: token("--text-muted"),
    text: token("--text"),
    mono: token("--font-mono"),
  };
}

/**
 * Chart colours from the design tokens. Canvas can't use CSS variables, so they're read once and
 * re-read when the theme changes (the toggle or the system setting).
 */
export function useChartTheme(): ChartTheme {
  const [theme, setTheme] = useState(read);
  useEffect(() => {
    const update = () => setTheme(read());
    const observer = new MutationObserver(update);
    observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    const media = matchMedia("(prefers-color-scheme: light)");
    media.addEventListener("change", update);
    return () => {
      observer.disconnect();
      media.removeEventListener("change", update);
    };
  }, []);
  return theme;
}
