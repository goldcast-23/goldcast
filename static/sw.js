// Service worker بسيط: يسمح بتثبيت التطبيق على الجوال ويخزّن ملفات التنسيق والأيقونات.
// الصفحات والأسعار والتصميم تُجلب دائماً من الخادم حتى تبقى محدثة.
const CACHE = 'goldcast-v3';
const ASSETS = ['/static/style.css', '/static/icons/icon-192.png', '/static/icons/icon-512.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS))); self.skipWaiting(); });
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  // الشبكة أولاً: تُجلب أحدث نسخة دائماً، والنسخة المخزنة احتياطية فقط عند انقطاع الإنترنت
  if (e.request.method === 'GET' && url.pathname.startsWith('/static/')) {
    e.respondWith(fetch(e.request).then(r => {
      const copy = r.clone(); caches.open(CACHE).then(c => c.put(e.request, copy)); return r;
    }).catch(() => caches.match(e.request)));
  }
});
