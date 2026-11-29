const PAGES='bv-pages',STATIC='bv-static';
const trim=async(n,max)=>{const c=await caches.open(n),k=await c.keys();await Promise.all(k.slice(0,Math.max(0,k.length-max)).map(r=>c.delete(r)))};
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(PAGES).then(c=>c.addAll(['/','/blog/'])).catch(()=>{}))});
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const k of await caches.keys())if(k!==PAGES&&k!==STATIC)await caches.delete(k);
if(self.registration.navigationPreload)await self.registration.navigationPreload.enable();await trim(STATIC,250);await self.clients.claim()})()));
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET')return;const u=new URL(r.url);
if(r.mode==='navigate'){e.respondWith((async()=>{try{const res=(await e.preloadResponse)||await fetch(r);const cp=res.clone();
e.waitUntil(caches.open(PAGES).then(c=>c.put(r,cp)).then(()=>trim(PAGES,40)));return res}
catch(_){return(await caches.match(r))||(await caches.match('/'))}})());return}
if(u.origin!==location.origin)return;
if(u.pathname.startsWith('/images/'))e.respondWith(caches.open(STATIC).then(c=>c.match(r).then(m=>m||fetch(r).then(res=>{if(res.ok)c.put(r,res.clone());return res}))));
else if(u.pathname.startsWith('/assets/'))e.respondWith(caches.open(STATIC).then(c=>c.match(r).then(m=>{const net=fetch(r).then(res=>{if(res.ok)c.put(r,res.clone());return res});
if(m){e.waitUntil(net.catch(()=>{}));return m}return net})))});
