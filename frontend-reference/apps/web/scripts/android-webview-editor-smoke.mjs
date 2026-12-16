import { chromium, expect } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { readFileSync, unlinkSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const email = `android-ci-${Date.now()}@example.test`;
const source = join(tmpdir(), `jodivk-${Date.now()}.webm`);
let mediaId = "";
let render = null;
execFileSync("ffmpeg", ["-hide_banner","-loglevel","error","-y","-f","lavfi","-i","testsrc2=size=640x360:rate=24:duration=2","-c:v","libvpx","-deadline","realtime","-cpu-used","8",source], {stdio:"pipe"});
let browser;
try {
  browser = await chromium.connectOverCDP("http://127.0.0.1:9222");
  const page = browser.contexts()[0]?.pages().find(p => p.url().startsWith("https://localhost"));
  if (!page) throw new Error("Packaged Capacitor WebView is not available through DevTools");
  page.on("response", async r => {
    try {
      const u = new URL(r.url());
      if (r.request().method()==="POST" && u.pathname.endsWith("/media")) mediaId = (await r.json()).id || mediaId;
      if (r.request().method()==="GET" && u.pathname.startsWith("/api/renders/") && !u.pathname.endsWith("/download")) render = await r.json();
    } catch {}
  });
  await expect(page.getByRole("heading",{name:"Sign in to continue"})).toBeVisible({timeout:30000});
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("jodivk-android-ci-password-2026");
  await page.getByRole("button",{name:/create account/i}).click();
  await expect(page.getByText(email)).toBeVisible({timeout:30000});
  await page.getByLabel("New project name").fill("Android editor acceptance");
  await page.getByRole("button",{name:/create project/i}).click();
  await expect(page.getByText("Project workspace")).toBeVisible({timeout:30000});
  const mediaBase64 = readFileSync(source).toString("base64");
  await page.locator('input[type="file"]').evaluate((input, encoded) => {
    const raw = atob(encoded);
    const bytes = Uint8Array.from(raw, ch => ch.charCodeAt(0));
    const file = new File([bytes], "android-fixture.webm", { type: "video/webm" });
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    input.dispatchEvent(new Event("change", { bubbles: true }));
  }, mediaBase64);
  await expect(page.getByText("Imported 1 of 1 files.")).toBeVisible({timeout:45000});
  await page.getByLabel("Video / image asset").selectOption({index:1});
  await page.getByRole("button",{name:"Add video clip +"}).click();
  await expect(page.locator(".track-clip.video")).toHaveCount(1);
  await expect(page.getByText("All changes saved")).toBeVisible({timeout:30000});
  await page.getByRole("textbox",{name:"Editing command"}).fill("trim first 0.25 seconds then move clip 1 to 0.5 seconds");
  await page.getByRole("button",{name:"Create edit plan"}).click();
  await expect(page.getByText("Prepared 2 ordered step(s) with 2 edit(s).")).toBeVisible();
  await page.getByRole("button",{name:"Apply edits"}).click();
  await expect(page.getByText("All changes saved")).toBeVisible({timeout:30000});
  await page.locator("details.graph-preview summary").click();
  let graph = JSON.parse(await page.locator("details.graph-preview pre").innerText());
  expect(graph.clips[0].source_start).toBeCloseTo(0.25,2);
  expect(graph.clips[0].duration).toBeCloseTo(1.75,2);
  expect(graph.clips[0].timeline_start).toBeCloseTo(0.5,2);
  await page.reload();
  await expect(page.getByText(email)).toBeVisible({timeout:30000});
  await page.getByRole("button",{name:"Open project"}).click();
  await expect(page.getByText("Project workspace")).toBeVisible({timeout:30000});
  await expect(page.locator(".track-clip.video")).toHaveCount(1);
  await page.locator("details.graph-preview summary").click();
  graph = JSON.parse(await page.locator("details.graph-preview pre").innerText());
  expect(graph.clips[0].source_start).toBeCloseTo(0.25,2);
  expect(graph.clips[0].timeline_start).toBeCloseTo(0.5,2);
  await expect.poll(()=>mediaId).not.toBe("");
  await page.getByRole("button",{name:"Advanced JSON"}).click();
  await page.getByLabel("Render graph (JSON)").fill(JSON.stringify({clips:[{media_id:mediaId,source_start:0,duration:1,timeline_start:0}],audio_clips:[],captions:[],width:640,height:360,frame_rate:24,video_bitrate:"2M"}));
  await page.getByRole("button",{name:"Start export"}).click();
  await expect.poll(()=>render?.status==="completed"?"completed":render?JSON.stringify(render):"pending",{timeout:90000}).toBe("completed");
  await page.getByRole("button",{name:"Download MP4"}).click();
  const encodedMp4 = await page.evaluate(async (renderId) => {
    const response = await fetch("/api/renders/" + renderId + "/download", { credentials: "include" });
    if (!response.ok) throw new Error("MP4 download returned HTTP " + response.status);
    const bytes = new Uint8Array(await response.arrayBuffer());
    let binary = "";
    for (let offset = 0; offset < bytes.length; offset += 0x8000) binary += String.fromCharCode(...bytes.subarray(offset, offset + 0x8000));
    return btoa(binary);
  }, render.id);
  const path = join(tmpdir(), "jodivk-android-export-" + Date.now() + ".mp4");
  const bytes = Buffer.from(encodedMp4, "base64");
  await import("node:fs").then(({writeFileSync}) => writeFileSync(path, bytes));
  expect(bytes.toString("ascii",4,8)).toBe("ftyp");
  const probe=JSON.parse(execFileSync("ffprobe",["-v","error","-select_streams","v:0","-show_entries","stream=codec_name","-show_entries","format=duration","-of","json",path],{encoding:"utf8"}));
  expect(probe.streams?.[0]?.codec_name).toBe("h264");
  expect(Number(probe.format?.duration)).toBeGreaterThan(0.8);
  console.log("PASS: Android WebView registration, upload, timeline editing, persistence and real MP4 export");
} finally {
  try { unlinkSync(source); } catch {}
  if (browser) await browser.close();
}
