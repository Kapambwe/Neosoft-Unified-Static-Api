# Neosoft Unified Static API

Public, static JSON fixture host for Neosoft UI integration testing. This is a test data service, not a production API and not an authority for decisions.

Production requests use `UI -> API Gateway -> Accounting.Unified.Api -> PostgreSQL`. Test deployments use the same UI routes and contracts with `Gateway:BaseUrl` pointed at this Pages site's `/api/` path.

## GitHub Pages

GitHub Actions validates fixtures, builds the static route files, and deploys them to GitHub Pages on pushes to `main` and manual dispatch. The generated route manifest is `github-pages-route-manifest.json`. API responses are JSON bodies in `index.html` files, which allows GitHub Pages pretty URLs and nested routes to coexist. The route manifest reports parameterized routes that could not be expanded and unsupported methods. Query parameters do not change static responses, and POST analysis is not available.

Because Pages does not set JSON content type for the `index.html` response files, consumers should deserialize the response body as JSON without relying on the response MIME type. Host the UI on the same origin for browser access without CORS. A separate UI origin needs a CORS-enabled proxy.

## Local validation

Requires Python 3.12+ and Node.js 22+.

```powershell
python tools/build_site.py validate
python -m unittest discover -s tests -v
node --test tests/*.test.mjs
python tools/build_site.py build
python tools/build_github_pages_site.py --output .tmp/github-pages-candidate
```

## Fixture provenance and limits

Fixtures must retain source provenance and accurately represent what the source data contains. Preview data may be incomplete and must not be presented as authoritative. Review `fixtures/geospatial/source-manifest.json` and `fixtures/geospatial/response-fixture-manifest.json` before using any fixture. Do not add invented geographic attributes or use this repository for sensitive or personal data.

Cloudflare Pages support remains available through `functions/` and `wrangler.toml`. GitHub Pages only serves the generated static GET files.
