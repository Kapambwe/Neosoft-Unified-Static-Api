import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.build_github_pages_site import materialize


class GitHubPagesBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import subprocess
        import sys

        subprocess.run([sys.executable, str(ROOT / "tools" / "build_site.py"), "build"], check=True)

    def test_fixed_routes_become_collision_free_pretty_url_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            manifest = materialize(output)
            route = next(item for item in manifest["apiRoutes"] if item["path"] == "/api/public/geospatial/layers")
            payload = json.loads((output / route["file"]).read_text(encoding="utf-8"))
            self.assertTrue(isinstance(payload, list))
            self.assertTrue(route["file"].endswith("/index.html"))
            self.assertTrue((output / ".nojekyll").is_file())

    def test_materializes_known_waterbody_detail_ids(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / "site"
            manifest = materialize(output)
            self.assertGreater(len(manifest["expandedRoutes"]), 0)
            expanded = manifest["expandedRoutes"][0]
            body = json.loads((output / expanded["file"]).read_text(encoding="utf-8"))
            self.assertEqual(body["publicId"], expanded["key"])

    def test_reports_unavailable_templates_and_post_routes(self):
        with tempfile.TemporaryDirectory() as temporary:
            manifest = materialize(Path(temporary) / "site")
            self.assertTrue(manifest["unsupportedTemplates"])
            self.assertTrue(any(item["path"] == "/api/public/geospatial/analysis" for item in manifest["unsupportedMethods"]))


if __name__ == "__main__":
    unittest.main()
