'use strict';

const CACHE = 'ffguard-v3';
const SHELL = [
  './',
  './index.html',
  './styles.css',
  './app.js',
  './manifest.webmanifest',
  './icon-180.png',
  './icon-512.png',
];

self.addEventListener('install', (evento) => {
  evento.waitUntil(
    caches.open(CACHE)
      .then((c) => c.addAll(SHELL))
      .then(() => self.skipWaiting())
      .catch(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (evento) => {
  evento.waitUntil(
    caches.keys()
      .then((chaves) => Promise.all(chaves.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (evento) => {
  const url = new URL(evento.request.url);
  if (evento.request.method !== 'GET' || url.pathname.startsWith('/api/')) return;

  evento.respondWith(
    caches.match(evento.request).then((hit) => {
      if (hit) return hit;
      return fetch(evento.request).then((res) => {
        const copia = res.clone();
        caches.open(CACHE).then((c) => c.put(evento.request, copia)).catch(() => {});
        return res;
      }).catch(() => caches.match('./index.html'));
    })
  );
});
