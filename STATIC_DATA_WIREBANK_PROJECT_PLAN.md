# Neosoft Unified Static API Plan

## Purpose

Create a separately deployable static website that mimics the API Gateway contract during UI testing by returning JSON files for the UI’s data requests. The production route remains the real API Gateway, Unified API, and PostgreSQL. The static website is a test data provider and is not in the production request path or a production database replacement.

The project name is **Neosoft Unified Static API**. It is a gateway-contract mimic for UI testing that serves JSON fixtures. It does not hold funds, credentials, or authoritative operational records.

## Findings from Accounting.Unified.Api

`src/Services/Accounting.Unified.Api/Program.cs` is a modular monolith host. It discovers controller assemblies for financial management, IAM, resources, human capital, legal compliance, legal investigation, land/property, citizen/community, industry, platform, schools, SaaS management, and tourism. It also maps the citizen wallet API and an anonymous `/health` endpoint. The effective API surface is therefore much larger than the files physically under the Unified API directory.

The host configures JWT bearer authentication and authorization policies, multi-tenancy, permission-based controller conventions, and a geospatial idempotency middleware for POST operations. CORS is currently configured as `AllowAnyOrigin`, `AllowAnyMethod`, and `AllowAnyHeader`. This is not a reason to expose authenticated API responses in static files. CORS is a browser access control mechanism and does not make an endpoint or dataset public-safe.

The Unified API project references and registers multiple independent service modules. A complete endpoint catalogue must be generated from the running application’s OpenAPI documents or controller metadata across all referenced API assemblies. The current Swagger registration in Unified `Program.cs` is commented out, so no single checked-in endpoint inventory can be assumed complete from that file alone.

The Unified API’s own `appsettings.json` contains local/mock payment gateway URLs and test-like provider values. `Program.cs` configures a local Ollama endpoint. These are integration configuration values, not publishable data endpoints. Secrets, tokens, database records, payment data, personal data, and authenticated API payloads must never be copied into the static project.

The Unified API also has `wwwroot/data` and `wwwroot/sample-data` assets. These are useful discovery inputs, but their presence does not establish licensing, freshness, privacy approval, or permission for republication. They require classification before ingestion.

## Runtime architecture and environment distinction

The UI uses the same service interfaces, request paths, response DTOs, and error contract in both environments. It does not know whether a response came from the real gateway or the static test site. Only the configured base URL changes between deployments.

### Production

```text
UI -> API Gateway -> Accounting.Unified.Api -> PostgreSQL data
```

The API Gateway remains the UI’s production-facing endpoint. It handles production gateway concerns and forwards requests to `Accounting.Unified.Api`. The Unified API authenticates and authorizes requests, applies tenant and domain rules, reads or writes PostgreSQL, and returns the API response. The static website is not used in this path.

### Static-site UI testing

```text
UI -> Static test website (gateway-contract mimic) -> JSON files
```

The static test website serves JSON fixtures under gateway-shaped paths and returns response payloads that conform to production API DTO contracts. It mimics the gateway’s data-response surface for UI development and acceptance testing. It does not forward to `Accounting.Unified.Api`, connect to PostgreSQL, provide real authentication or authorization, or perform writes. Write/action routes must be disabled in the UI test configuration. A static host may return its own 404 or method error for unsupported requests.

Treat test fixtures as non-production, visibly labelled test data. They must never contain real credentials, personal records, tenant-specific data, or production exports. Realistic-looking data still requires licensing and privacy approval if hosted publicly.

### Configuration boundary

The UI’s base address is deployment configuration and points to a gateway-compatible contract:

```text
Production UI configuration:  Api:BaseUrl = https://<production-gateway>/
Static test UI configuration: Api:BaseUrl = https://<static-test-site>/
```

The UI should keep using the same HTTP services and relative API routes in both cases. The static site imitates those gateway paths by mapping them to JSON files. Avoid page-level `Static` versus `Live` branches or provider-specific calls in components. Production requests must never silently fall back to static fixtures.

