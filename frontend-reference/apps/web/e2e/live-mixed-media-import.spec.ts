import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

test("live browser workflow: import video, audio and image assets into a project", async ({ page }) => {
  test.setTimeout(90_000);
  const stamp = Date.now();
  const email = `media-library-${stamp}@example.test`;
  const password = "flexy-media-library-password-2026";
  const video = join(tmpdir(), `jodivk-video-${stamp}.webm`);
  const audio = join(tmpdir(), `jodivk-audio-${stamp}.wav`);
  const image = join(tmpdir(), `jodivk-image-${stamp}.png`);

  execFileSync("ffmpeg", [
    "-hide_banner", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=1.5",
    "-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8", video,
  ], { stdio: "pipe", timeout: 30_000 });
  execFileSync("ffmpeg", [
    "-hide_banner", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5",
    "-c:a", "pcm_s16le", audio,
  ], { stdio: "pipe", timeout: 30_000 });
  execFileSync("ffmpeg", [
    "-hide_banner", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "color=c=blue:s=160x90",
    "-frames:v", "1", image,
  ], { stdio: "pipe", timeout: 30_000 });

  try {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Sign in to continue" })).toBeVisible();
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button", { name: /create account/i }).click();
    await expect(page.getByText(email)).toBeVisible();

    await page.getByLabel("New project name").fill("Mixed media import acceptance");
    await page.getByRole("button", { name: /create project/i }).click();
    await expect(page.getByText("Project workspace")).toBeVisible();

    await page.locator('input[type="file"]').setInputFiles([video, audio, image]);
    await expect(page.getByText("Imported 3 of 3 files.")).toBeVisible({ timeout: 45_000 });

    // Assert against asset-library cards; filenames also appear in the
    // intelligence panel and the visual-asset dropdown.
    for (const filename of [
      `jodivk-video-${stamp}.webm`,
      `jodivk-audio-${stamp}.wav`,
      `jodivk-image-${stamp}.png`,
    ]) {
      const assetCard = page.locator(".asset-grid > article.asset-card").filter({ has: page.locator("strong").filter({ hasText: new RegExp(`^${filename.replace(/[.*+?^${}()|[\\]\\\\]/g, "\\\\const assetCard = page.getByRole("article").filter({ hasText: filename });")}import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

test("live browser workflow: import video, audio and image assets into a project", async ({ page }) => {
  test.setTimeout(90_000);
  const stamp = Date.now();
  const email = `media-library-${stamp}@example.test`;
  const password = "flexy-media-library-password-2026";
  const video = join(tmpdir(), `jodivk-video-${stamp}.webm`);
  const audio = join(tmpdir(), `jodivk-audio-${stamp}.wav`);
  const image = join(tmpdir(), `jodivk-image-${stamp}.png`);

  execFileSync("ffmpeg", [
    "-hide_banner", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "testsrc2=size=320x180:rate=24:duration=1.5",
    "-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8", video,
  ], { stdio: "pipe", timeout: 30_000 });
  execFileSync("ffmpeg", [
    "-hide_banner", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "sine=frequency=440:duration=1.5",
    "-c:a", "pcm_s16le", audio,
  ], { stdio: "pipe", timeout: 30_000 });
  execFileSync("ffmpeg", [
    "-hide_banner", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "color=c=blue:s=160x90",
    "-frames:v", "1", image,
  ], { stdio: "pipe", timeout: 30_000 });

  try {
    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Sign in to continue" })).toBeVisible();
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button", { name: /create account/i }).click();
    await expect(page.getByText(email)).toBeVisible();

    await page.getByLabel("New project name").fill("Mixed media import acceptance");
    await page.getByRole("button", { name: /create project/i }).click();
    await expect(page.getByText("Project workspace")).toBeVisible();

    await page.locator('input[type="file"]').setInputFiles([video, audio, image]);
    await expect(page.getByText("Imported 3 of 3 files.")).toBeVisible({ timeout: 45_000 });

    // Assert against asset-library cards; filenames also appear in the
    // intelligence panel and the visual-asset dropdown.
    for (const filename of [
      `jodivk-video-${stamp}.webm`,
      `jodivk-audio-${stamp}.wav`,
      `jodivk-image-${stamp}.png`,
    ]) {
      ) }) });
      await expect(assetCard).toHaveCount(1);
      await expect(assetCard.getByRole("strong")).toHaveText(filename);
    }

    // The video and image assets must be available to the visual timeline selector.
    const visualAssetPicker = page.getByLabel("Video / image asset");
    await expect(visualAssetPicker.locator("option")).toHaveCount(3);
    await visualAssetPicker.selectOption({ label: `jodivk-video-${stamp}.webm` });
    await page.getByRole("button", { name: "Add video clip +" }).click();
    await expect(page.locator(".track-clip.video")).toHaveCount(1);
    await expect(page.getByText("All changes saved")).toBeVisible({ timeout: 20_000 });
  } finally {
    for (const path of [video, audio, image]) {
      try { unlinkSync(path); } catch {}
    }
  }
});
