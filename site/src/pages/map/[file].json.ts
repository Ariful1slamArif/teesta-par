import fs from "node:fs";
import path from "node:path";
import { areas, corridor, edges, latest, openEdge, riverPolygons, seasons, unions } from "../../lib/data";
const round = (c: any): any => (Array.isArray(c[0]) ? c.map(round) : [Math.round(c[0] * 1e4) / 1e4, Math.round(c[1] * 1e4) / 1e4]);
const read = (...f: string[]) => JSON.parse(fs.readFileSync(path.resolve("..", ...f), "utf8"));
const slim = (fs: any[]) => ({ type: "FeatureCollection", features: fs.map((a) => ({ type: "Feature", geometry: a.geometry, properties: { union: a.properties.union, status: a.properties.status } })) });
export function getStaticPaths() {
  const out: { params: { file: string }; props: { body: any } }[] = edges.map((e) => ({ params: { file: `edge-${e.properties.year}` }, props: { body: { type: "FeatureCollection", features: [
    { type: "Feature", properties: { part: "water" }, geometry: { type: "MultiPolygon", coordinates: riverPolygons(e.geometry.coordinates) } },
    { type: "Feature", properties: { part: "edge" }, geometry: { type: "MultiLineString", coordinates: e.geometry.coordinates.flatMap(openEdge) } }] } } }));
  for (const { season } of seasons) out.push({ params: { file: `lost-${season}` }, props: { body: slim(season === latest.season ? areas : read("data", "out", "areas", `${season}.geojson`).features) } });
  const state = Object.fromEntries(unions.map((u) => [u.id, u.state]));
  out.push({ params: { file: "unions" }, props: { body: { type: "FeatureCollection", features: read("config", "unions.geojson").features.map((f: any) => ({ type: "Feature", properties: { id: f.properties.id, state: state[f.properties.id] }, geometry: { type: f.geometry.type, coordinates: round(f.geometry.coordinates) } })) } } });
  out.push({ params: { file: "area" }, props: { body: { type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: corridor } } } });
  return out;
}
export const GET = ({ props }: { props: { body: any } }) => new Response(JSON.stringify(props.body));
