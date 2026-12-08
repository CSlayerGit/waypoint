// Waypoint service worker: makes the app, editions, images, fonts and recorded audio work offline.
const V = 'v6';
const SHELL = 'wp-shell-' + V, DATA = 'wp-data', AUDIO = 'wp-audio', FONTS = 'wp-fonts';
const SHELL_FILES = ['./', 'index.html', 'manifest.json', 'icon-192.png', 'icon-512.png', 'apple-touch-icon.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(SHELL).then(c => c.addAll(SHELL_FILES)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil((async () => {
    for (const k of await caches.keys())
      if ((k.startsWith('wp-shell-') && k !== SHELL) || k.startsWith('waypoint-')) await caches.delete(k);
    await self.clients.claim();
  })());
});

const strip = u => { const x = new URL(u); x.search = ''; return x.href; };
const timeout = (ms) => new Promise((_, rej) => setTimeout(() => rej(new Error('timeout')), ms));

// Fresh when online; saved copy when offline or the network hangs.
async function networkFirst(req, cacheName, wait = 5000) {
  const key = strip(req.url);
  const net = fetch(req).then(async r => {
    if (r.ok) (await caches.open(cacheName)).put(key, r.clone());
    return r;
  });
  try { return await Promise.race([net, timeout(wait)]); }
  catch (e) {
    const hit = await caches.match(key, { ignoreSearch: true });
    if (hit) return hit;
    return net;
  }
}
async function staleWhileRevalidate(req, cacheName) {
  const c = await caches.open(cacheName), hit = await c.match(req);
  const net = fetch(req).then(r => { if (r.ok || r.type === 'opaque') c.put(req, r.clone()); return r; }).catch(() => hit);
  return hit || net;
}
async function cacheFirst(req, cacheName) {
  const hit = (await caches.match(strip(req.url), { ignoreSearch: true })) || (await caches.match(req));
  if (hit) return hit;
  const r = await fetch(req);
  if (r.ok || r.type === 'opaque') (await caches.open(cacheName)).put(strip(req.url), r.clone());
  return r;
}
// Downloaded audio, with byte-range support so players (Safari especially) can seek.
async function audio(req) {
  const hit = await caches.match(strip(req.url), { cacheName: AUDIO });
  if (!hit) return fetch(req);
  const range = req.headers.get('range');
  if (!range) return hit;
  const buf = await hit.arrayBuffer(), size = buf.byteLength;
  const m = /bytes=(\d*)-(\d*)/.exec(range) || [];
  let s = m[1] ? +m[1] : 0, e = m[2] ? +m[2] : size - 1;
  if (!m[1] && m[2]) { s = Math.max(0, size - +m[2]); e = size - 1; }
  e = Math.min(e, size - 1);
  if (s > e || s >= size) return new Response(null, { status: 416, headers: { 'Content-Range': `bytes */${size}` } });
  return new Response(buf.slice(s, e + 1), { status: 206, headers: {
    'Content-Type': 'audio/mpeg', 'Content-Range': `bytes ${s}-${e}/${size}`,
    'Content-Length': String(e - s + 1), 'Accept-Ranges': 'bytes' } });
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const u = new URL(req.url);
  if (u.hostname === 'api.github.com') return; // sync talks to GitHub directly
  if (u.hostname === 'raw.githubusercontent.com' && /\/audio\/audio\/.+\.mp3$/.test(u.pathname)) { e.respondWith(audio(req)); return; }
  if (u.hostname === 'raw.githubusercontent.com' && u.pathname.endsWith('/manifest.json')) { e.respondWith(networkFirst(req, DATA)); return; }
  if (u.hostname === 'fonts.googleapis.com' || u.hostname === 'fonts.gstatic.com') { e.respondWith(staleWhileRevalidate(req, FONTS)); return; }
  if (u.origin === location.origin) {
    if (req.mode === 'navigate') {
      e.respondWith(networkFirst(req, SHELL, 4000).catch(() => caches.match(new URL('index.html', self.registration.scope).href)));
      return;
    }
    if (u.pathname.includes('/feed/img/')) { e.respondWith(cacheFirst(req, DATA)); return; }
    e.respondWith(networkFirst(req, u.pathname.includes('/feed/') ? DATA : SHELL));
    return;
  }
  if (req.destination === 'image') e.respondWith(cacheFirst(req, DATA).catch(() => new Response('', { status: 404 })));
});
