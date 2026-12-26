const CACHE_NAME = "game2048-static-v160";
const STATIC_ASSETS = [
  "/",
  "/css/app.css",
  "/icon.svg",
  "/icon-192.png",
  "/icon-512.png",
  "/wechat-tip.jpg",
  "/manifest.json",
  "/privacy",
  "/terms",
  "/js/core.js",
  "/js/ai.js",
  "/js/ai_worker.js",
  "/js/sound.js",
  "/js/i18n.js",
  "/js/art.js",
  "/js/avatar.js",
  "/js/quests.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(STATIC_ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/admin") || url.pathname.startsWith("/downloads/")) return;

  // Versioned modular JS/CSS (?v=...) is immutable -> instant Cache-First (0ms repeat load!)
  if ((url.pathname.startsWith("/js/") || url.pathname.startsWith("/css/")) && url.searchParams.has("v")) {
    event.respondWith(
      caches.match(req).then((cached) => {
        if (cached) return cached;
        return fetch(req).then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(req, copy)).catch(() => {});
          }
          return res;
        }).catch(() => caches.match(req, { ignoreSearch: true }));
      })
    );
    return;
  }

  // Network-first for HTML & unversioned JS so updates arrive immediately; fallback to cache offline
  if (
    req.mode === "navigate" ||
    url.pathname === "/" ||
    url.pathname === "/index.html" ||
    url.pathname.startsWith("/js/")
  ) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(req, copy)).catch(() => {});
          }
          return res;
        })
        .catch(() =>
          caches.match(req).then((m) =>
            m ||
            caches.match(req, { ignoreSearch: true }).then((m2) =>
              m2 || (req.mode === "navigate" ? caches.match("/") : undefined)
            )
          )
        )
    );
    return;
  }

  event.respondWith(
    caches.match(req).then((cached) => cached || fetch(req))
  );
});
