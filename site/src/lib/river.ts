/** Turns the real yearly river edges into SVG path data for one stretch of the river. */
import { areas, edges, openEdge, unions } from "./data";

// One unit = 10 m. Origin = north-west corner of the stretch.
const WEST = 89.165, NORTH = 25.912, KX = 11132 * Math.cos((25.83 * Math.PI) / 180), KY = 11077;
export const VIEW = { wide: [0, 0, 4000, 2240], tall: [1540, 300, 1240, 850] } as const;
const PAD = 60;
type P = [number, number];
const xy = ([lon, lat]: number[]): P => [(lon - WEST) * KX, (NORTH - lat) * KY];
const inside = ([x, y]: P) => x > -PAD && y > -PAD && x < 4000 + PAD && y < 2240 + PAD;

function thin(p: P[], tol: number): P[] {
  if (p.length < 3) return p;
  const [a, b] = [p[0], p[p.length - 1]], dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
  let far = 0, at = 0;
  for (let i = 1; i < p.length - 1; i++) {
    const d = len ? Math.abs(dy * (p[i][0] - a[0]) - dx * (p[i][1] - a[1])) / len : Math.hypot(p[i][0] - a[0], p[i][1] - a[1]);
    if (d > far) [far, at] = [d, i];
  }
  return far > tol ? [...thin(p.slice(0, at + 1), tol).slice(0, -1), ...thin(p.slice(at), tol)] : [a, b];
}

/** A smooth thread: curves that pass through the middle of each straight piece. */
function path(p: P[]): string {
  let [x, y] = p[0].map(Math.round), s = `M${x} ${y}q`; const steps: string[] = [];
  for (let i = 1; i < p.length; i++) {
    const c = p[i].map(Math.round), last = i === p.length - 1;
    const e = last ? c : [Math.round((p[i][0] + p[i + 1][0]) / 2), Math.round((p[i][1] + p[i + 1][1]) / 2)];
    steps.push(`${c[0] - x} ${c[1] - y} ${e[0] - x} ${e[1] - y}`); [x, y] = e;
  }
  return s + steps.join(" ").replace(/ -/g, "-");
}

/** Keep only the runs of a line that cross the stretch. */
function runs(line: number[][]): P[][] {
  const out: P[][] = []; let cur: P[] = [];
  for (const c of line) { const q = xy(c); if (inside(q)) cur.push(q); else { if (cur.length > 3) out.push(cur); cur = []; } }
  if (cur.length > 3) out.push(cur);
  return out;
}

export const years = edges.map((e) => e.properties.year);
export const thisYear = Math.max(...years);
export const lines = edges.map((e) => {
  const now = e.properties.year === thisYear;
  return { year: e.properties.year, now, d: e.geometry.coordinates.flatMap(openEdge).flatMap(runs).map((r) => path(thin(r, now ? 1.6 : 3))) };
});
export const lost = areas.filter((a) => a.properties.status === "confirmed").flatMap((a) => {
  const polys: number[][][][] = a.geometry.type === "Polygon" ? [a.geometry.coordinates] : a.geometry.coordinates;
  return polys.filter((p) => p[0].map(xy).some(inside)).map((p) => p.map((ring) => path(thin(ring.map(xy), 1)) + "z").join(""));
}).join("");

/** Union names that sit clear of the river, for orientation. dx/dy in units. */
export const labels = ([
  ["gangachara-kolkanda", -20, 90], ["aditmari-mahishkhocha", 0, -190], ["gangachara-marania", 0, 60],
  ["lalmonirhat-sadar-khuniagachh", 330, -130], ["lalmonirhat-sadar-gokunda", 20, -120], ["kaunia-kaunia-bala-para", 30, 90],
] as [string, number, number][]).map(([id, dx, dy]) => {
  const u = unions.find((x) => x.id === id)!; const [x, y] = xy(u.center);
  return { u, x: Math.round(x + dx), y: Math.round(y + dy) };
});
