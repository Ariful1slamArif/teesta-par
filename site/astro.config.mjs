import { defineConfig } from "astro/config";

export default defineConfig({
  site: "https://ariful1slamarif.github.io",
  base: "/teesta-par",
  trailingSlash: "always",
  build: { inlineStylesheets: "always" },
  devToolbar: { enabled: false },
});
