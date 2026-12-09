import { expect, test } from "@playwright/test";

test("production shell presents the FLEXY creative workspace, not the old harness", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("YOUR CREATIVE WORKSPACE")).toBeVisible();
  await expect(page.getByRole("heading", { name: /Make every frame feel intentional/i })).toBeVisible();
  await expect(page.locator("footer")).toHaveText("FLEXY AI · CREATE WITH CLARITY");
  await expect(page.getByText("VIDEO WORKFLOW TEST ENVIRONMENT")).toHaveCount(0);
  await expect(page.getByText("NOT A PRODUCTION EDITOR")).toHaveCount(0);
});
