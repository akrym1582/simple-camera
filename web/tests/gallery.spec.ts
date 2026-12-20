import { test, expect, type Page, type Download } from "@playwright/test";
import { readFile } from "node:fs/promises";
import { createHash, randomUUID } from "node:crypto";
import jpeg from "jpeg-js";
import { zipSync, unzipSync } from "fflate";

const origin = "http://192.168.4.1";
const hash = (b: Uint8Array) => createHash("sha256").update(b).digest("hex");
function fixture(seed: number, width: number) {
  const height = (width * 9) / 16;
  const data = Buffer.alloc(width * height * 4);
  const colors = [
    [135, 208, 218],
    [251, 183, 117],
    [132, 171, 146],
    [62, 121, 132],
    [255, 226, 170],
  ];
  for (let y = 0; y < height; y++)
    for (let x = 0; x < width; x++) {
      const u = x / width,
        v = y / height;
      const shade =
        v > 0.78 + 0.14 * Math.sin(u * 6 + seed)
          ? 3
          : v > 0.55 + 0.13 * Math.cos(u * 9 + seed)
            ? 2
            : Math.hypot(u - 0.54, (v - 0.31) * 0.5625) < 0.095
              ? 4
              : seed % 2;
      data.set([...colors[shade], 255], (y * width + x) * 4);
    }
  return jpeg.encode({ width, height, data }, 90).data;
}
const photos = [0, 1, 2, 3, 4, 5].map((i) => ({
  thumb: fixture(i, 128),
  file: fixture(i, 640),
}));
const button = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const download = async (d: Download) => readFile(await d.path());

async function setup(page: Page, count = 6, state = "registered") {
  const mock = {
    state,
    broken: false,
    interrupt: "",
    thumbs: 0,
    requests: 0,
    unexpected: 0,
    files: 0,
    logs: 0,
  };
  const csrf = randomUUID();
  const ids = Array.from({ length: count }, (_, i) => (i ? "p" + i : "sample"));
  page.on("console", (msg) => {
    if (msg.type() === "log" || msg.text().includes(csrf)) mock.logs++;
  });
  await page.context().setOffline(true);
  await page.context().route("**/*", async (route) => {
    const req = route.request();
    const { pathname: path, origin: host, search } = new URL(req.url());
    const reject = () => {
      mock.unexpected++;
      return route.abort();
    };
    if (host !== origin || search) return reject();
    if (path === "/" || /^\/assets\/[\w-]+\.(js|css)$/.test(path))
      return route.fulfill({
        path: "dist" + (path === "/" ? "/index.html" : path),
      });
    if (
      req.method() === "POST" &&
      (req.headers()["x-csrf-token"] !== csrf ||
        req.headers().origin !== origin)
    )
      return reject();
    if (path === "/api/pair/status")
      return route.fulfill({ json: { state: mock.state, csrf } });
    if (path === "/api/pair" && req.method() === "POST") {
      mock.state = "pending";
      return route.fulfill({ status: 202, json: { state: "pending" } });
    }
    mock.requests++;
    if (mock.state !== "registered") return route.fulfill({ status: 401 });
    if (mock.interrupt === "short" && path === "/api/export")
      return route.fulfill({
        contentType: "application/zip",
        headers: { "content-length": "100" },
        body: Buffer.from("PK"),
      });
    if (mock.interrupt && path.endsWith(mock.interrupt))
      return route.abort("connectionreset");
    if (path === "/api/photos")
      return route.fulfill({ json: { photos: ids.map((id) => ({ id })) } });
    if (path === "/api/export" && req.method() === "POST") {
      const selected: string[] = req.postDataJSON().ids;
      if (!selected.length || selected.some((id) => !ids.includes(id)))
        return reject();
      const zip = zipSync(
        Object.fromEntries(
          selected.map((id) => [id + ".jpg", photos[ids.indexOf(id) % 6].file]),
        ),
      );
      return route.fulfill({
        contentType: "application/zip",
        body: Buffer.from(zip),
      });
    }
    const parts = path.split("/");
    const n = ids.indexOf(parts[3]);
    if (n < 0 || parts.length !== 5 || !["thumb", "file"].includes(parts[4]))
      return reject();
    const thumb = parts[4] === "thumb";
    if (thumb) mock.thumbs++;
    else mock.files++;
    return route.fulfill({
      contentType: "image/jpeg",
      body:
        thumb && mock.broken && n === 0
          ? Buffer.from("bad")
          : photos[n % 6][thumb ? "thumb" : "file"],
    });
  });
  await page.goto(origin);
  return mock;
}

