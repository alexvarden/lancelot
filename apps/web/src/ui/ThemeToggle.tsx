import { useEffect, useState } from "preact/hooks";

type Theme = "system" | "dark" | "light";
const KEY = "lancelot-theme";
const ORDER: Theme[] = ["system", "dark", "light"];

function stored(): Theme {
  try {
    const value = localStorage.getItem(KEY);
    return value === "dark" || value === "light" ? value : "system";
  } catch {
    return "system";
  }
}

/** Cycles system → dark → light; remembers the choice in this browser. */
export function ThemeToggle() {
  const [theme, setTheme] = useState<Theme>(stored);
  useEffect(() => {
    const root = document.documentElement;
    if (theme === "system") root.removeAttribute("data-theme");
    else root.setAttribute("data-theme", theme);
    try {
      localStorage.setItem(KEY, theme);
    } catch {
      // Private mode or blocked storage: the choice just isn't remembered.
    }
  }, [theme]);
  const next = ORDER[(ORDER.indexOf(theme) + 1) % ORDER.length] ?? "system";
  return (
    <button class="btn btn-quiet theme" onClick={() => setTheme(next)} aria-label={`Theme: ${theme}. Switch to ${next}`}>
      {theme === "system" ? "Auto" : theme === "dark" ? "Dark" : "Light"}
    </button>
  );
}
