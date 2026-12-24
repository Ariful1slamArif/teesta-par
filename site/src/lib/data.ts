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
  center: [number, number]; state: keyof Text["states"]; confirmed: Totals; watch: Totals;
}
interface Area { geometry: any; properties: { union: string; status: string; ground: string; area_ha: number; under_water_since: string | null } }

export const latest = read("out/latest.json");
export const unions: Union[] = read("out/unions.json").unions;
export const seasons: { season: number; river: Totals; unions: Record<string, Totals> }[] = read("out/history.json").seasons;
export const areas: Area[] = read("out/areas.geojson").features;
export const edges: { properties: { year: number }; geometry: { coordinates: number[][][] } }[] = read("out/edges.geojson").features;
export const accuracy = read("accuracy.json");

/** Date of the newest patch in a union. */
export function newest(id: string): string {
  return areas.filter((a) => a.properties.union === id && a.properties.status === "confirmed")
    .map((a) => a.properties.under_water_since ?? "").sort().at(-1) ?? "";
}
export const active = unions.filter((u) => u.state === "confirmed" || u.state === "watch")
  .sort((a, b) => newest(b.id).localeCompare(newest(a.id)) || b.confirmed.area_ha - a.confirmed.area_ha);
export const quiet = unions.filter((u) => u.state === "no_change_seen" || u.state === "cannot_tell");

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
    fill: (s: string, v: Record<string, string | number> = {}) => s.replace(/\{(\w+)\}/g, (_, k) => String(v[k] ?? "")),
    name: (u: Union) => u[`name_${lang}`], upazila: (u: Union) => u[`upazila_${lang}`], district: (u: Union) => u[`district_${lang}`],
    link: (p = "") => `${import.meta.env.BASE_URL.replace(/\/$/, "")}/${lang === "en" ? "en/" : ""}${p}`,
  };
}
