import { expect, test } from "@playwright/test";

test("production app exposes an installable PWA shell and offline app frame", async ({ page, context }) => {
  await page.goto("/");

  const manifest = await page.evaluate(async () => {
    const link = document.querySelector<HTMLLinkElement>('link[rel="manifest"]');
    if (!link?.href) throw new Error("PWA manifest link is missing.");
    const response = await fetch(link.href);
    if (!response.ok) throw new Error("PWA manifest could not be loaded.");
    return response.json();
  });

  expect(manifest.name).toBe("FLEXY AI");
  expect(manifest.short_name).toBe("FLEXY");
  expect(manifest.display).toBe("standalone");
  expect(manifest.start_url).toBe("/");
  expect(manifest.icons).toEqual(expect.arrayContaining([
    expect.objectContaining({ sizes: "192x192", purpose: "any" }),
    expect.objectContaining({ sizes: "512x512", purpose: "any" }),
    expect.objectContaining({ sizes: "512x512", purpose: "maskable" }),
  ]));

  const iconStatuses = await page.evaluate(async (icons: Array<{ src: string }>) => Promise.all(
    icons.map(async (icon) => (await fetch(icon.src)).status),
  ), manifest.icons);
  expect(iconStatuses.every((status) => status === 200)).toBeTruthy();

  await page.waitForFunction(async () => {
    const registration = await navigator.serviceWorker.getRegistration("/");
    return Boolean(registration?.active);
  });
  await page.reload();
  await page.waitForFunction(() => Boolean(navigator.serviceWorker.controller));

  await context.setOffline(true);
  await page.reload();
  await expect(page.locator("#root > *").first()).toBeVisible();
});
