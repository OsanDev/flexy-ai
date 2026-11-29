const CACHE_NAME = "flexy-ai-shell-v1";
const CORE_ASSETS = [
  "/manifest.webmanifest",
  "/icons/flexy-icon-192.svg",
  "/icons/flexy-icon-512.svg",
  "/icons/flexy-maskable-512.svg",
];

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    const response = await fetch("/index.html", { cache: "reload" });
    if (!response.ok) throw new Error("Unable to cache the FLEXY AI app shell.");
    await cache.put("/index.html", response.clone());
    const html = await response.text();
    const assets = Array.from(html.matchAll(/(?:src|href)=["']([^"']+)["']/g), (match) => match[1])
      .filter((asset) => asset.startsWith("/assets/"));
    await cache.addAll([...new Set([...CORE_ASSETS, ...assets])]);
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys.filter((key) => key.startsWith("flexy-ai-shell-") && key !== CACHE_NAME)
      .map((key) => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;

  // Never cache authenticated APIs, uploaded media, render jobs, or exports.
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/media/") ||
      url.pathname.startsWith("/renders/")) return;

  if (request.mode === "navigate") {
    event.respondWith((async () => {
      try {
        const response = await fetch(request);
        if (response.ok) {
          const cache = await caches.open(CACHE_NAME);
          await cache.put("/index.html", response.clone());
        }
        return response;
      } catch {
        return (await caches.match("/index.html")) || Response.error();
      }
    })());
    return;
  }

  if (url.pathname.startsWith("/assets/") || url.pathname.startsWith("/icons/") ||
      url.pathname === "/manifest.webmanifest") {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      const cached = await cache.match(request);
      if (cached) return cached;
      const response = await fetch(request);
      if (response.ok) await cache.put(request, response.clone());
      return response;
    })());
  }
});
