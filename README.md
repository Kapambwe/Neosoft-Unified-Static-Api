# Neosoft Unified Static API

Public, static JSON fixture host for Neosoft UI integration testing. This is a test data service, not a production API and not an authority for decisions.

Production requests use `UI -> API Gateway -> Accounting.Unified.Api -> PostgreSQL`. Test deployments use the same UI routes and contracts with `Gateway:BaseUrl` pointed at this Pages site's `/api/` path.

## Hosted API

GitHub Pages is configured to serve the `gh-pages` branch at [https://kapambwe.github.io/Neosoft-Unified-Static-Api/](https://kapambwe.github.io/Neosoft-Unified-Static-Api/). API route bodies are JSON stored in `index.html` files. GitHub Pages redirects extensionless paths to their trailing-slash form. Responses are served with an HTML content type, so clients must deserialize the body as JSON without requiring an `application/json` MIME type.

The UI and this API must share an origin for browser access without a CORS proxy. A UI on a different hostname needs a CORS-enabled proxy. Configure the UI base URL as:

```text
https://kapambwe.github.io/Neosoft-Unified-Static-Api/api/
```

The static files cannot vary by query string, execute POST analysis, or resolve arbitrary parameterized paths. Known waterbody detail IDs are expanded from the checked-in fixture collection. See `github-pages-route-manifest.json` on the Pages site for the generated route coverage and limitations.

## Local validation and build

Requires Python 3.12+ and Node.js 22+.

```powershell
python tools/build_site.py validate
python -m unittest discover -s tests -v
node --test tests/*.test.mjs
python tools/build_site.py build
python tools/build_github_pages_site.py --output .tmp/github-pages-candidate
```

Publish the generated candidate contents to the configured `gh-pages` branch after reviewing its route manifest. Keep the `main` branch as source and the `gh-pages` branch as deployable output.

## Fixture provenance and limits

Fixtures must retain source provenance and accurately represent what the source data contains. Preview data may be incomplete and must not be presented as authoritative. Review `fixtures/geospatial/source-manifest.json` and `fixtures/geospatial/response-fixture-manifest.json` before using any fixture. Do not add invented geographic attributes or sensitive or personal data.

Cloudflare Pages support remains available through `functions/` and `wrangler.toml`. GitHub Pages only serves the generated static GET files.
