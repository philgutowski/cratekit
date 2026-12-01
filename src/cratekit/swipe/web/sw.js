// The service worker: the app's own files kept on the phone, so the app opens
// with no connection. The shell is fetched from the Mac first, so a new version
// reaches the phone the next time it is online, and from the cache when the Mac
// does not answer. The routes under /api/ are never touched here: answers and
// the pack are the app's, held in its own storage.

const CACHE = "sift-shell-1";
const SHELL = [
  "./", "index.html", "app.css", "app.js", "api.js", "gesture.js", "outbox.js",
  "pack.js", "queue.js", "manifest.webmanifest", "icon-180.png", "icon-512.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE)
    .then((cache) => cache.addAll(SHELL.map((path) => new Request(path, { cache: "reload" }))))
    .then(() => self.skipWaiting()));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys()
    .then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin || url.pathname.startsWith("/api/")) return;
  event.respondWith(fetch(request).then((response) => {
    if (response.ok) {
      const copy = response.clone();
      caches.open(CACHE).then((cache) => cache.put(request, copy));
    }
    return response;
  }).catch(() => caches.match(request, { ignoreSearch: true })
    .then((hit) => hit || (request.mode === "navigate" ? caches.match("./") : undefined))
    .then((hit) => hit || Response.error())));
});
