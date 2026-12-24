import fs from "node:fs";
import path from "node:path";
import bn from "../text/bn.json";
import en from "../text/en.json";

export type Lang = "bn" | "en";
export type Text = typeof bn;
export const TEXT: Record<Lang, Text> = { bn, en };

const root = path.resolve(process.cwd(), "..", "data");
const read = (f: string) => JSON.parse(fs.readFileSync(path.join(root, f), "utf8"));

export interface Totals { patches: number; area_ha: number; long_standing_ha: number; sandbar_ha: number; deepest_retreat_m: number | null }
export interface Union {
  id: string; name_en: string; name_bn: string; upazila_en: string; upazila_bn: string; district_en: string; district_bn: string;
  center: [number, number]; state: keyof Text["states"]; confirmed: Totals; watch: Totals; buildings_nearby: number | null;
}
interface Area { geometry: any; properties: { union: string; status: string; ground: string; area_ha: number; under_water_since: string | null } }

/** Another results folder can be given, to test the site with data from another season. */
const OUT = process.env.TEESTA_OUT ?? "out";
export const latest = read(`${OUT}/latest.json`);
export const unions: Union[] = read(`${OUT}/unions.json`).unions;
export const seasons: { season: number; river: Totals; unions: Record<string, Totals> }[] = read(`${OUT}/history.json`).seasons;
const areas: Area[] = read(`${OUT}/areas.geojson`).features;
/** The last monsoon with a final result. From April until November this is last year. */
export const shown: number = seasons.at(-1)!.season;
export const lostIn = (year: number): Area[] => year === latest.season ? areas.filter((a) => a.properties.status === "confirmed") : read(`${OUT}/areas/${year}.geojson`).features;
export const lostAreas = lostIn(shown), underWater = areas.filter((a) => a.properties.status === "watch");
export const lostUnions = Object.keys(seasons.at(-1)!.unions).length;
export const edges: { properties: { year: number }; geometry: { coordinates: number[][][] } }[] = read(`${OUT}/edges.geojson`).features;
export const accuracy = read("accuracy.json");
interface Reported { unions: string[]; lost_on: string; days_after_loss: number; published: string; outlet: string; url: string; first_marked: string; days_after_news: number; state_on_news_day: keyof Text["states"] }
/** The replay of last season against dated news reports. */
export const backtest: { reported: Reported[]; [k: string]: any } = read("backtest.json");

/** The area we look at. Outside it we know nothing, so its border must never be drawn as a river edge. */
export const corridor: number[][][] = JSON.parse(fs.readFileSync(path.join(root, "..", "config", "corridor.geojson"), "utf8")).features[0].geometry.coordinates;
const M = 111000, COS = Math.cos((25.8 * Math.PI) / 180);
const border = corridor.flatMap((r) => r.slice(1).map((b, i) => [r[i], b]));
function onBorder([x, y]: number[]): boolean {
  return border.some(([a, b]) => {
    const dx = (b[0] - a[0]) * COS, dy = b[1] - a[1], px = (x - a[0]) * COS, py = y - a[1];
    const t = Math.max(0, Math.min(1, (px * dx + py * dy) / (dx * dx + dy * dy || 1)));
    return Math.hypot(px - t * dx, py - t * dy) * M < 70;
  });
}
/** A river outline without the pieces that only follow the border of our area. */
export function openEdge(ring: number[][]): number[][][] {
  const at = ring.map(onBorder), out: number[][][] = []; let cur: number[][] = [ring[0]];
  for (let i = 1; i < ring.length; i++) {
    if (at[i] && at[i - 1]) { if (cur.length > 1) out.push(cur); cur = [ring[i]]; } else cur.push(ring[i]);
  }
  if (cur.length > 1) out.push(cur);
  return out;
}
const within = ([x, y]: number[], r: number[][]) => r.reduce((c, a, i) => { const b = r[(i + r.length - 1) % r.length]; return (a[1] > y) !== (b[1] > y) && x < ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]) + a[0] ? !c : c; }, false);
/** River outlines as polygons: each outer ring with its islands. */
export function riverPolygons(rings: number[][][]): number[][][][] {
  const holder = rings.map((r, i) => rings.findIndex((o, j) => j !== i && within(r[0], o)));
  return rings.flatMap((r, i) => (holder[i] < 0 ? [[r, ...rings.filter((_, j) => holder[j] === i)]] : []));
}

/** Date of the newest patch in a union. */
export function newest(id: string): string {
  return areas.filter((a) => a.properties.union === id && a.properties.status === "confirmed")
    .map((a) => a.properties.under_water_since ?? "").sort().at(-1) ?? "";
}
export const confirmed = unions.filter((u) => u.state === "confirmed")
  .sort((a, b) => newest(b.id).localeCompare(newest(a.id)) || b.confirmed.area_ha - a.confirmed.area_ha);
export const watched = unions.filter((u) => u.state === "watch"), unclear = unions.filter((u) => u.state === "cannot_tell"), quiet = unions.filter((u) => u.state === "no_change_seen");
/** What the state of a union means, in one or two sentences. */
export const meaning = (t: Text, s: Union["state"]) => s === "cannot_tell" && latest.image_problem ? t.unclearImage : t.stateLong[s];

export function helpers(lang: Lang) {
  const loc = lang === "bn" ? "bn-BD" : "en-GB";
  const plain = new Intl.NumberFormat(loc, { useGrouping: false });
  const grouped = new Intl.NumberFormat(loc);
  const day = new Intl.DateTimeFormat(loc, { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
  const num = (n: number) => grouped.format(n);
  return {
    t: TEXT[lang], num, year: (n: number) => plain.format(n),
    date: (d: string) => day.format(new Date(d + "T00:00:00Z")).replace(",", ""),
    /** Land area for readers: bigha (33 decimals, 7.5 to a hectare) in Bangla, hectares in English. */
    land: (ha: number) => {
      const v = lang === "bn" ? ha * 7.5 : ha;
      return num(v >= 1000 ? Math.round(v / 100) * 100 : v >= 100 ? Math.round(v / 10) * 10 : v >= 20 ? Math.round(v / 5) * 5 : Math.max(1, Math.round(v)));
    },
    /** A rough count: two figures at most, so it does not look exact. */
    about: (n: number) => num(n >= 1000 ? Math.round(n / 100) * 100 : n >= 100 ? Math.round(n / 10) * 10 : n >= 20 ? Math.round(n / 5) * 5 : n),
    fill: (s: string, v: Record<string, string | number> = {}) => s.replace(/\{(\w+)\}/g, (_, k) => String(v[k] ?? "")),
    name: (u: Union) => u[`name_${lang}`], upazila: (u: Union) => u[`upazila_${lang}`], district: (u: Union) => u[`district_${lang}`],
    link: (p = "") => `${import.meta.env.BASE_URL.replace(/\/$/, "")}/${lang === "en" ? "en/" : ""}${p}`,
  };
}