## Endpoint and data classification

The first implementation stage must inventory endpoints across the Unified API and all registered application parts. Classify every operation by HTTP method, route, authentication, authorization policy, tenant scope, data sensitivity, source of truth, caching suitability, and whether a static derivative is allowed.

| Class | Examples | Static test-site fixture decision |
| --- | --- | --- |
| Public reference | Country, province, district, category, public facilities | Use synthetic or specifically approved test fixtures |
| Public geospatial | Waterways, boundaries, infrastructure, generalised indicators | Use synthetic or approved licensed fixtures with privacy review |
| Public content | Notices, service descriptions, catalogues | Use synthetic or approved fixtures matching production response schemas |
| Authenticated operational | Financial records, cases, workflow, applications, user dashboards | Synthetic fixtures only. Never export live records |
| Identity and access | IAM, tenants, tokens, roles, permissions, wallet credentials | Never fixture secrets or real identities |
| Personal or sensitive | Citizen, voter, employee, health, investigations, precise household locations | Synthetic fixtures only, with no derivation from identifiable production records |
| Write/action endpoints | POST, PUT, PATCH, DELETE including geospatial mutations | Do not add fixture routes. Disable these actions in static UI testing |
| Infrastructure/configuration | `/health`, local providers, keys, connection strings, internal URLs | Return only safe test metadata where needed. Never publish secrets |

Static files are public to anyone who can reach the hosting URL. “Unlisted” paths, hashed filenames, CORS headers, and frontend checks are not access controls.

## Recommended repository

Create a separate repository named `neosoft-unified-static-api`. Keep it independent from the Unified API and all UI repositories. The repository should contain gateway-compatible test fixtures, route-to-file mappings, schemas, validation code, and static hosting configuration. It should not export live database records or act as a production API. Avoid committing confidential data or large transient input files.

Suggested structure:

```text
neosoft-unified-static-api/
  README.md
  LICENSE
  SECURITY.md
  CODEOWNERS
  catalog/
    datasets.yaml
    schemas/
      dataset-manifest.schema.json
      feature-collection.schema.json
  routes/
    route-map.json
  fixtures/
    reference/
    geospatial/
    catalogues/
    scenarios/
  tooling/
    transform/
    validate/
    publish/
  manifests/
    fixture-catalog.json
  reports/
    validation/
  tests/
  .github/workflows/
    validate.yml
    publish-github-pages.yml
    publish-cloudflare-pages.yml
```

Store small, deterministic fixtures directly when suitable. Larger fixtures should be partitioned or published as release artifacts. Do not include production extracts or credentials in GitHub Actions or Cloudflare build output.

## Data contract

Each fixture set must have a manifest entry with a stable ID and versioned metadata:

```json
{
  "id": "zambia-waterways",
  "version": "2026-12-21.1",
  "title": "Zambia waterways UI test fixture",
  "description": "Deterministic test response for the waterways API contract",
  "format": "application/geo+json",
  "url": "/fixtures/geospatial/zambia-waterways/2026-12-21.1.json",
  "checksumSha256": "...",
  "generatedAt": "2026-12-21T00:00:00Z",
  "sourceUpdatedAt": "...",
  "license": "ODbL-1.0",
  "attribution": "...",
  "spatialReference": "OGC:CRS84",
  "extent": [21.9, -18.1, 33.7, -8.2],
  "dataClassification": "synthetic-test-data",
  "quality": "contract-validated",
  "limitations": ["For UI testing only. Not authoritative or production data."]
}
```

The manifest should include schema version, fixture version, generation time, checksum, response route, content type, data classification, quality status, and limitations. Versioned files should be immutable. The static host should return the same JSON envelope and status behavior expected from the gateway for supported read routes.

## Pipeline

