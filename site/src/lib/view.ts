/** Before/after drawings of one union, from the yearly river edges. One unit = 10 m. */
import fs from "node:fs";
import path from "node:path";
import { areas, edges, latest, openEdge, type Union } from "./data";

type P = [number, number];
const KY = 11077, KX = 11132 * Math.cos((25.8 * Math.PI) / 180), W = 88.8, N = 26.4;
const xy = ([lon, lat]: number[]): P => [(lon - W) * KX, (N - lat) * KY];
const shapes = JSON.parse(fs.readFileSync(path.resolve("..", "config", "unions.geojson"), "utf8")).features as any[];
const ringsOf = (g: any): number[][][] => (g.type === "Polygon" ? g.coordinates : g.coordinates.flat());

/** Cut a ring to a box (Sutherland-Hodgman). The cut sides fall outside the drawing. */
function clip(ring: P[], [x0, y0, x1, y1]: number[]): P[] {
  const sides: [number, number, number][] = [[0, x0, 1], [0, x1, -1], [1, y0, 1], [1, y1, -1]];
  return sides.reduce((pts, [k, v, s]) => {
    const out: P[] = [], ok = (p: P) => (p[k] - v) * s >= 0;
    pts.forEach((p, i) => {
      const q = pts[(i + pts.length - 1) % pts.length];
      if (ok(p) !== ok(q)) { const t = (v - q[k]) / (p[k] - q[k]); out.push([q[0] + t * (p[0] - q[0]), q[1] + t * (p[1] - q[1])]); }
      if (ok(p)) out.push(p);
    });
    return out;
  }, ring);
}
function draw(rings: P[][], box: number[], gap: number): string {
  const pad = [box[0] - 30, box[1] - 30, box[0] + box[2] + 30, box[1] + box[2] + 30];
  return rings.map((r) => {
    const c = clip(r, pad); if (c.length < 3) return "";
    let last = c[0]; const keep = c.filter((p, i) => i === 0 || (Math.hypot(p[0] - last[0], p[1] - last[1]) >= gap && ((last = p), true)));
    if (keep.length < 3) return "";
    let x = 0, y = 0;
    return keep.map(([a, b], i) => { const X = Math.round(a), Y = Math.round(b), s = `${i ? "" : "M"}${X - x} ${Y - y}${i ? "" : "l"}`; x = X; y = Y; return s; }).map((s, i) => (i ? s : `M${Math.round(keep[0][0])} ${Math.round(keep[0][1])}l`)).join(" ").replace("l ", "l").replace(/ -/g, "-") + "z";
  }).join("");
}
const outline = (year: number) => edges.find((e) => e.properties.year === year)!.geometry.coordinates;
/** Stitched lines: only real river edges, kept where they cross the drawing. */
function sew(year: number, box: number[], gap: number): string {
  const near = (p: P) => p[0] > box[0] - 30 && p[1] > box[1] - 30 && p[0] < box[0] + box[2] + 30 && p[1] < box[1] + box[2] + 30;
  return lines(year).map((l) => {
    let s = "", pen = false, last: P = [1e9, 1e9];
    l.forEach((p, i) => {
      const show = near(p) || (i > 0 && near(l[i - 1])) || (i < l.length - 1 && near(l[i + 1]));
      if (!show) { pen = false; return; }
      if (pen && i < l.length - 1 && Math.hypot(p[0] - last[0], p[1] - last[1]) < gap) return;
      s += `${pen ? "L" : "M"}${Math.round(p[0])} ${Math.round(p[1])}`; pen = true; last = p;
    });
    return s;
  }).join("");
}
const memo = new Map<number, P[][]>();
const lines = (year: number) => memo.get(year) ?? memo.set(year, outline(year).flatMap(openEdge).map((l) => l.map(xy))).get(year)!;

export interface View { box: [number, number, number]; before: string; now: string; beforeWater: string; nowWater: string; lost: string; border: string }
export function view(u: Union): View {
  const mine = areas.filter((a) => a.properties.union === u.id && a.properties.status === "confirmed").flatMap((a) => ringsOf(a.geometry).map((r) => r.map(xy)));
  const own = ringsOf(shapes.find((f) => f.properties.id === u.id).geometry).map((r) => r.map(xy));
  // No loss: look at the part of the union closest to the river.
  let close: P[] = [];
  if (!mine.length) {
    let best = Infinity; const bank = lines(latest.season).flat(), centre = xy(u.center);
    for (const p of own.flat()) for (const q of bank) { const d = Math.hypot(p[0] - q[0], p[1] - q[1]) + 0.05 * Math.hypot(p[0] - centre[0], p[1] - centre[1]); if (d < best) [best, close] = [d, [p, q]]; }
    const [a, b] = close[0]; close = [close[0], close[1], [a - 280, b - 280], [a + 280, b + 280]];
  }
  const pts = mine.length ? mine.flat() : close, xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
  const [a, b, c, d] = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
  const size = Math.round(Math.max(400, Math.max(c - a, d - b) * 1.25)), box: View["box"] = [Math.round((a + c - size) / 2), Math.round((b + d - size) / 2), size];
  const gap = size / 160;
  return { box, before: sew(latest.season - 1, box, gap), now: sew(latest.season, box, gap),
    beforeWater: draw(outline(latest.season - 1).map((r) => r.map(xy)), box, gap), nowWater: draw(outline(latest.season).map((r) => r.map(xy)), box, gap), lost: draw(mine, box, gap / 3), border: draw(own, box, gap) };
}
/** Round scale bar that fits about a third of the drawing: [length in units, km]. */
export const bar = (size: number): [number, number] => { const km = size >= 1500 ? 5 : size >= 700 ? 2 : 1; return [km * 100, km]; };
