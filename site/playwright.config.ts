import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests", fullyParallel: true, workers: 2, reporter: "line",
  use: { baseURL: "http://localhost:4321/teesta-par/", viewport: { width: 360, height: 740 } },
  webServer: { command: "npx astro preview --port 4321", url: "http://localhost:4321/teesta-par/", reuseExistingServer: true },
});