1. **Inventory contracts**. Enumerate controller actions from every registered application part and create a route matrix for UI operations selected for testing.
2. **Create fixtures**. Write synthetic JSON fixtures matching production response DTOs, including success, empty, not-found, validation-error, and server-error scenarios. Do not extract from production databases.
3. **Map routes to files**. Define route-to-fixture mappings, query-parameter rules, supported methods, response statuses, and content types. Keep routing deterministic.
4. **Validate**. Validate JSON schemas and DTO compatibility, route uniqueness, checksums, absence of secrets and personal data, and unsupported write behavior.
5. **Publish immutable test release**. Deploy versioned fixture files and update the fixture catalog only after all checks pass.
6. **Verify**. Smoke-test the static website using the same UI service requests, validate CORS/content type/cache headers, and confirm unsupported writes fail predictably.

Every fixture release should be traceable to its source and pipeline commits. Rollback should restore the prior static test release. There is no database synchronization or production data refresh step.

## Hosting options

### GitHub Pages

GitHub Pages can host raw fixture JSON, but it does not process the Cloudflare Pages `_redirects` and `_headers` files. The current gateway-shaped no-extension paths and cross-origin configuration therefore require a separate rewrite/proxy layer or changes to the generated output. Treat every fixture as openly downloadable and use a test-specific hostname.

### Cloudflare Pages and R2

Use Cloudflare Pages for route mappings and small fixtures. Use R2 only if large test fixtures require object storage. Configure a test-specific hostname and CORS for intended UI test origins. Use immutable caching for versioned fixtures and short-lived caching for the fixture catalog. CORS does not make public files private.

### Decision

Use Cloudflare Pages for the first deployment because its `_redirects` and `_headers` support the current gateway-shaped paths and cross-origin UI calls without UI code changes. GitHub Pages remains an option if a compatible path-routing layer is added. Keep the same route and response contract across hosting choices.

## UI integration

The UI must not know whether it is calling the production gateway or the static test website. Pages and components use the same HTTP services, relative routes, request/response DTOs, and error contract. Only the configured API base URL changes:

```json
{
  "Api": {
    "BaseUrl": "https://api.example.org/"
  }
}
```

For example:

```text
Production deployment: Api:BaseUrl = https://<production-api-gateway>/
UI test deployment:    Api:BaseUrl = https://<static-test-website>/
```

The static site maps gateway-shaped paths to JSON fixtures. The production gateway routes those same paths to `Accounting.Unified.Api`, which applies authentication and authorization and accesses PostgreSQL. Base URLs are injected through environment-specific deployment configuration. Pages and service logic contain neither host name.

Run contract tests against both targets. Verify route, query parameter, response DTO, content type, status code, and error-envelope compatibility. The static site returns fixtures and performs no writes. It must not receive production credentials. The production gateway remains responsible for real identity, permissions, tenancy, and database access.

The static test website is read-only and is never a production fallback. Any user action that changes business state is disabled in static testing. Production writes continue through the authenticated API Gateway and Unified API. Public web apps should not embed secrets in JavaScript because static assets are inspectable by every visitor.
## Security, privacy, and governance

- Use synthetic fixtures by default and mark them as test-only.
- If approved public source data is used for realistic fixtures, retain license and attribution and apply privacy review.
- Never export live authenticated or tenant-specific records into fixtures.
- Do not configure production API or database credentials in the static project.
- Pin workflow actions and restrict deployment permissions to the minimum required.
- Protect main/release branches, require code owner review for allowlist and schema changes, and retain validation reports.
- Scan generated artifacts for secrets, email addresses, phone numbers, IDs, coordinates at disallowed precision, and forbidden fields.
- Publish correction, takedown, and rollback procedures. CDN caches must be purgeable for accidental disclosures.
- Keep static host logs free of authentication tokens and sensitive URL parameters.

## Caching and file formats

- Immutable versioned fixture files: `Cache-Control: public, max-age=31536000, immutable` where supported.
- Mutable fixture catalog: short `max-age` plus revalidation, such as 60–300 seconds.
- Gateway response fixtures: JSON with production-compatible response shapes.
- Geospatial UI fixtures: reduced, deterministic GeoJSON scenarios.


