import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";
import fs from "node:fs";

const read = (f: string) => JSON.parse(fs.readFileSync(`../data/${process.env.TEESTA_OUT ?? "out"}/${f}`, "utf8"));
const unions = read("unions.json").unions as any[], latest = read("latest.json");
const seasons = read("history.json").seasons as any[], shown = seasons.at(-1).season;
const lost = unions.find((u) => u.state === "confirmed") ?? unions.find((u) => u.state === "watch") ?? unions[0], calm = unions.find((u) => u.state === "no_change_seen") ?? unions.at(-1);
const SAY: Record<string, string> = { confirmed: "Confirmed erosion", watch: "Under water: flood or erosion", cannot_tell: "Cannot tell", no_change_seen: "No change seen" };

test("a union page shows its state, date, drawing, years and share links", async ({ page, request }) => {
  await page.goto(`en/place/${lost.id}/`);
  await expect(page.locator("h1")).toHaveText(lost.name_en); await expect(page.locator(".state")).toContainText(SAY[lost.state]);
  await expect(page.locator(".about")).toContainText("Latest image:"); await expect(page.locator(".two svg")).toHaveCount(2);
  await expect(page.locator(".past-years tbody tr")).toHaveCount(seasons.filter((s) => s.season !== latest.season).length);
  if (lost.buildings_nearby !== null) await expect(page.locator("main")).toContainText("within 200 metres");
  const wa = await page.getByRole("link", { name: "Send on WhatsApp" }).getAttribute("href");
  expect(decodeURIComponent(wa!)).toContain(`/en/place/${lost.id}/`); expect(decodeURIComponent(wa!)).toContain("Latest image");
  const image = new URL((await page.locator('meta[property="og:image"]').getAttribute("content"))!).pathname;
  const r = await request.get(`http://localhost:4321${image}`); expect(r.ok()).toBe(true); expect(r.headers()["content-type"]).toBe("image/png"); expect((await r.body()).length).toBeLessThan(300_000);
});

test("the accuracy page publishes the replay, misses and weak spots included", async ({ page }) => {
  const b = JSON.parse(fs.readFileSync("../data/backtest.json", "utf8"));
  await page.goto("en/accuracy/"); await expect(page.locator(".news li")).toHaveCount(b.of);
  for (const s of ["Pirgachha", `up to 41 of ${b.unions} unions`, "right by chance", "not a prediction", "45 days after it", "Nobody has checked"]) await expect(page.locator("main")).toContainText(s);
  await expect(page.locator(".news li").first()).toContainText(/after the news/); await expect(page.locator("footer")).toContainText("Made by Ariful Islam");
});

test("a place with no change says so with the date, and claims nothing more", async ({ page }) => {
  test.skip(calm.state !== "no_change_seen", "no such place in this image");
  await page.goto(`place/${calm.id}/`);
  await expect(page.locator(".about")).toContainText("তারিখের ছবিতে কোনো বদল দেখা যায়নি"); await expect(page.locator("main")).not.toContainText("২০০ মিটারের");
});

test("home lists each union once, under its own state", async ({ page }) => {
  await page.goto("en/"); const count = (s: string) => unions.filter((u) => u.state === s).length;
  for (const [id, state] of [["lost", "confirmed"], ["water", "watch"], ["unclear", "cannot_tell"], ["quiet", "no_change_seen"]])
    await expect(page.locator(`section[aria-labelledby="${id}"] li`)).toHaveCount(count(state));
  await expect(page.locator(".ask")).toContainText(`In the ${shown} monsoon, land went into the river in ${Object.keys(seasons.at(-1).unions).length} of`);
});

