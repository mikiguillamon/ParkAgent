// Cache only a versioned shell. Queries, positions, reports and parking data always require the local server.
const shell = 'parkagent-shell-v12';
const assets = [
  '/',
  '/icon.svg',
  '/icon-192.png',
  '/icon-512.png',
  '/choices.js',
  '/parking-labels.js',
  '/reminders.js',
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
    (async () => {
      const keys = await caches.keys();
      await Promise.all(
        keys
          .filter((key) => key.startsWith('parkagent-shell-v') && key !== shell)
          .map((key) => caches.delete(key)),
      );
      await self.clients.claim();
    })(),
  ),
);
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (
    e.request.method === 'GET' &&
    url.origin === self.location.origin &&
    assets.includes(url.pathname)
  ) {
    e.respondWith(
      fetch(e.request).catch(async () => (await caches.open(shell)).match(url.pathname)),
    );
  }
});
self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(
    self.clients.matchAll({ type: 'window' }).then(async (windows) => {
      const app = windows.find((client) => new URL(client.url).pathname === '/');
      if (!app) return self.clients.openWindow('/?sesion=1');
      await app.focus();
      app.postMessage('show-session');
    }),
  );
});
