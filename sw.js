const PREFIX='pick-pwa-'+self.registration.scope+'-';
const CACHE=PREFIX+'v17.1.6-lifelike-topics';
const IMAGES=PREFIX+'fixed-images-v16';
const MAX=160;
const APP=['./','./index.html','./manifest.webmanifest','./icons/icon-192.png','./icons/icon-512.png','./icons/icon.svg','./image-map.json','./ai-config.json','./smart-engine.js'];
const HOSTS=new Set(['upload.wikimedia.org','thumb.wikimedia.org','cdn.myanimelist.net','coverartarchive.org']);
function allowed(url){try{const u=new URL(url);return u.protocol==='https:'&&HOSTS.has(u.hostname)&&!u.username&&!u.password&&!u.port}catch{return false}}
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(APP))));
self.addEventListener('activate',e=>e.waitUntil((async()=>{for(const key of await caches.keys())if((key.startsWith(PREFIX)&&key!==CACHE&&key!==IMAGES)||key==='pick-anime-posters-v1-'+self.registration.scope)await caches.delete(key);await self.clients.claim()})()));
// Only image GETs from explicit source hosts, never API requests or keys.
let writeQueue=Promise.resolve();
function saveImage(cache,request,response){writeQueue=writeQueue.catch(()=>{}).then(async()=>{try{await cache.put(request,response);let keys=await cache.keys();while(keys.length>MAX)await cache.delete(keys.shift())}catch{}});return writeQueue}
async function getImage(r,event){let c;try{c=await caches.open(IMAGES);const hit=await c.match(r);if(hit)return hit}catch{}let response=await fetch(r);if(c&&(response.type==='opaque'||response.ok)){// Opaque cross-origin responses cannot be validated here; page removes cache entries on image error.
 event.waitUntil(saveImage(c,r,response.clone()));}return response}
self.addEventListener('message',e=>{let d=e.data;if(d?.type==='PICK_IMAGE_FAILED'&&allowed(d.url))e.waitUntil(caches.open(IMAGES).then(c=>c.delete(d.url)).catch(()=>{}))});
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!=='GET')return;const u=new URL(r.url);if(r.destination==='image'&&allowed(r.url)){e.respondWith(getImage(r,e));return}if(!r.url.startsWith(self.registration.scope))return;
 if(r.mode==='navigate'){e.respondWith((async()=>{const c=await caches.open(CACHE);return await c.match('./index.html')||await fetch(r)})());return}
 if(['./image-map.json','./ai-config.json'].some(x=>u.href===new URL(x,self.registration.scope).href)){e.respondWith((async()=>{const c=await caches.open(CACHE);try{const v=await fetch(r);if(v.ok){await c.put(r,v.clone());return v}}catch{}return await c.match(r)||Response.error()})());return}
 if(APP.some(x=>new URL(x,self.registration.scope).href===u.href))e.respondWith((async()=>{const c=await caches.open(CACHE);return await c.match(r)||await fetch(r)})());
});
