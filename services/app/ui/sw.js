// Cache only a versioned shell. Queries, positions, reports and parking data always require the local server.
const shell = 'parkagent-shell-v6';
const assets = [
  '/',
  '/icon.svg',
  '/manifest.webmanifest',
  '/map.js',
  '/locations.js',
  '/calculator.js',
  '/app.js',
  '/text.js',
  '/app.css',
  '/common.js',
];
self.addEventListener('install', (e) =>
  e.waitUntil(
    caches
      .open(shell)
      .then((c) => c.addAll(assets))
      .then(() => self.skipWaiting()),
  ),
);
self.addEventListener('activate', (e) =>
  e.waitUntil(
    Promise.all([
      caches.delete('parkagent-shell-v1'),
      caches.delete('parkagent-shell-v2'),
      caches.delete('parkagent-shell-v5'),
      self.clients.claim(),
    ]),
  ),
);
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (
    e.request.method === 'GET' &&
    url.origin === self.location.origin &&
    assets.includes(url.pathname)
  ) {
    e.respondWith(fetch(e.request).catch(() => caches.match(url.pathname)));
  }
});
