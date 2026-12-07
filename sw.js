const CACHE='istanet-pwa-local-v14';
const FILES=['./','./index.html','./style.css','./app.js','./i18n.js','./watch.js','./firebase-config.js','./api-config.js','./manifest.json','./assets/logo.svg','./assets/icons/home.png','./assets/icons/movie.png','./assets/icons/series.png','./assets/icons/search.png','./assets/icons/profile.png','./assets/icons/menu.png'];
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(CACHE).then(c=>c.addAll(FILES)).catch(()=>{}))});
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim().then(()=>caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==CACHE).map(k=>caches.delete(k)))))));
self.addEventListener('fetch',e=>{
  if(e.request.method!=='GET')return;
  const url=new URL(e.request.url);
  if(url.origin!==self.location.origin)return;
  // Dynamic API and Telegram webhook requests must never be cached or fall back to index.html.
  if(url.pathname.startsWith('/api/')||url.pathname.startsWith('/telegram/')){e.respondWith(fetch(e.request));return;}
  // network-first so new site versions are never hidden behind a stale cache; cache is only an offline fallback
  if(url.pathname==='/upload.html'){e.respondWith(fetch(e.request));return;}
  e.respondWith(fetch(e.request).then(r=>{if(r.ok){const copy=r.clone();caches.open(CACHE).then(c=>c.put(e.request,copy))}return r}).catch(()=>caches.match(e.request).then(c=>c||caches.match('./index.html'))));
});