test("map: slider changes the year, the lists and the drawing", async ({ page }) => {
  test.slow();
  const bad: string[] = []; page.on("pageerror", (e) => bad.push(e.message)); page.on("response", (r) => r.status() >= 400 && bad.push(r.url()));
  await page.goto("en/map/"); await expect(page.locator("#map")).toHaveAttribute("data-year", String(shown), { timeout: 30_000 });
  await page.click("#prev"); await expect(page.locator("#shown")).toHaveText(String(shown - 1));
  await expect(page.locator("#map")).toHaveAttribute("data-year", String(shown - 1), { timeout: 15_000 });
  await expect(page.locator("#lists section:visible")).toHaveCount(1); await expect(page.locator("#lists section:visible h2")).toContainText(String(shown - 1));
  await page.focus("#year"); await page.keyboard.press("ArrowRight"); await expect(page.locator("#shown")).toHaveText(String(shown)); expect(bad).toEqual([]);
});

test("map page without scripts still lists every year", async ({ browser, baseURL }) => {
  const c = await browser.newContext({ javaScriptEnabled: false, baseURL }), page = await c.newPage(); await page.goto("en/map/");
  await expect(page.locator("#lists section")).toHaveCount(seasons.length); await expect(page.locator("#lists section").last()).toBeVisible(); await c.close();
});

test("works offline after one visit, and is honest about pages it does not have", async ({ page, context }) => {
  await page.goto("./"); await page.evaluate(() => navigator.serviceWorker.ready); await page.waitForFunction(() => !!navigator.serviceWorker.controller);
  await page.goto(`place/${lost.id}/`); await expect(page.locator("h1")).toHaveText(lost.name_bn);
  await context.setOffline(true);
  await page.goto("./"); await expect(page.locator("footer")).toContainText("সর্বশেষ ছবি"); await page.fill("#q", lost.name_en); await expect(page.locator("#found a").first()).toBeVisible();
  await page.goto(`place/${lost.id}/`); await expect(page.locator("h1")).toHaveText(lost.name_bn);
  await page.goto(`place/${calm.id}/`); await expect(page.locator("h1")).toHaveText("এই পাতাটি ফোনে রাখা নেই");
});

test("only official contacts: 999 and 333, and .gov.bd links", async ({ page }) => {
  await page.goto("en/help/");
  expect((await page.locator('main a[href^="tel:"]').evaluateAll((a) => a.map((x) => x.getAttribute("href")))).sort()).toEqual(["tel:333", "tel:999"]);
  for (const h of await page.locator("main ul a").evaluateAll((a) => a.map((x) => (x as HTMLAnchorElement).hostname))) expect(h).toMatch(/\.gov\.bd$/);
});

test("no page loads anything from another site or sets cookies", async ({ page, context }) => {
  const out: string[] = []; page.on("request", (r) => { if (!/^(http:\/\/localhost:4321|blob:|data:)/.test(r.url())) out.push(r.url()); });
  for (const p of ["./", `place/${lost.id}/`, "map/"]) await page.goto(p, { waitUntil: "networkidle" });
  expect(out).toEqual([]); expect(await context.cookies()).toEqual([]);
});

for (const [width, list] of [[360, ["map/", `place/${lost.id}/`, `en/place/${calm.id}/`, "help/"]], [1280, ["en/map/", `en/place/${lost.id}/`, "how/", "en/accuracy/"]]] as const)
  for (const p of list) test(`accessible and no sideways scroll: ${p} at ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 }); await page.goto(p); if (p.includes("map/")) await expect(page.locator("#map")).toHaveAttribute("data-year", /./, { timeout: 30_000 });
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0);
    const r = await new AxeBuilder({ page }).analyze();
    expect(r.violations.map((v) => `${v.id}: ${v.nodes.slice(0, 2).map((n) => n.html.slice(0, 110))}`)).toEqual([]);
  });

test("every internal link on the main pages opens", async ({ page, request }) => {
  const seen = new Set<string>();
  for (const p of ["./", "en/", "map/", "help/", "how/", "accuracy/", `en/place/${lost.id}/`]) { await page.goto(p); for (const h of await page.locator("a").evaluateAll((a) => a.map((x) => (x as HTMLAnchorElement).href.split("#")[0]))) if (h.startsWith("http://localhost:4321")) seen.add(h); }
  const bad = (await Promise.all([...seen].map(async (h) => ((await request.get(h)).ok() ? "" : h)))).filter(Boolean); expect(bad).toEqual([]);
});
