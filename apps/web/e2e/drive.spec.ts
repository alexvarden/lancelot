import { expect, test } from "@playwright/test";

test("drive mode on a portrait phone: enter, take control, drive, release, exit", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Drive", exact: true }).click();
  const drive = page.getByRole("region", { name: "Drive mode" });
  await expect(drive).toBeVisible();
  await drive.getByRole("button", { name: "Take control" }).click();
  await expect(drive.getByRole("status", { name: /Distance ahead/ })).toBeVisible();

  const pad = drive.getByRole("application", { name: /Drive joystick/ });
  // Control is granted by the robot; wait for it before dragging (drive mode has no Release button).
  await expect(pad).toHaveAttribute("aria-disabled", "false");
  const box = await pad.boundingBox();
  if (!box) throw new Error("joystick not laid out");
  const tracks = drive.locator(".row", { hasText: "Tracks" }).locator("dd");
  await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width / 2, box.y - 40, { steps: 5 });
  await expect(tracks).toHaveText("0.60 / 0.60");
  await page.mouse.up();
  await expect(tracks).toHaveText("0.00 / 0.00", { timeout: 1000 });

  const offScreen = await page.evaluate(() =>
    [...document.querySelectorAll(".drive *")].filter((e) => !e.closest(".side-panel")).some((e) => {
      const r = e.getBoundingClientRect();
      return r.right > innerWidth + 1 || r.bottom > innerHeight + 1;
    }),
  );
  expect(offScreen).toBe(false);

  await drive.getByRole("button", { name: "Exit" }).click();
  await expect(page.getByRole("button", { name: "Drive", exact: true })).toBeVisible();
});
