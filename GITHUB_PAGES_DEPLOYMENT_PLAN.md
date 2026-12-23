# GitHub Pages deployment plan for Neosoft Unified Static API

## Goal

Deploy the Static API fixtures from GitHub Pages so the Geospatial Public WebApp can load the test data from a reachable HTTPS URL. Keep the UI using the same route paths and response DTOs as its Gateway-backed production configuration.

## Important hosting constraint

GitHub Pages serves static files and does not run Cloudflare Pages Functions. The current `functions/api/[[path]].js` dispatcher therefore will not execute on GitHub Pages. Gateway-style extensionless paths such as `/api/public/geospatial/layers` cannot be dynamically resolved by Pages unless the build emits physical files at those paths.

The deployment build must materialize every GET fixture as a path-addressable file and include a client-side/static route strategy. The current WebApp requests extensionless `/api/...` paths and expects JSON, so the preferred implementation is to have the generator emit an extensionless JSON file at each exact route path under the Pages artifact. Parameterized detail routes need a documented static strategy because a dynamic `{id}` route cannot be emitted as one file.

## Proposed deployment architecture

```text
GeospatialPublicWebApp (Development)
    -> https://<owner>.github.io/<repository>/api/...
    -> GitHub Pages static JSON files

GeospatialPublicWebApp (Production)
    -> /api/...
    -> API Gateway
```

The production sequence remains unchanged. Only the client-delivered Development `Gateway:BaseUrl` points at the GitHub Pages origin plus the repository subpath and `/api/`.

## Repository and Pages settings

1. Create or use a dedicated repository named `Neosoft.Unified.Static.Api`.
2. Keep the source files at the repository root, including `routes.json`, `fixtures/`, `tools/`, and `tests/`.
3. Configure GitHub Pages to deploy with GitHub Actions. Do not publish the repository root directly because the checked-in fixture sources and build scripts are not the API artifact.
4. Deploy only the generated `site/` directory.
5. Use the GitHub Pages URL form `https://<owner>.github.io/<repository>/` for a project site. A user or organization site has no repository subpath.
6. Configure HTTPS enforcement in repository Pages settings after the first successful publication.

## Build artifact requirements

Update `tools/build_site.py` so the generated site is correct under a project-site base path and emits all responses as static files.

- Emit `route-catalog.json` at the site root.
- Emit fixture files under versioned `fixtures/<fixtureSet>/...` paths as today.
- Emit extensionless route response files at `site/api/...` for the WebApp's exact non-parameterized GET paths. Each file should contain the fixture JSON itself so browsers receive `application/json` without requiring a redirect.
- Keep query strings compatible by ensuring fixture payloads include the complete bounded sample. GitHub Pages cannot filter or paginate these files at request time.
- For parameterized route templates such as `/water/waterbodies/{publicId}`, choose and document one of the following before enabling those WebApp calls:
  - Have the WebApp request a static index/collection and select the requested record client-side while retaining the same DTO, or
  - Use a deterministic query-keyed fixture contract and change both production and static service implementations together, or
  - Leave unsupported detail routes clearly unavailable in GitHub Pages and expose their exact static limitation in the UI.
- Do not emit fake success payloads for write routes. `POST /api/public/geospatial/land/reports` remains unsupported on Pages and should return a clear client-side disabled state. A static host cannot persist reports.
- A read-only analysis POST cannot be implemented by GitHub Pages as a JSON file response. Either move the analysis request to a GET contract shared with production and static hosts or keep that feature unavailable on Pages. Do not rely on the Cloudflare Function's `POST` behavior for GitHub Pages.
- Add a project-path-aware configuration check so links and asset URLs do not accidentally resolve from the domain root.

## GitHub Actions workflow

Create `.github/workflows/deploy-github-pages.yml` with these stages:

