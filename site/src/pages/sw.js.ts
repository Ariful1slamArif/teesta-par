import { latest } from "../lib/data";
const b = import.meta.env.BASE_URL.replace(/\/?$/, "/");
const keep = ["", "en/", "help/", "en/help/", "offline/", "favicon.svg", "manifest.webmanifest", ...["anek-bn", "anek-en", "hind-bn", "hind-en"].map((f) => `fonts/${f}.woff2`)].map((p) => b + p);
// Pages come from the network when there is one, so people see the newest data. The saved copy is for slow or no internet.
const code = `const V="teesta-${latest.generated_at}",B=${JSON.stringify(b)},KEEP=${JSON.stringify(keep)};
addEventListener("install",e=>e.waitUntil(caches.open(V).then(c=>c.addAll(KEEP)).then(()=>skipWaiting())));
addEventListener("activate",e=>e.waitUntil(caches.open(V).then(async c=>{
  for(const k of await caches.keys())if(k.startsWith("teesta-")&&k!==V){const o=await caches.open(k);for(const r of await o.keys())if(!await c.match(r))await c.put(r,await o.match(r));await caches.delete(k)}
}).then(()=>clients.claim())));
const save=async(q,r)=>{if(r.ok&&r.status===200)await(await caches.open(V)).put(q,r.clone());return r};
addEventListener("fetch",e=>{
  const q=e.request,u=new URL(q.url);
  if(q.method!=="GET"||u.origin!==location.origin||!u.pathname.startsWith(B)||q.headers.has("range")||u.pathname.endsWith(".pmtiles"))return;
  if(u.pathname.startsWith(B+"fonts/")||u.pathname.startsWith(B+"_astro/")){e.respondWith(caches.match(q).then(m=>m||fetch(q).then(r=>save(q,r))));return}
  const net=fetch(q).then(r=>save(q,r));
  if(q.mode!=="navigate"){e.respondWith(net.catch(()=>caches.match(q).then(m=>m||Response.error())));return}
  net.catch(()=>{});
  e.respondWith((async()=>{
    const old=await caches.match(q,{ignoreSearch:true});
    const slow=old&&new Promise(f=>setTimeout(()=>f(old),4000));
    try{return await(slow?Promise.race([net,slow]):net)}catch{return old||await caches.match(B+"offline/")||Response.error()}
  })());
});`;
export const GET = () => new Response(code, { headers: { "content-type": "text/javascript" } });
