const CACHE_NAME = "local-italian-tutor-v39a";

const STATIC_ASSETS = [
  "/app/",
  "/app/index.html",
  "/app/manifest.json",
  "/app/pwa.js",
  "/app/icon-192.png",
  "/app/icon-512.png",
  "/app/apple-touch-icon.png"
];

function isStaticAppAsset(url) {
  return url.pathname.startsWith("/app/");
}

function isApiOrAudio(url) {
  const apiPrefixes = [
    "/chat",
    "/daily-coach",
    "/weak-point",
    "/reset-chat",
    "/transcribe",
    "/session-report",
    "/diagnostics",
    "/settings",
    "/memory",
    "/health",
    "/secure-audio",
    "/sessions",
    "/vocabulary",
    "/patente",
    "/progress",
    "/master",
    "/data",
    "/grammar",
    "/exam",
    "/import",
    "/analytics",
    "/package",
    "/voice",
    "/weekly-report",
    "/secure-image",
    "/migration",
    "/portfolio",
    "/profiles",
    "/onboarding",
    "/qa",
    "/version",
    "/system",
    "/app",
    "/charts",
    "/scenario",
    "/pronunciation",
    "/ocr",
    "/vector",
    "/journey",
    "/road-signs",
    "/smart-session",
    "/knowledge"
  ];

  return apiPrefixes.some((prefix) => url.pathname.startsWith(prefix));
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(STATIC_ASSETS).catch(() => Promise.resolve());
    })
  );

  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => {
      return Promise.all(
        keys
          .filter((key) => key !== CACHE_NAME)
          .map((key) => caches.delete(key))
      );
    })
  );

  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);

  if (event.request.method !== "GET") {
    return;
  }

  if (isApiOrAudio(url)) {
    event.respondWith(fetch(event.request));
    return;
  }

  if (isStaticAppAsset(url)) {
    event.respondWith(
      caches.match(event.request).then((cached) => {
        if (cached) {
          return cached;
        }

        return fetch(event.request).then((response) => {
          const responseClone = response.clone();

          caches.open(CACHE_NAME).then((cache) => {
            cache.put(event.request, responseClone);
          });

          return response;
        });
      })
    );
  }
});
