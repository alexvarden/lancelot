import { type Page, expect, test } from "@playwright/test";

const tracks = (page: Page) => page.locator(".row", { hasText: "Tracks" }).locator("dd");

async function takeControl(page: Page) {
  await page.goto("/");
  await expect(page.getByRole("button", { name: "Take control" })).toBeEnabled();
  await page.getByRole("button", { name: "Take control" }).click();
  await expect(page.getByRole("button", { name: "Release control" })).toBeVisible();
}

test("drive with the joystick, release and the robot stops", async ({ page }) => {
  await takeControl(page);
  const pad = page.getByRole("application", { name: /Drive joystick/ });
  const box = await pad.boundingBox();
  if (!box) throw new Error("joystick not laid out");
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;

  await page.mouse.move(cx, cy);
  await page.mouse.down();
  await page.mouse.move(cx, box.y - 40, { steps: 5 }); // past the edge: clamped to full forward
  await expect(tracks(page)).toHaveText("0.60 / 0.60"); // straight is capped at max_speed
  await page.mouse.up();
  await expect(tracks(page)).toHaveText("0.00 / 0.00", { timeout: 1000 });
});

test("stop latches until cleared", async ({ page }) => {
  await takeControl(page);
  await page.getByRole("button", { name: "Stop", exact: true }).click();
  await expect(page.getByText("Stopped")).toBeVisible();
  await expect(page.getByRole("application", { name: /Drive joystick/ })).toHaveAttribute("aria-disabled", "true");
  await page.getByRole("button", { name: "Clear stop" }).click();
  await expect(page.getByRole("button", { name: "Stop", exact: true })).toBeVisible();
});

test("a second viewer watches while someone else drives", async ({ page, browser }) => {
  await takeControl(page);
  const other = await browser.newPage();
  await other.goto("/");
  await expect(other.getByText("Someone else is driving. You're watching.")).toBeVisible();
  await expect(other.getByRole("application", { name: /Drive joystick/ })).toHaveAttribute("aria-disabled", "true");
  await other.close();
});
