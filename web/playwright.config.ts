import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests",
  workers: 1,
  reporter: "list",
  timeout: 20000,
  use: {
    viewport: { width: 375, height: 750 },
    isMobile: true,
    hasTouch: true,
    serviceWorkers: "block",
    launchOptions: { executablePath: process.env.CHROMIUM_PATH },
  },
});
