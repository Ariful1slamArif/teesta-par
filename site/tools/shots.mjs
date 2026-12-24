// Screenshots of the built site: node tools/shots.mjs [outDir]. Serves dist/ itself.
import http from "node:http"; import fs from "node:fs"; import path from "node:path";
import { chromium } from "@playwright/test";
const out = process.argv[2] ?? "../data/cache/shots", root = path.resolve("dist"), base = "/teesta-par";
const type = { ".html": "text/html", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".js": "text/javascript", ".json": "application/json" };
const srv = http.createServer((q, r) => {
  let f = path.join(root, decodeURIComponent(q.url.split("?")[0]).slice(base.length)); if (fs.existsSync(f) && fs.statSync(f).isDirectory()) f = path.join(f, "index.html");
  if (!f.startsWith(root) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { "content-type": type[path.extname(f)] ?? "application/octet-stream" }); fs.createReadStream(f).pipe(r);
}).listen(0);
const url = `http://127.0.0.1:${srv.address().port}${base}`, b = await chromium.launch();
for (const [name, w, h, p] of [["bn-360", 360, 740, "/"], ["bn-1280", 1280, 800, "/"], ["en-360", 360, 740, "/en/"], ["en-1280", 1280, 800, "/en/"]]) {
  const c = await b.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: w < 500 ? 2 : 1, reducedMotion: process.env.MOTION ? "no-preference" : "reduce" }), pg = await c.newPage();
  const bad = []; pg.on("console", (m) => m.type() === "error" && bad.push(m.text())); pg.on("requestfailed", (r) => bad.push(r.url())); pg.on("response", (r) => r.status() >= 400 && bad.push(r.status() + r.url()));
  await pg.goto(url + p, { waitUntil: "networkidle" }); await pg.evaluate(() => document.fonts.ready);
  if (process.env.MOTION) { // hold the opening animation at fixed moments, so slow computers show the same picture
    for (const ms of [0, 1200, 3200]) {
      const n = await pg.evaluate((t) => { const a = document.getAnimations(); a.forEach((x) => { x.pause(); x.currentTime = t; }); return a.length; }, ms);
      await pg.screenshot({ path: `${out}/${name}-motion-${ms}.png` }); console.log(name, ms, "animations", n);
    } await c.close(); continue; }
  const over = await pg.evaluate(() => document.documentElement.scrollWidth - innerWidth);
  await pg.screenshot({ path: `${out}/${name}.png` }); await pg.screenshot({ path: `${out}/${name}-full.png`, fullPage: true });
  console.log(name, "overflow px", over, "problems", bad); await c.close();
}
await b.close(); srv.close();
