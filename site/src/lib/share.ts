/** Draws the picture people see when a page is shared, as SVG. Every picture carries the image date.
    tools/share.mjs turns them into PNG with a browser, because simpler tools join Bangla letters wrongly. */
import { Resvg } from "@resvg/resvg-js";
import { helpers, latest, unions, type Lang, type Union } from "./data";
import { view } from "./view";
import fs from "node:fs";
const logo = fs.readFileSync("public/favicon.svg", "utf8").match(/ d="(M(?!0 0h)[^"]+)"/)![1];
const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
/** Break a line at spaces; Bangla and Latin letters here average about `per` letters a line. */
const wrap = (s: string, per: number) => s.split(" ").reduce<string[]>((l, w) => { const a = l.at(-1)!; if ((a + " " + w).trim().length > per) l.push(w); else l[l.length - 1] = (a + " " + w).trim(); return l; }, [""]);
export function picture(lang: Lang, u?: Union): string {
  const h = helpers(lang), { t } = h, date = h.fill(t.latestImage, { date: h.date(latest.latest_image) }), year = h.year(latest.season);
  const v = view(u ?? unions.find((x) => x.id === "lalmonirhat-sadar-khuniagachh")!), [x, y, s] = v.box, k = 630 / s;
  const head = (a: string, size: number, top: number, per: number) => wrap(a, per).map((l, i) => `<text x="56" y="${top + i * size * 1.25}" font-family="Anek" font-weight="700" font-size="${size}">${esc(l)}</text>`).join("");
  const text = (a: string, top: number, size = 27, per = 40) => wrap(a, per).map((l, i) => `<text x="56" y="${top + i * size * 1.4}" font-family="Hind" font-size="${size}">${esc(l)}</text>`).join("");
  const main = u
    ? head(h.name(u), 60, 210, 17) + text(`${h.upazila(u)}, ${h.district(u)}`, 330) + head(t.states[u.state], 38, 395, 24) + text(u.confirmed.area_ha ? h.fill(t.lostTotal, { year, n: h.land(u.confirmed.area_ha), unit: t.unitWord }) : "", 440)
    : head(t.h1, 58, 220, 17) + text(h.fill(t.summary, { year, all: h.num(unions.length), n: h.num(latest.unions.confirmed) }), 400);
  return `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630"><rect width="1200" height="630" fill="#1F2F70"/>
  <svg x="620" y="0" width="630" height="630" viewBox="${x} ${y} ${s} ${s}"><defs><pattern id="p" width="${11 / k}" height="${11 / k}" patternUnits="userSpaceOnUse" patternTransform="rotate(38)"><path d="M0 ${5.5 / k}H${11 / k}" stroke="#FF7A8A" stroke-width="${7.5 / k}"/></pattern></defs>
  <g fill="none" stroke-linecap="round"><path d="${v.nowWater}" fill="#33489A" fill-rule="evenodd"/><path d="${v.before}" stroke="#9DAEE3" stroke-width="${2 / k}" stroke-dasharray="${8 / k} ${7 / k}"/><path d="${v.lost}" fill="url(#p)" stroke="#FF7A8A" stroke-width="${2 / k}"/><path d="${v.now}" stroke="#fff" stroke-width="${5 / k}" stroke-dasharray="${13 / k} ${11 / k}"/></g></svg>
  <g fill="#fff"><svg x="50" y="44" width="62" height="62" viewBox="0 0 48 48"><path d="${logo}" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round"/></svg><text x="124" y="90" font-family="Anek" font-weight="700" font-size="36">${esc(t.siteName)}</text>${main}
  ${text(date, 540)}${text(t.notOfficial.split(/(?<=[।.]) /)[0], 582, 22, 60)}</g></svg>`;
}
export const icon = (size: number) => new Uint8Array(new Resvg(fs.readFileSync("public/favicon.svg", "utf8"), { fitTo: { mode: "width", value: size } }).render().asPng());
