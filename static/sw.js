// Service worker بسيط: يسمح بتثبيت التطبيق على الجوال ويخزّن ملفات التنسيق والأيقونات.
// الصفحات والأسعار تُجلب دائماً من الخادم حتى تبقى محدثة.
const CACHE = 'goldcast-v1';
const ASSETS = ['/static/style.css', '/static/icons/icon-192.png', '/static/icons/icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS))); self.skipWaiting(); });
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method === 'GET' && url.pathname.startsWith('/static/')) {
    e.respondWith(caches.match(e.request).then(r => r || fetch(e.request)));
  }
});
