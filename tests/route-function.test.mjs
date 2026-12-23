import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { onRequest } from "../functions/api/[[path]].js";

const site = new URL("../site/", import.meta.url);

async function request(path, method = "GET", headers = {}) {
  const req = new Request(`https://static-test.example${path}`, { method, headers });
  const env = {
    ASSETS: {
      async fetch(url) {
        const assetUrl = url instanceof Request ? new URL(url.url) : new URL(url);
        const relative = assetUrl.pathname.replace(/^\//, "");
        try {
          const body = await readFile(new URL(relative, site));
          const type = relative.endsWith(".json") ? "application/json; charset=utf-8" : "application/octet-stream";
          return new Response(body, { headers: { "Content-Type": type } });
        } catch {
          return new Response("Not found", { status: 404 });
        }
      }
    }
  };
  return onRequest({ request: req, env });
}

test("Overview catalogue uses the shared PublicMapLayer contract", async () => {
  const response = await request("/api/public/geospatial/layers");
  assert.equal(response.status, 200);
  const layers = await response.json();
  assert.ok(Array.isArray(layers));
  assert.ok(layers.every(layer =>
    typeof layer.id === "string" &&
    typeof layer.name === "string" &&
    Number.isInteger(layer.domain) &&
    typeof layer.description === "string" &&
    typeof layer.color === "string" &&
    typeof layer.defaultVisible === "boolean"));
  assert.equal(layers.find(layer => layer.id === "land-cover")?.defaultVisible, true);
});

test("Generic Overview land-cover route returns district-tagged GeoJSON", async () => {
  const response = await request("/api/public/geospatial/layers/land-cover/features");
  assert.equal(response.status, 200);
  const collection = await response.json();
  assert.equal(collection.type, "FeatureCollection");
  assert.ok(collection.features.length > 0);
  assert.equal(collection.features[0].properties.districtId, "zmb-ndola");
  assert.equal(collection.features[0].properties.districtName, "Ndola");
});

test("GET returns the mapped JSON fixture and CORS headers", async () => {
  const response = await request("/api/public/geospatial/layers/wetlands/features?province=Luapula");
  assert.equal(response.status, 200);
  assert.equal(response.headers.get("access-control-allow-origin"), "*");
  assert.match(response.headers.get("content-type"), /application\/json/);
  const body = await response.json();
  assert.equal(body.type, "FeatureCollection");
  assert.ok(body.features.length > 0);
});

test("OPTIONS preflight is answered without touching a fixture", async () => {
  const response = await request("/api/public/geospatial/layers", "OPTIONS", {
    Origin: "https://ui.example",
    "Access-Control-Request-Method": "GET",
    "Access-Control-Request-Headers": "x-geoatlas-scope, x-correlation-id, x-geo-contract-version"
  });
  assert.equal(response.status, 204);
  assert.equal(response.headers.get("access-control-allow-origin"), "*");
  assert.match(response.headers.get("access-control-allow-headers"), /X-GeoAtlas-Scope/);
  assert.match(response.headers.get("access-control-allow-headers"), /X-Correlation-ID/);
  assert.match(response.headers.get("access-control-allow-headers"), /X-Geo-Contract-Version/);
});

test("HEAD resolves the same route without returning a response body", async () => {
  const response = await request("/api/public/geospatial/layers/wetlands/features", "HEAD");
  assert.equal(response.status, 200);
  assert.equal(await response.text(), "");
  assert.match(response.headers.get("content-type"), /application\/json/);
});

test("writes are rejected and unknown reads use a JSON 404 envelope", async () => {
  const write = await request("/api/public/geospatial/land/reports", "POST");
  assert.equal(write.status, 405);
  assert.match(write.headers.get("allow"), /POST/);

  const missing = await request("/api/public/geospatial/not-configured");
  assert.equal(missing.status, 404);
  assert.equal((await missing.json()).status, 404);
});

test("every configured GET route resolves, including parameterized paths", async () => {
  const catalog = JSON.parse(await readFile(new URL("../site/route-catalog.json", import.meta.url), "utf8"));
  for (const route of catalog.routes.filter(item => item.method === "GET")) {
    const path = route.path.replace(/\{[^}]+\}/g, "fixture-id");
    const response = await request(path);
    assert.equal(response.status, 200, `${route.method} ${route.path}`);
    assert.ok(response.headers.get("content-type"));
  }
});

test("read-only analysis POST returns a typed result and writes stay disabled", async () => {
  const analysis = await request("/api/public/geospatial/analysis", "POST", { "Content-Type": "application/json" });
  assert.equal(analysis.status, 200);
  const result = await analysis.json();
  assert.equal(result.features.type, "FeatureCollection");
  assert.ok(Array.isArray(result.metrics));
  assert.ok(Array.isArray(result.caveats));

  const reportWrite = await request("/api/public/geospatial/land/reports", "POST", { "Content-Type": "application/json" });
  assert.equal(reportWrite.status, 405);
});
