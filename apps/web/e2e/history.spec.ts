import { expect, test } from "@playwright/test";

test("history page draws the robot's channels and doesn't overflow", async ({ page }) => {
  await page.goto("/#/history");
  await expect(page.getByRole("heading", { name: "Track speeds (applied)" })).toBeVisible();
  // No CPU sensor on the Mac, so no CPU chart; the dev config has fake range and line sensors.
  await expect(page.getByRole("heading", { name: "Stop, control and obstacle" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Distance ahead (ultrasonic)" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Line sensors" })).toBeVisible();
  await expect(page.getByRole("region", { name: "Latest readings" }).getByText("range.distance_m")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Link round trip (this browser)" })).toBeVisible({ timeout: 5000 });
  // On fakes: tracks, joints, stop and control, link (no CPU, power or video readers on the Mac).
  expect(await page.locator(".chart canvas").count()).toBeGreaterThanOrEqual(4);
  const overflow = await page.evaluate(() =>
    Math.max(0, ...[...document.querySelectorAll(".history *")].map((e) => Math.ceil(e.getBoundingClientRect().right - innerWidth))),
  );
  expect(overflow).toBe(0);
});