test("registration, approval, expiry and privacy", async ({ page }) => {
  const m = await setup(page, 6, "idle");
  await button(page, "このスマホを登録").click();
  await expect(page.getByText("承認を待っています")).toBeVisible();
  expect(m.requests).toBe(0);
  m.state = "registered";
  await expect(page.getByAltText("写真 1")).toBeVisible();
  m.state = "idle";
  await button(page, "写真 1 を拡大").click();
  await expect(button(page, "このスマホを登録")).toBeVisible();
  await expect(page.locator("img")).toHaveCount(0);
  expect(page.url()).toBe(origin + "/");
  expect(
    await page.evaluate(() => localStorage.length + sessionStorage.length),
  ).toBe(0);
  expect(m.unexpected + m.logs).toBe(0);
});

test("empty gallery at 320px", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 620 });
  const m = await setup(page, 0);
  await expect(page.getByText("写真はまだありません")).toBeVisible();
  expect(m.thumbs + m.files + m.unexpected).toBe(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    320,
  );
});

test("lazy grid and broken thumbnail at phone width", async ({ page }) => {
  const m = await setup(page, 1000, "idle");
  m.broken = true;
  await button(page, "このスマホを登録").click();
  m.state = "registered";
  await expect(page.getByLabel("プレビューなし")).toBeVisible();
  await expect(page.getByAltText("写真 2", { exact: true })).toBeVisible();
  expect(m.thumbs).toBeLessThan(36);
  expect(m.files).toBe(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    375,
  );
  await button(page, "もっと見る").click();
  await expect(button(page, "写真 72 を拡大")).toBeAttached();
  expect(m.unexpected).toBe(0);
});

test("original bytes and selected archive", async ({ page }) => {
  const m = await setup(page);
  await button(page, "写真 1 を拡大").click();
  await expect(page.getByAltText("拡大写真")).toBeVisible();
  const original = page.waitForEvent("download");
  await button(page, "原寸で保存").click();
  expect(hash(await download(await original))).toBe(hash(photos[0].file));
  await button(page, "閉じる").click();
  for (const i of [1, 3]) await button(page, "写真 " + i + " を選択").click();
  const archive = page.waitForEvent("download");
  await button(page, "2枚を ZIP 保存").click();
  const entries = unzipSync(await download(await archive));
  expect(Object.keys(entries).sort()).toEqual(["p2.jpg", "sample.jpg"]);
  expect(hash(entries["sample.jpg"])).toBe(hash(photos[0].file));
  expect(hash(entries["p2.jpg"])).toBe(hash(photos[2].file));
  await button(page, "選択解除").click();
  await expect(page.locator("footer")).toHaveCount(0);
  expect(m.unexpected + m.logs).toBe(0);
});

for (const path of ["/file", "/export", "short"])
  test("interrupted " + path + " and reconnect", async ({ page }) => {
    const m = await setup(page);
    let saved = false;
    page.on("download", () => {
      saved = true;
    });
    m.interrupt = path;
    if (path === "/file") await button(page, "写真 1 を拡大").click();
    else {
      await button(page, "写真 1 を選択").click();
      await button(page, "1枚を ZIP 保存").click();
    }
    await expect(button(page, "再接続")).toBeVisible();
    await expect(page.locator("img")).toHaveCount(0);
    m.interrupt = "";
    await button(page, "再接続").click();
    await expect(page.getByAltText("写真 1")).toBeVisible();
    expect(saved).toBe(false);
    expect(m.unexpected).toBe(0);
  });

test("expired pending request stays private", async ({ page }) => {
  const m = await setup(page, 6, "pending");
  await expect(page.getByText("承認を待っています")).toBeVisible();
  m.state = "idle";
  await expect(page.getByText(/期限が切れました/)).toBeVisible();
  expect(m.requests + m.unexpected).toBe(0);
});
