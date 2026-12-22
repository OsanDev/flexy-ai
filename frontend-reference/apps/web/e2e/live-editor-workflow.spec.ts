import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFileSync, unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

async function verifyRegisteredAccount(page: import("@playwright/test").Page, email: string) {
  const outbox = process.env.FLEXY_TEST_EMAIL_OUTBOX;
  if (!outbox) throw new Error("FLEXY_TEST_EMAIL_OUTBOX must be configured for live browser tests.");
  let token = "";
  await expect.poll(() => {
    try {
      const lines = readFileSync(outbox, "utf8").split("\\n").filter(Boolean);
      const message = lines.map((line) => JSON.parse(line) as { recipient: string; token: string }).find((item) => item.recipient === email);
      token = message?.token ?? "";
    } catch { token = ""; }
    return token;
  }, { timeout: 10_000 }).not.toBe("");
  const api = process.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
  const verified = await page.request.post(api + "/api/auth/verify", {
    data: { token },
    headers: { origin: "http://127.0.0.1:4173" },
  });
  expect(verified.status()).toBe(200);
  await page.getByRole("button", { name: /sign in/i }).click();
  await expect(page.getByText(email)).toBeVisible();
}

test("live browser workflow: register, upload media, edit timeline and download real MP4", async ({ page }) => {
  test.setTimeout(120_000);
  const email = `live-e2e-${Date.now()}@example.test`;
  const password = "flexy-live-e2e-password-2026";
  const source = join(tmpdir(), `flexy-live-source-${Date.now()}.webm`);
  let uploadedMediaId = "";
  let latestRenderStatus: { status: string; error?: string | null } | null = null;
  let sourceMediaResponse: { status: number; contentType: string | null; contentRange: string | null; disposition: string | null } | null = null;

  execFileSync("ffmpeg", [
    "-hide_banner", "-loglevel", "error", "-y",
    "-f", "lavfi", "-i", "testsrc2=size=640x360:rate=24:duration=2",
    "-c:v", "libvpx", "-deadline", "realtime", "-cpu-used", "8", "-b:v", "700k", source,
  ], { stdio: "pipe", timeout: 30_000 });

  try {
    page.on("response", async (response) => {
      if (response.request().method() === "GET" && new URL(response.url()).pathname.startsWith("/api/media/")) {
        sourceMediaResponse = { status: response.status(), contentType: response.headers()["content-type"] ?? null,
          contentRange: response.headers()["content-range"] ?? null, disposition: response.headers()["content-disposition"] ?? null };
      }
      if (response.request().method() === "GET" && new URL(response.url()).pathname.startsWith("/api/renders/") && !new URL(response.url()).pathname.endsWith("/download")) {
        latestRenderStatus = await response.json().catch(() => null) as { status: string; error?: string | null } | null;
      }
      if (response.request().method() === "POST" && new URL(response.url()).pathname.endsWith("/media")) {
        const payload = await response.json().catch(() => null) as { id?: string } | null;
        if (payload?.id) uploadedMediaId = payload.id;
      }
    });

    await page.goto("/");
    await expect(page.getByRole("heading", { name: "Sign in to continue" })).toBeVisible();
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill(password);
    await page.getByRole("button", { name: /create account/i }).click();
    await verifyRegisteredAccount(page, email);

    await page.getByLabel("New project name").fill("Live MP4 verification");
    await page.getByRole("button", { name: /create project/i }).click();
    await expect(page.getByText("Project workspace")).toBeVisible();

    await page.locator('input[type="file"]').setInputFiles(source);
    await expect(page.getByText("Imported 1 of 1 files.")).toBeVisible({ timeout: 30_000 });
    await page.getByLabel("Video / image asset").selectOption({ index: 1 });
    await page.getByRole("button", { name: "Add video clip +" }).click();
    await expect(page.locator(".track-clip.video")).toHaveCount(1);
    await expect(page.getByText("All changes saved")).toBeVisible({ timeout: 20_000 });

    // Prove the cloud-saved timeline survives a fresh app load and project reopen.
    await page.reload();
    await expect(page.getByText(email)).toBeVisible();
    await expect(page.getByRole("button", { name: "Open project" })).toBeVisible();
    await page.getByRole("button", { name: "Open project" }).click();
    await expect(page.getByText("Project workspace")).toBeVisible();
    await expect(page.locator(".track-clip.video")).toHaveCount(1, { timeout: 20_000 });
    await expect(page.getByText("All changes saved")).toBeVisible({ timeout: 20_000 });

    // Exercise real timeline edits through the same review-and-apply flow used by the editor.
    await expect(page.getByRole("region", { name: "Timeline playback preview" })).toBeVisible();
    const previewVideo = page.locator(".playback-preview video");
    await expect(previewVideo).toBeVisible();
    await expect.poll(() => previewVideo.evaluate((element) => (element as HTMLVideoElement).readyState), {
      message: "Uploaded preview video must reach HAVE_CURRENT_DATA before playback is tested",
      timeout: 15_000,
    }).toBeGreaterThanOrEqual(2).catch(async (cause) => {
      const mediaState = await previewVideo.evaluate((element) => {
        const video = element as HTMLVideoElement;
        return { readyState: video.readyState, networkState: video.networkState, errorCode: video.error?.code ?? null,
          errorMessage: video.error?.message ?? null, currentSrc: video.currentSrc, src: video.src,
          videoWidth: video.videoWidth, videoHeight: video.videoHeight, duration: video.duration };
      });
      throw new Error(`Preview media diagnostics: ${JSON.stringify({ mediaState, sourceMediaResponse })}. Original assertion: ${String(cause)}`);
    });
    await page.getByRole("button", { name: "Play", exact: true }).click();
    await expect.poll(async () => previewVideo.evaluate((element) => {
      const video = element as HTMLVideoElement;
      return { paused: video.paused, readyState: video.readyState, error: video.error?.message ?? null, currentSrc: video.currentSrc };
    }), { message: "Preview video did not enter active playback", timeout: 8_000 }).toMatchObject({ paused: false });
    await expect(page.getByRole("button", { name: "Pause", exact: true })).toBeVisible();
    await page.getByRole("button", { name: "Pause", exact: true }).click();
    await expect(page.getByLabel("Preview seek")).toBeVisible();

    await page.getByRole("textbox", { name: "Editing command" }).fill("trim first 0.25 seconds then move clip 1 to 0.5 seconds");
    await page.getByRole("button", { name: "Create edit plan" }).click();
    await expect(page.getByText("Prepared 2 ordered step(s) with 2 edit(s).")).toBeVisible();
    await page.getByRole("button", { name: "Apply edits" }).click();
    await expect(page.getByText("All changes saved")).toBeVisible({ timeout: 20_000 });
    await page.locator("details.graph-preview").locator("summary").click();
    const generatedGraph = await page.locator("details.graph-preview pre").innerText();
    const editedClip = JSON.parse(generatedGraph).clips[0] as { source_start: number; duration: number; timeline_start: number };
    expect(editedClip.source_start).toBeCloseTo(0.25, 2);
    expect(editedClip.duration).toBeCloseTo(1.75, 2);
    expect(editedClip.timeline_start).toBeCloseTo(0.5, 2);

    // Prove the applied edit values survive a second, fresh app load.
    await page.reload();
    await expect(page.getByText(email)).toBeVisible();
    await expect(page.getByRole("button", { name: "Open project" })).toBeVisible();
    await page.getByRole("button", { name: "Open project" }).click();
    await expect(page.getByText("Project workspace")).toBeVisible();
    await expect(page.locator(".track-clip.video")).toHaveCount(1, { timeout: 20_000 });
    await expect(page.getByText("All changes saved")).toBeVisible({ timeout: 20_000 });
    await page.locator("details.graph-preview").locator("summary").click();
    const reopenedGraph = JSON.parse(await page.locator("details.graph-preview pre").innerText());
    const reopenedClip = reopenedGraph.clips[0] as { source_start: number; duration: number; timeline_start: number };
    expect(reopenedClip.source_start).toBeCloseTo(0.25, 2);
    expect(reopenedClip.duration).toBeCloseTo(1.75, 2);
    expect(reopenedClip.timeline_start).toBeCloseTo(0.5, 2);

    await expect.poll(() => uploadedMediaId).not.toBe("");
    await page.getByRole("button", { name: "Advanced JSON" }).click();
    await page.getByLabel("Render graph (JSON)").fill(JSON.stringify({
      clips: [{ media_id: uploadedMediaId, source_start: 0, duration: 1, timeline_start: 0 }],
      audio_clips: [], captions: [], width: 640, height: 360, frame_rate: 24, video_bitrate: "2M",
    }));
    await expect(page.getByRole("button", { name: "Start export" })).toBeEnabled({ timeout: 20_000 });
    await page.getByRole("button", { name: "Start export" }).click();
    await expect.poll(() => latestRenderStatus?.status === "completed" ? "completed" : latestRenderStatus ? JSON.stringify(latestRenderStatus) : "pending", { timeout: 60_000 }).toBe("completed");
    await expect(page.getByRole("button", { name: "Download MP4" })).toBeVisible({ timeout: 10_000 });

    const downloadPromise = page.waitForEvent("download");
    await page.getByRole("button", { name: "Download MP4" }).click();
    const download = await downloadPromise;
    const path = await download.path();
    expect(path).toBeTruthy();
    const bytes = readFileSync(path!);
    expect(bytes.byteLength).toBeGreaterThan(1_000);
    expect(bytes.toString("ascii", 4, 8)).toBe("ftyp");

    // A valid MP4 container header is not enough: verify that the downloaded
    // artifact contains a decodable video stream and a real duration.
    const probe = JSON.parse(execFileSync("ffprobe", [
      "-v", "error",
      "-select_streams", "v:0",
      "-show_entries", "stream=codec_name,width,height",
      "-show_entries", "format=duration",
      "-of", "json",
      path!,
    ], { encoding: "utf8", timeout: 15_000 })) as {
      streams?: Array<{ codec_name?: string; width?: number; height?: number }>;
      format?: { duration?: string };
    };
    expect(probe.streams?.length).toBeGreaterThan(0);
    expect(probe.streams?.[0]?.codec_name).toBe("h264");
    expect(probe.streams?.[0]?.width).toBeGreaterThan(0);
    expect(probe.streams?.[0]?.height).toBeGreaterThan(0);
    expect(Number(probe.format?.duration)).toBeGreaterThan(0.8);
  } finally {
    // The runner is ephemeral; remove the generated fixture after the browser flow.
    try { unlinkSync(source); } catch {}
  }
});
