import json
import subprocess
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class StaticContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        subprocess.run([sys.executable, str(ROOT / "tools" / "build_site.py"), "validate"], check=True)
        subprocess.run([sys.executable, str(ROOT / "tools" / "build_site.py"), "build"], check=True)
        cls.routes = json.loads((ROOT / "routes.json").read_text(encoding="utf-8-sig"))["routes"]
        cls.site = ROOT / "site"

    def test_every_get_route_maps_to_an_existing_json_fixture(self):
        catalog = json.loads((self.site / "route-catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(len(catalog["routes"]), len(self.routes))
        catalog_by_path = {item["path"]: item for item in catalog["routes"]}
        for route in self.routes:
            item = catalog_by_path[route["path"]]
            source = self.site / "fixtures" / item["fixture"]
            self.assertTrue(source.is_file(), route["fixture"])
            payload = json.loads(source.read_text(encoding="utf-8"))
            self.assertIsNotNone(payload)

    def test_overview_layers_and_water_geojson_contract(self):
        fixture_set = json.loads((self.site / "route-catalog.json").read_text(encoding="utf-8"))["fixtureSet"]
        fixture_root = self.site / "fixtures" / fixture_set / "geospatial"
        layers = json.loads((fixture_root / "layers.json").read_text(encoding="utf-8"))
        ids = {layer["id"] for layer in layers}
        self.assertTrue({"water", "wetlands", "lakes", "rivers", "streams", "dams", "forest", "mining", "agriculture", "council", "land"}.issubset(ids))
        self.assertTrue(all("Synthetic" not in layer["description"] for layer in layers))
        for layer_id in ("wetlands", "lakes", "rivers", "streams", "dams"):
            collection = json.loads((fixture_root / f"{layer_id}.json").read_text(encoding="utf-8"))
            self.assertEqual(collection["type"], "FeatureCollection")
            self.assertEqual(len(collection["features"]), 10)
            self.assertTrue(all(feature["geometry"] is not None for feature in collection["features"]))
            for feature in collection["features"]:
                self.assertIn("province", feature["properties"])
                self.assertIn("district", feature["properties"])
                self.assertIn("__pipeline", feature["properties"])
                self.assertEqual(feature["properties"]["__pipeline"]["sourceSystem"], "HOTOSM-OpenStreetMap")
                self.assertIn("sourceFeatureId", feature["properties"]["__pipeline"])
                self.assertEqual(feature["properties"]["sourceLicense"], "ODbL-1.0")
                self.assertIn("Source-derived local preview", feature["properties"]["caveat"])
                self.assertNotIn("observedAt", feature["properties"])
                positions = list(self.positions(feature["geometry"]["coordinates"]))
                self.assertTrue(positions)
                for longitude, latitude in positions:
                    self.assertGreaterEqual(longitude, 20.5)
                    self.assertLessEqual(longitude, 34.5)
                    self.assertGreaterEqual(latitude, -19.5)
                    self.assertLessEqual(latitude, -3.0)
        self.assertEqual({feature["geometry"]["type"] for feature in json.loads((fixture_root / "rivers.json").read_text(encoding="utf-8"))["features"]}, {"LineString"})
        self.assertEqual({feature["geometry"]["type"] for feature in json.loads((fixture_root / "streams.json").read_text(encoding="utf-8"))["features"]}, {"LineString"})
        self.assertTrue({"Polygon"}.issubset({feature["geometry"]["type"] for feature in json.loads((fixture_root / "wetlands.json").read_text(encoding="utf-8"))["features"]}))
        unavailable = ("forest", "mining", "council", "land")
        for layer_id in unavailable:
            collection = json.loads((fixture_root / f"{layer_id}.json").read_text(encoding="utf-8"))
            self.assertEqual(collection["type"], "FeatureCollection")
            self.assertEqual(collection["features"], [])
        provenance = json.loads((ROOT / "fixtures" / "geospatial" / "source-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(provenance["datasetId"], "zambia-waterways")
        self.assertEqual(provenance["license"], "ODbL-1.0")
        self.assertFalse(provenance["publishable"])
        self.assertEqual(provenance["selectedPreviewCounts"], {layer_id: 10 for layer_id in ("wetlands", "lakes", "rivers", "streams", "dams")})
        streams = json.loads((fixture_root / "streams.json").read_text(encoding="utf-8"))
        self.assertTrue(all(feature["properties"].get("waterway") == "stream" for feature in streams["features"]))

    def test_processed_agriculture_and_water_responses_are_source_backed(self):
        agriculture = json.loads((ROOT / "fixtures" / "geospatial" / "agriculture.json").read_text(encoding="utf-8"))
        boundaries = json.loads((ROOT / "fixtures" / "geospatial" / "agriculture-boundaries.json").read_text(encoding="utf-8"))
        observations = json.loads((ROOT / "fixtures" / "geospatial" / "agriculture-field-observations.json").read_text(encoding="utf-8"))
        water_features = json.loads((ROOT / "fixtures" / "geospatial" / "water-features.json").read_text(encoding="utf-8"))
        manifest = json.loads((ROOT / "fixtures" / "geospatial" / "agriculture-source-manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(agriculture["type"], "FeatureCollection")
        self.assertEqual(len(agriculture["features"]), 18)
        self.assertEqual(boundaries["total"], 18)
        self.assertGreater(observations["total"], 0)
        self.assertEqual(observations["total"], len(observations["items"]))
        self.assertEqual(water_features["total"], 50)
        self.assertEqual(water_features["total"], len(water_features["items"]))
        self.assertFalse(manifest["publication"]["publicVisible"])
        self.assertTrue(all("not cadastral" in feature["properties"]["caveat"].lower() for feature in agriculture["features"]))
        self.assertTrue(all(item["unit"] == "index" and item["geometryPrivacy"] == "Exact" for item in observations["items"]))
        self.assertTrue(all(item["value"] is not None and item["observedAt"].endswith("Z") for item in observations["items"]))

    @staticmethod
    def positions(value):
        if isinstance(value, list):
            if len(value) >= 2 and all(isinstance(coordinate, (int, float)) for coordinate in value[:2]):
                yield value[0], value[1]
            else:
                for item in value:
                    yield from StaticContractTests.positions(item)

    def test_static_host_headers_allow_ui_read_requests_without_credentials(self):
        headers = (self.site / "_headers").read_text(encoding="utf-8")
        self.assertIn("Cache-Control: public, max-age=31536000, immutable", headers)
        function = (ROOT / "functions" / "api" / "[[path]].js").read_text(encoding="utf-8")
        self.assertIn('const ALLOWED_METHODS = "GET, HEAD, POST, OPTIONS"', function)
        self.assertIn('"Access-Control-Allow-Origin": "*"', function)
        self.assertIn("X-GeoAtlas-Scope", function)
        self.assertIn("X-Correlation-ID", function)
        self.assertIn("X-Geo-Contract-Version", function)
        self.assertNotIn("Access-Control-Allow-Credentials", function)

    def test_catalog_routes_are_gateway_shaped_and_include_read_only_analysis(self):
        paths = {route["path"] for route in self.routes}
        self.assertTrue(paths)
        self.assertTrue(all(path.startswith("/api/public/geospatial/") for path in paths))
        self.assertIn("/api/public/geospatial/analysis", paths)
        analysis = next(route for route in self.routes if route["path"] == "/api/public/geospatial/analysis")
        self.assertEqual(analysis["method"].upper(), "POST")
        self.assertTrue(analysis["readOnly"])

    def test_site_landing_page_is_marked_as_test_only(self):
        landing = (self.site / "index.html").read_text(encoding="utf-8")
        self.assertIn("UI testing only", landing)
        self.assertIn("not a production API", landing)


if __name__ == "__main__":
    unittest.main()