1. Check out the repository.
2. Set up a supported Python runtime.
3. Run fixture generation from checked-in processed sample inputs. CI should not depend on `C:\Dev\geospatial-intelligence` being present. Store approved, bounded source-derived fixtures in the repository or download an immutable, checksum-pinned release artifact.
4. Run `python tools/build_site.py validate`.
5. Run `python -m unittest discover -s tests -v`.
6. Run `node --test tests/*.test.mjs`.
7. Build the Pages artifact with exact route files and project-path handling.
8. Upload only `site/` with `actions/upload-pages-artifact`.
9. Deploy with `actions/deploy-pages` using the Pages deployment environment.
10. After deployment, run an HTTP smoke check against the published site for the layer catalogue, water GeoJSON, agriculture boundaries, CORS-independent same-origin access, and a missing route.

Pin third-party Actions to reviewed release tags or full commit SHAs according to repository policy. Give the workflow only the Pages permissions it needs, including `pages: write` and `id-token: write` for deployment.

## WebApp configuration

Set the Development API base URL to the published project URL and include the repository path:

```json
{
  "Gateway": {
    "BaseUrl": "https://<owner>.github.io/Neosoft.Unified.Static.Api/api/"
  },
  "Authentication": {
    "UseOidc": false
  }
}
```

The leading repository path is required for a GitHub project site. Do not use `/api/` alone unless the Pages site is hosted at the domain root. Keep Production configured for the API Gateway.

## CORS and response behavior

The UI and Pages site are usually cross-origin when the UI is hosted elsewhere. GitHub Pages does not provide a general per-route dynamic CORS function. Verify whether Pages returns suitable CORS headers for static JSON. If it does not, use one of these supported deployment arrangements:

- Host the UI and fixture JSON under the same origin.
- Put a CDN or reverse proxy in front of Pages to add the required `Access-Control-Allow-Origin` header.
- Use Cloudflare Pages for the test API if its Function-based CORS and dynamic route behavior are required.

Do not claim GitHub Pages works cross-origin until the published endpoint passes a browser fetch from the actual UI origin. `curl` does not enforce browser CORS policy.

## Data publication controls

- Publish only the bounded source-derived fixture set reviewed for UI testing.
- Keep the source manifest, source snapshot date, pipeline run identifiers, checksums, and limitations with each release.
- Do not publish private or sensitive data, production credentials, signed source URLs, or user-submitted reports.
- Clearly label unreviewed agriculture screening candidates and avoid claiming they are legal parcels, verified farms, irrigation, or crop identities.
- Do not expose raw TIFF paths as map tile URLs. Static raster display requires a separately published tile/COG asset and a stable browser-accessible URL.
- Treat Git history as public if the repository is public. Never commit secrets or data whose licence does not permit redistribution.

## Acceptance checks

The GitHub Pages deployment is ready for UI testing only after all of these checks pass:

1. The Pages URL returns HTTP 200 over HTTPS.
2. The catalogue request returns a JSON array matching the WebApp's `PublicMapLayer` fields and enum serialization.
3. Each supported extensionless route returns its expected JSON/GeoJSON DTO shape.
4. Parameterized detail and unsupported write/POST behavior is explicitly tested and documented.
5. A browser running the WebApp from its actual origin can fetch the Pages fixture endpoints without CORS errors.
6. The WebApp in Development loads map and table data from Pages, and Production still targets the API Gateway.
7. The deployed artifact contains only approved fixture files and the generated route catalog.

## Rollout sequence

1. Add exact extensionless route-file output to the fixture builder.
2. Resolve parameterized detail routes and POST behavior without adding Pages Functions.
3. Add and validate the GitHub Actions workflow locally.
4. Publish a private or test-only repository first if repository visibility permits.
5. Deploy to GitHub Pages and inspect the published artifact and route URLs.
6. Point only the WebApp Development configuration to the Pages project URL.
7. Run browser-level fetch and rendering checks from the deployed UI.
8. Leave Production pointed at the API Gateway.

## Decision

GitHub Pages is viable for fixed GET fixture responses. It is not a drop-in host for the current Static API's runtime route function, parameter substitution, analysis POST, or write requests. The route-file generation and UI behavior for parameterized routes must be settled before claiming full endpoint parity on GitHub Pages.
