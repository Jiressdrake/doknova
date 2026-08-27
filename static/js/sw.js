self.addEventListener("install", (event) => {
    self.skipWaiting();
});

self.addEventListener("activate", (event) => {
    event.waitUntil(self.clients.claim());
});

// No caching strategy: this service worker exists solely to satisfy PWA
// installability criteria (a registered SW with a fetch handler).
self.addEventListener("fetch", (event) => {
    event.respondWith(fetch(event.request));
});
