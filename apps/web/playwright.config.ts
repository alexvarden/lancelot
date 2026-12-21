import { defineConfig, devices } from "@playwright/test";

const PORT = 8010;

/**
 * Main journeys at phone size, in Chromium and WebKit, against the real robot server on fake
 * hardware serving the built UI (`make e2e` builds first). No video server runs, so the video
 * pane shows its "lost" state; control and telemetry are real.
 */
export default defineConfig({
  testDir: "e2e",
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [["list"], ["html", { open: "never" }]] : "list",
  use: { baseURL: `http://127.0.0.1:${PORT}`, trace: "retain-on-failure" },
  projects: [
    { name: "phone-chromium", use: { ...devices["Pixel 7"] } },
    { name: "phone-webkit", use: { ...devices["iPhone 14"] } },
  ],
  webServer: {
    command: `cd ../.. && LANCELOT_CONFIG_PATH=config/robot.dev.toml LANCELOT_WEB_DIR=apps/web/dist LANCELOT_PORT=${PORT} uv run lancelot-robot`,
    url: `http://127.0.0.1:${PORT}/api/health`,
    reuseExistingServer: false,
    timeout: 60_000,
  },
});
