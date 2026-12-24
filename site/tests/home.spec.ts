import AxeBuilder from "@axe-core/playwright";
import { expect, test } from "@playwright/test";

// Bangla য় can be typed two ways; compare in one form, and search must accept both.
const KAPASIA = "কাপাসিয়া".normalize("NFC").replace(/\u09af\u09bc/g, "\u09df");
for (const q of ["Kapasia", "কাপাসি\u09af\u09bcা", "কাপাসি\u09dfা", "kapashia", "কাপাশিয়া"])
  test(`search finds Kapasia from "${q}"`, async ({ page }) => {
    await page.goto("./"); await page.fill("#q", q);
    await expect(page.locator("#found a").first()).toContainText(KAPASIA);
    await page.press("#q", "Enter"); await page.keyboard.press("Enter");
    await expect(page.locator("h1")).toHaveText(KAPASIA);
  });

test("search by upazila lists its unions; nonsense says so", async ({ page }) => {
  await page.goto("en/"); await page.fill("#q", "Dimla");
  await expect(page.locator("#say")).toHaveText("7 places found");
  await page.fill("#q", "zzzzqq"); await expect(page.locator("#found a")).toHaveCount(0);
  await expect(page.locator("#say")).toContainText("Nothing found");
});

const spots = [[89.37, 25.85, "#found a >> nth=0", "Khuniagachh"], [90.41, 23.81, "#say", "km from the Teesta"]] as const;
for (const [longitude, latitude, where, text] of spots)
  test(`near me answers "${text}" and sends nothing`, async ({ page, context }) => {
    await context.grantPermissions(["geolocation"]); await context.setGeolocation({ longitude, latitude });
    await page.goto("en/", { waitUntil: "networkidle" });
    const sent: string[] = []; page.on("request", (r) => sent.push(r.url()));
    await page.click("#near"); await expect(page.locator(where)).toContainText(text); expect(sent).toEqual([]);
  });

test("language switch keeps the same place", async ({ page }) => {
  await page.goto("place/dimla-tepa-kharibari/"); await page.click(".lang");
  await expect(page).toHaveURL(/\/en\/place\/dimla-tepa-kharibari\/$/); await expect(page.locator("h1")).toHaveText("Tepa Kharibari");
});

test("old-data notice appears after 15 days, not before", async ({ page }) => {
  const last = await (await page.goto("./"), page.locator("#stale").getAttribute("data-last"));
  await page.clock.setFixedTime(new Date(Date.parse(last!) + 14 * 864e5)); await page.reload(); await expect(page.locator("#stale")).toBeHidden();
  await page.clock.setFixedTime(new Date(Date.parse(last!) + 16 * 864e5)); await page.reload(); await expect(page.locator("#stale")).toBeVisible();
});

test("every page has the image date and the not-official line; never says safe", async ({ page }) => {
  for (const p of ["./", "place/aditmari-bhadai/"]) {
    await page.goto(p); await expect(page.locator("footer")).toContainText("সর্বশেষ ছবি"); await expect(page.locator("footer")).toContainText("সরকারি সতর্কবার্তা নয়");
    expect(await page.locator("body").innerText()).not.toContain("নিরাপদ");
  }
  for (const p of ["en/", "en/place/aditmari-bhadai/"]) { await page.goto(p); expect((await page.locator("body").innerText()).toLowerCase()).not.toMatch(/\bsafe\b|no danger/); }
});

for (const width of [360, 1280]) for (const p of ["./", "en/"])
  test(`accessible and no sideways scroll: ${p} at ${width}`, async ({ page }) => {
    await page.setViewportSize({ width, height: 800 }); await page.emulateMedia({ reducedMotion: "reduce" }); await page.goto(p);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0);
    const r = await new AxeBuilder({ page }).analyze();
    expect(r.violations.map((v) => `${v.id}: ${v.nodes.slice(0, 2).map((n) => n.html.slice(0, 90))}`)).toEqual([]);
  });

test("first load stays under 200 KB", async ({ page }) => {
  const { gzipSync } = await import("node:zlib"); let bytes = 0;
  page.on("response", async (r) => { const b = await r.body().catch(() => Buffer.alloc(0)); bytes += r.url().endsWith(".woff2") ? b.length : gzipSync(b).length; });
  await page.goto("./", { waitUntil: "networkidle" }); console.log("first load KB", Math.round(bytes / 1024)); expect(bytes).toBeLessThan(200 * 1024);
});
