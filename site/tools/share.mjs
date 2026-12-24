// Turns dist/share/**/*.svg into PNG with a browser, so Bangla letters join correctly. Runs after `astro build`.
import fs from "node:fs"; import path from "node:path";
import { chromium } from "@playwright/test";
const font = (f, file, r) => `@font-face{font-family:${f};src:url(data:font/woff2;base64,${fs.readFileSync(`public/fonts/${file}.woff2`).toString("base64")});unicode-range:${r}}`;
const BN = "U+0964-0965,U+0980-09FF,U+200C-200D", EN = "U+20-7E,U+A0,U+2013,U+2019";
const css = font("Anek", "anek-bn", BN) + font("Anek", "anek-en", EN) + font("Hind", "hind-bn", BN) + font("Hind", "hind-en", EN);
const jobs = ["bn", "en"].flatMap((l) => fs.readdirSync(`dist/share/${l}`).filter((f) => f.endsWith(".svg")).map((f) => path.join("dist/share", l, f)));
const b = await chromium.launch(), left = [...jobs];
await Promise.all([1, 2, 3].map(async () => {
  const p = await b.newPage({ viewport: { width: 1200, height: 630 } });
  await p.setContent(`<style>${css}body{margin:0;font-synthesis:none}svg{display:block}</style><div id="x"></div>`);
  for (let f; (f = left.pop());) {
    await p.evaluate(async (s) => { document.getElementById("x").innerHTML = s; await document.fonts.ready; }, fs.readFileSync(f, "utf8"));
    await p.screenshot({ path: f.replace(/svg$/, "png") }); fs.unlinkSync(f);
  }
}));
await b.close(); console.log(`${jobs.length} share pictures`);
