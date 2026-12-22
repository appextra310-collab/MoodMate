// MoodMate service worker.
// Зөвхөн статик файл (CSS, icon, Мүүдигийн зураг)-ыг кэшлэнэ. Нэвтэрсэн хуудсуудыг
// кэшлэхгүй: хувийн мэдээлэл төхөөрөмжид үлдэхгүй, CSRF токен хуучрахгүй.
const CACHE = "moodmate-v1";
const PRECACHE = [
  "/static/style.css",
  "/static/offline.html",
  "/static/icons/icon-192.png",
  "/static/icons/apple-touch-icon.png",
];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(PRECACHE)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (url.origin !== location.origin) return;

  // Хуудас: үргэлж сүлжээнээс. Интернэт тасарвал offline хуудас.
  if (req.mode === "navigate") {
    event.respondWith(fetch(req).catch(() => caches.match("/static/offline.html")));
    return;
  }

  // Статик файл: эхлээд сүлжээнээс (шинэчлэл шууд очно), интернэтгүй үед кэшээс.
  if (url.pathname.startsWith("/static/") || url.pathname.startsWith("/mudi/")) {
    event.respondWith(
      fetch(req)
        .then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then((cache) => cache.put(req, copy));
          }
          return res;
        })
        .catch(() => caches.match(req))
    );
  }
});
