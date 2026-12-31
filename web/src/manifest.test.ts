// @ts-expect-error -- node built-ins have no types in this project
import { readFileSync } from "node:fs";

test("the PWA manifest is Turkish, standalone, and uses the existing icons", () => {
  const manifest = JSON.parse(readFileSync("public/manifest.webmanifest", "utf8"));
  expect(manifest.display).toBe("standalone");
  expect(manifest.lang).toBe("tr");
  expect(manifest.name).toMatch(/[A-Za-zÇĞİÖŞÜçğıöşü]/);
  expect(manifest.short_name).toBeTruthy();
  expect(manifest.icons.map((i: { src: string }) => i.src)).toEqual(["/icon-192.png", "/icon-512.png"]);
  expect(manifest.theme_color).toBe("#1E5AA0");
  expect(manifest.background_color).toBe("#ECEFF2");
});

test("index.html links the manifest and theme colour", () => {
  const html = readFileSync("index.html", "utf8");
  expect(html).toContain('rel="manifest"');
  expect(html).toContain('href="/manifest.webmanifest"');
  expect(html).toContain('name="theme-color"');
  expect(html).toContain('content="#1E5AA0"');
  expect(html).not.toContain("serviceWorker");
  expect(html).not.toContain("service-worker");
});
