/**
 * Offline shell cache.
 *
 * Rural connectivity is a first-class constraint for this project: a farmer at
 * a village shop on a 2G link should still be able to open the app and read
 * the plan they already have. So the *shell* is cached and served
 * cache-first, while every `/api/` call goes to the network and is never
 * cached — a stale price or a stale forecast is worse than no answer, and the
 * whole point of the system is that its numbers are current and traceable.
 */

const VERSION = "agrisense-v2026.1.4";
const SHELL = [
  "./",
  "./index.html",
  "./styles.css",
  "./js/app.js",
  "./js/api.js",
  "./js/chat.js",
  "./js/trace.js",
  "./js/panels.js",
  "./js/markdown.js",
  "./js/i18n.js",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(VERSION)
      // addAll is atomic: one missing file would reject the whole install and
      // leave no cache at all, so each file is added independently.
      .then((cache) => Promise.allSettled(SHELL.map((path) => cache.add(path))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((key) => key !== VERSION).map((key) => caches.delete(key)))
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  // Live data always comes from the network. Never cached, never served stale.
  if (url.pathname.startsWith("/api/")) return;

  event.respondWith(
    caches.match(request).then((hit) => {
      if (hit) {
        // Refresh in the background so the next load is current.
        event.waitUntil(
          fetch(request)
            .then((response) => {
              if (response.ok) return caches.open(VERSION).then((c) => c.put(request, response));
            })
            .catch(() => {})
        );
        return hit;
      }
      return fetch(request)
        .then((response) => {
          if (response.ok) {
            const copy = response.clone();
            event.waitUntil(caches.open(VERSION).then((c) => c.put(request, copy)));
          }
          return response;
        })
        .catch(() =>
          caches.match("./index.html").then(
            (shell) =>
              shell ||
              new Response("Agrisense is offline and has nothing cached yet.", {
                status: 503,
                headers: { "Content-Type": "text/plain; charset=utf-8" },
              })
          )
        );
    })
  );
});