- All files: explicit UTF-8, content type, SHA-256 in manifest, and documented CRS.

## Delivery phases

### Phase 0 — Endpoint and dataset inventory

Generate a complete route matrix for all registered controller assemblies and identify UI routes needed for testing. Inspect existing assets only as schema/discovery inputs. Create synthetic fixture scenarios and explicitly label any approved source-derived fixture.

### Phase 1 — Repository foundation

Create repository structure, fixture manifest and response schemas, route mappings, validation CLI, CI checks, and static site deployment. Publish a small synthetic fixture set and verify it with one UI.

### Phase 2 — Geospatial publication

Create deterministic geospatial UI fixtures for province/district filtering, empty results, identify, and layer toggles. Do not load pipeline or production database outputs directly into the test site without review and conversion to safe fixtures.

### Phase 3 — UI clients

Configure each selected UI with either the production API Gateway URL or static test website URL. Keep page code, HTTP services, and DTOs identical. Verify loading/error/empty states and ensure protected operations are tested through the authenticated API path or safe test doubles.

### Phase 4 — Production operations

Add fixture release approvals, versioning, cache policy, rollback/takedown procedures, and security scans. Expand route coverage through contract review.

## Acceptance criteria

- Endpoint inventory covers every controller assembly registered by `Accounting.Unified.Api` and records auth, permission, tenant, and method metadata.
- No live authenticated, tenant-specific, or personal records are published as fixtures.
- Every fixture set has test-data classification, contract/schema version, checksum, generation time, and limitations.
- Invalid data or failed scans block deployment without replacing the current release.
- Versioned URLs are immutable and latest-manifest updates are atomic.
- UI pages use the same HTTP services, routes, DTOs, and error handling in both flows.
- Only the configured API base URL changes between production and static testing.
- Static fixtures pass the same response contract tests as the production API.
- The static test site performs no database access, real authentication, or writes.
- CORS, MIME type, cache headers, checksum, and gzip/brotli behavior are smoke-tested after deployment.
- Production traffic never silently falls back to static fixtures.

## Initial endpoint audit limitation

The inspected Unified host has many referenced service assemblies, but its own Swagger registration is commented out and the route attributes are defined in those referenced projects. A repository-wide route extraction or runtime OpenAPI generation is required before claiming a complete path-by-path endpoint catalogue. The repository project should begin with that audit and should not infer that endpoints are public based on the Unified API’s permissive CORS setting.

## Implementation status

The initial static contract pilot is implemented in `src/Services/Neosoft.Unified.Static.Api`:

- `routes.json` defines 18 read-only gateway-shaped routes for the Overview pilot and selected Landscape Analysis empty states.
- The water-layer preview uses compact records imported from the processed HOTOSM/OpenStreetMap waterways release in `C:\Dev\geospatial-intelligence`, retaining source IDs, geometries, tags, and pipeline provenance. The source is marked `publishable: false` in the pipeline registry and is labelled local preview data. Forest, mining, agriculture, council-land, and land routes return empty FeatureCollections until verified source-backed geometry and publication metadata are available.
- `tools/build_site.py` validates the route map and generates the static fixture directory, cache headers, and checksummed route catalog.
- `functions/api/[[path]].js` provides gateway-shaped routing over the static fixtures, CORS preflight handling, JSON errors, and read-only method enforcement.
- Python and Node test suites validate route/fixture consistency, water table properties, CORS, GET/HEAD/OPTIONS, unsupported writes, and unknown routes.
- A GitHub Actions workflow runs the tests and uploads the generated static artifact.

The current pilot ignores query-string values because Cloudflare Pages rewrites to static files. The Overview page filters the compact water preview records in the UI. Landscape Analysis routes currently return empty arrays until source-backed preview data and exact response contracts are added. The full Unified API route inventory, dynamic query-specific scenarios, and hosted deployment remain future work.
