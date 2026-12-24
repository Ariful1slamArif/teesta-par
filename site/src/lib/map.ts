/** The big map. Loaded only on the map page; the lists below it work without this file. */
import type { GeoJSONSource, Map as TMap } from "maplibre-gl";

const $ = (id: string) => document.getElementById(id)!;
const D = JSON.parse($("mapdata").textContent!) as { base: string; place: string; now: number; years: Record<string, string>; t: Record<string, string>; unions: Record<string, [string, string, number, number, string]> };
const year = $("year") as HTMLInputElement, say = $("mapsay");
const lists = [...document.querySelectorAll<HTMLElement>("#lists section")];
const cache = new Map<string, Promise<any>>();
const get = (f: string) => { if (!cache.has(f)) cache.set(f, fetch(`${D.base}map/${f}.json`).then((r) => { if (!r.ok) throw Error(f); return r.json(); }).catch((e) => { cache.delete(f); throw e; })); return cache.get(f)!; };
const empty = { type: "FeatureCollection", features: [] } as any;
let map: TMap | undefined, ready = false, turn = 0;

async function show(y: number) {
  $("shown").textContent = D.years[y]; year.value = String(y); year.setAttribute("aria-valuetext", D.years[y]);
  ($("prev") as HTMLButtonElement).disabled = y <= +year.min; ($("next") as HTMLButtonElement).disabled = y >= +year.max;
  lists.forEach((s) => { s.hidden = +s.dataset.year! !== y; });
  if (!map || !ready) return;
  const mine = ++turn;
  try {
    const [lost, edge, was] = await Promise.all([get(`lost-${y}`), get(`edge-${y}`), get(`edge-${y - 1}`)]);
    if (mine !== turn) return;
    for (const [id, d] of [["lost", lost], ["edge", edge], ["was", was]] as const) (map.getSource(id) as GeoJSONSource).setData(d);
    map.setLayoutProperty("flood", "visibility", y === D.now ? "visible" : "none");
    $("map").dataset.year = String(y);
  } catch { say.hidden = false; say.textContent = D.t.fail; }
}
function stitch(kind: "satin" | "cross" | "dots"): ImageData {
  const s = kind === "dots" ? 40 : 20, c = document.createElement("canvas"); c.width = c.height = s; const g = c.getContext("2d", { willReadFrequently: true })!; g.lineCap = "round";
  g.beginPath();
  if (kind === "satin") { g.strokeStyle = "#FF7A8A"; g.lineWidth = 6.5; for (const x of [-10, 0, 10, 20]) { g.moveTo(x - 2, 24); g.lineTo(x + 12, -4); } }
  if (kind === "cross") { g.strokeStyle = "#FFBF2E"; g.lineWidth = 3.5; g.moveTo(4, 4); g.lineTo(16, 16); g.moveTo(16, 4); g.lineTo(4, 16); }
  if (kind === "dots") { g.strokeStyle = "#fff"; g.lineWidth = 5; for (const [x, y] of [[8, 9], [29, 27]]) { g.moveTo(x, y); g.lineTo(x, y + 0.1); } }
  g.stroke(); return g.getImageData(0, 0, s, s);
}
async function open() {
  const [gl, { Protocol }, { default: worker }, { default: css }] = await Promise.all([import("maplibre-gl"), import("pmtiles"), import("maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url"), import("maplibre-gl/dist/maplibre-gl.css?inline")]);
  const style = document.createElement("style"); style.textContent = css; document.head.prepend(style);
  gl.setWorkerUrl(worker); gl.addProtocol("pmtiles", new Protocol().tile);
  const road = (id: string, kinds: string[], width: number, minzoom: number) => ({ id, type: "line" as const, source: "base", "source-layer": "roads", minzoom, filter: ["in", ["get", "kind"], ["literal", kinds]] as any, paint: { "line-color": "#5468B8", "line-width": width } });
  const line = (id: string, color: string, width: number, dash: number[]) => ({ id, type: "line" as const, source: id, filter: ["==", ["get", "part"], "edge"] as any, layout: { "line-cap": "round" as const, "line-join": "round" as const }, paint: { "line-color": color, "line-width": width, "line-dasharray": dash } });
  const src = () => ({ type: "geojson" as const, data: empty });
  const m = new gl.Map({
    container: "map", bounds: [[88.89, 25.46], [89.71, 26.29]], fitBoundsOptions: { padding: 10 }, minZoom: 7.5, maxZoom: 15.5, maxBounds: [[88.85, 25.35], [89.9, 26.4]],
    dragRotate: false, pitchWithRotate: false, attributionControl: false, cooperativeGestures: false, fadeDuration: 0,
    locale: { "NavigationControl.ZoomIn": D.t.zoomIn, "NavigationControl.ZoomOut": D.t.zoomOut },
    style: { version: 8, sources: { base: { type: "vector", url: `pmtiles://${location.origin}${D.base}map/base.pmtiles` }, area: { type: "geojson", data: `${location.origin}${D.base}map/area.json` }, border: { type: "geojson", data: `${location.origin}${D.base}map/unions.json` }, lost: src(), edge: src(), was: src() },
      layers: [
        { id: "cloth", type: "background", paint: { "background-color": "#1F2F70" } },
        { id: "water", type: "fill", source: "base", "source-layer": "water", filter: ["==", ["geometry-type"], "Polygon"], paint: { "fill-color": "#33489A" } },
        // Inside our area only our own river is drawn; the base map has an old outline of the Teesta.
        { id: "area", type: "fill", source: "area", paint: { "fill-color": "#1F2F70" } },
        { id: "river", type: "fill", source: "edge", filter: ["==", ["get", "part"], "water"], paint: { "fill-color": "#33489A" } },
        road("small", ["minor_road"], 0.6, 12), road("medium", ["medium_road"], 0.9, 10), road("big", ["major_road", "highway"], 1.4, 7),
        { id: "border", type: "line", source: "border", minzoom: 9.5, paint: { "line-color": "#9DAEE3", "line-width": 0.8, "line-opacity": 0.55, "line-dasharray": [1, 3] } },
        line("was", "#9DAEE3", 1.3, [3, 3]),
        { id: "lostback", type: "line", source: "lost", filter: ["==", ["get", "status"], "confirmed"], paint: { "line-color": "#FF7A8A", "line-width": 1.2 } },
        line("edge", "#fff", 2.4, [2, 2.4]),
      ] },
  });
  map = m; m.touchZoomRotate.disableRotation(); m.keyboard.disableRotation();
  m.addControl(new gl.NavigationControl({ showCompass: false }), "top-right"); m.addControl(new gl.AttributionControl({ compact: false, customAttribution: `<a href="https://www.openstreetmap.org/copyright">${D.t.credit}</a>` }), "bottom-right");
  m.on("load", () => {
    for (const k of ["satin", "cross", "dots"] as const) m.addImage(k, stitch(k), { pixelRatio: 2 });
    m.addLayer({ id: "flood", type: "fill", source: "border", filter: ["==", ["get", "state"], "cannot_tell"], paint: { "fill-pattern": "dots" } }, "was");
    m.addLayer({ id: "lost", type: "fill", source: "lost", filter: ["==", ["get", "status"], "confirmed"], paint: { "fill-pattern": "satin" } }, "lostback");
    m.addLayer({ id: "watch", type: "fill", source: "lost", filter: ["==", ["get", "status"], "watch"], paint: { "fill-pattern": "cross" } }, "lostback");
    ready = true; say.hidden = true;
    for (const [name, , lon, lat] of Object.values(D.unions)) { const e = document.createElement("span"); e.className = "label"; e.textContent = name; e.setAttribute("aria-hidden", "true"); new gl.Marker({ element: e }).setLngLat([lon, lat]).addTo(m); }
    const names = () => $("map").classList.toggle("named", m.getZoom() >= 10.4); m.on("zoom", names); names();
    const u = D.unions[new URLSearchParams(location.search).get("u") ?? ""]; if (u) m.jumpTo({ center: [u[2], u[3]], zoom: 11.6 }), names();
    const bar = document.createElement("div"); bar.className = "bar"; $("map").append(bar);
    const scale = () => { const c = m.getCenter(), px = (40075 * Math.cos((c.lat * Math.PI) / 180)) / (512 * 2 ** m.getZoom()), km = [20, 10, 5, 2, 1, 0.5, 0.2].find((k) => k / px <= 110) ?? 0.2;
      bar.style.width = `${km / px}px`; bar.textContent = `${new Intl.NumberFormat(document.documentElement.lang === "bn" ? "bn-BD" : "en-GB").format(km)} ${D.t.km}`; };
    m.on("move", scale); scale();
    show(+year.value);
  });
  m.on("click", (e) => {
    const b = 9, hit = m.queryRenderedFeatures([[e.point.x - b, e.point.y - b], [e.point.x + b, e.point.y + b]], { layers: ["lost", "watch", "flood"] })[0]; if (!hit) return;
    const id = hit.properties.union ?? hit.properties.id, u = D.unions[id]; if (!u) return;
    const box = document.createElement("div"), name = document.createElement("b"), where = document.createElement("span"), a = document.createElement("a");
    name.textContent = u[0]; where.textContent = u[1]; a.textContent = D.t.open; a.href = `${D.place}${id}/`; box.append(name, where, a);
    new gl.Popup({ maxWidth: "240px" }).setLngLat(e.lngLat).setDOMContent(box).addTo(m);
  });
}
$("slider").hidden = false;
year.addEventListener("input", () => show(+year.value));
$("prev").addEventListener("click", () => show(+year.value - 1)); $("next").addEventListener("click", () => show(+year.value + 1));
show(+year.value);
open().catch((e) => { console.warn(e); say.hidden = false; say.textContent = D.t.fail; });
