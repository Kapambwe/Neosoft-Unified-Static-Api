# Static API response fixtures from processed geospatial data

## Purpose

Build the Static API response JSON from the files already processed under `C:\Dev\geospatial-intelligence`. Keep the Static API paths and wire shapes aligned with `GeospatialPublicWebApp` DTOs and Government Intelligence public projection contracts so the UI can keep the same base-URL switch between test and production.

The static fixtures are a bounded UI-preview release. They preserve source IDs, dates, units, geometry, processing lineage, quality, and caveats where those fields exist. They do not certify source data for public or legal use. Candidate agricultural geometry remains a screening result and requires review.

## Contract sources

- UI request and response types are in `src/WebApps/GeospatialPublicWebApp/Models/GeoModels.cs` and calls are in `Services/Http/HttpGeospatialServices.cs`.
- Government projection shapes are defined by controllers under `src/Services/Government.Intelligence.Service/Government.Intelligence.Service.Api/Controllers`, especially public H3 classification and public landscape analysis.
- Static route-to-file mapping remains in `src/Services/Neosoft.Unified.Static.Api/routes.json`.
- Fixture build and mapping code belongs in `src/Services/Neosoft.Unified.Static.Api/tools` so it can run in the UI repository without writing back into the separate pipeline repository.

## Processed inputs and response mappings

| Processed pipeline input | Static response fixtures | Contract mapping and handling |
|---|---|---|
| `data/processed/20261221T075517Z-c6e06ed4/zambia-waterways.geojson` and province release manifest | `wetlands.json`, `lakes.json`, `rivers.json`, `streams.json`, `dams.json`, `water-features.json`, `water-geometries.json`, `waterbodies.json` | Keep GeoJSON features and source `id`. Derive `PublicWaterFeature`, `PublicWaterGeometry`, and `PublicWaterbody` from geometry and source tags. Do not infer measured level, volume, quality, catchment, or river joins. |
| `data/derived/satellite/chisamba-s2-2026-mar-aug-20261223T120000Z/chisamba-sentinel2-mar-aug-2026-centre-pivot-candidates.geojson` | `agriculture.json`, `agriculture-boundaries.json`, `agriculture-observations.json` | Retain the 18 image-derived candidate polygons and their original screening fields. Use `AgriculturePublicBoundary` as the closest existing boundary DTO and label source as screening geometry. Never label candidates as cadastral parcels or verified irrigated farms. |
| `data/derived/vegetation-indices/chisamba-s2-dec2025-aug2026/chisamba-candidate-monthly-vegetation-indices.csv` | `agriculture-field-observations.json` and joined `agriculture.json` properties | Map non-null candidate/date/index means to `AgricultureFieldObservation` with the source index name in `ObservationType`, unit `index`, source observation date, and a deterministic composite ID. The current field-observation DTO has no valid-pixel-count fields, so coverage is retained only in the GeoJSON observations and source CSV. |
| `data/derived/vegetation-indices/chisamba-s2-dec2025-aug2026/chisamba-monthly-vegetation-index-summary.csv` and `processing-summary.json` | `agriculture.json` release metadata and the agriculture response manifest | Retain all available index names, dimensions, valid-pixel counts/fractions, acquisition dates, checksums, and limitations. Do not translate missing values into zero. |
| `data/derived/evapotranspiration/chisamba-s2-2026-mar-aug-20261223T120000Z/wapor-v3/chisamba-centre-pivot-wapor-et-monitoring.geojson` and `chisamba-centre-pivot-wapor-et-monthly.csv` | joined `agriculture.json` feature properties and ET sample manifest | Preserve WaPOR AETI, transpiration, precipitation, reference ET, NDVI quality and their available coverage/dekad counts. Mark estimates and coarse-scale context distinctly. Keep 5 km precipitation and 30 km reference ET as contextual products, not candidate-scale measurements. |
| `data/derived/chisamba/chisamba-h3-resolution-8-enriched.geojson` and H3 enrichment report | Not mapped to the Government H3 classification response yet | This file is partial evidence enrichment, while `H3CellClassificationRecord` represents theme classifications with class fractions and observation validity. Current output has zero satellite land-cover classes and no cell economic value. Do not project it into a fabricated dominant class. Add a separate evidence-enrichment DTO before exposing it as a response fixture. |
| processed Sentinel-2 acquisition manifests and local GeoTIFFs | `satellite-scenes.json` only after a usable public asset URL exists | Current files are local rasters without a published tile/COG URL. Until raster hosting exists, expose acquisition metadata in fixture documentation and leave map-scene responses empty rather than returning dead local paths or unrelated basemap URLs. |
| processed schools, power facilities and mines | existing infrastructure, mining and layer responses only after contract/source review | Retain provenance and source meaning. Do not manufacture service status, ownership, licence, operational status, or public clearance. Geometry-only source features can be returned as GeoJSON for map display with clear caveats where current contracts allow it. |

## Important contract gaps

1. `AgricultureFieldObservation` has no `districtId`, `candidateId`, index name, valid-pixel fraction, processing run, or source-scene list. For the current fixture, keep a stable candidate-qualified public ID and put the index code in `ObservationType`. A production contract should add explicit fields.
2. `AgriculturePublicBoundary` has no screening-vs-legal boundary discriminator, class confidence, index series, or caveat. The source string and governance metadata must state that these are image-derived candidates. A production DTO should model these directly.
3. The UI does not currently define typed NDVI/ET product and time-series records. The Government public Landscape Analysis contracts are for the four P10 indicators and should not be overloaded with agriculture products. Add district-scoped agriculture product/observation contracts and stable paths before production persistence.
4. Static query parameters are ignored. Fixture responses therefore contain a complete bounded sample and should report their actual item count. They do not simulate server pagination or filtering.
5. Static fixtures cannot serve the generated multiband TIFFs as browser-renderable raster tiles. An object-store/COG or tile publication service and stable URL contract are required before Sentinel scenes can be drawn as raster overlays.

## Fixture generation and validation

Use a deterministic script in this Static API project to read the processed sources, validate required columns, verify GeoJSON geometry and source lineage, join records by stable candidate ID and observation date, and write camel-case JSON response files. Keep the generator read-only with respect to `C:\Dev\geospatial-intelligence`.

Every generated release should record its pipeline run IDs, source paths relative to the pipeline root, source checksums, output checksums, source dates, sample counts, and publication caveats in a manifest. Validation should deserialize fixtures against the equivalent DTO shape, assert all route fixtures exist, check enum values and date formats, and compare the H3 feature count and NDVI/ET row counts with processed inputs.

Suggested commands:

```powershell
python tools/build_processed_response_fixtures.py --pipeline-root C:\Dev\geospatial-intelligence
python tools/build_site.py validate
python -m unittest discover -s tests -v
node --test tests/*.test.mjs
```

## Generated fixture release

The current generated files include 18 Chisamba candidate geometries, 1,728 non-null candidate/index/date observations, nine district-level monthly source summary rows retained in the source manifest, and 50 source-derived water features represented as 50 geometry records and 30 lake/wetland/dam waterbody records. Files include `agriculture.json`, `agriculture-boundaries.json`, `agriculture-observations.json`, `agriculture-field-observations.json`, `agriculture-source-manifest.json`, `water-features.json`, `water-geometries.json`, and `waterbodies.json`.

These are bounded UI fixtures. Existing water category GeoJSON files contain 10 examples per category from the processed OSM release. The Static API does not yet serve all 73,239 source waterways. Query parameters are ignored, and empty static fixtures remain for products with no matching observations or no compatible current DTO.

The generated fixtures use the source candidate IDs as names where the UI DTO requires a name but the source has none. NDVI and ET values are copied from processed outputs. Null index values are omitted from `AgricultureFieldObservation`, while candidate GeoJSON retains pixel-count and valid-fraction fields. No province, catchment, crop, irrigation state, licence status, ownership, water measurement, or model confidence is inferred. `lastUpdatedAt` and `publishedAt` on response DTOs refer to this fixture generation, not the date a satellite observation was made. The source snapshot and observation dates remain separate in the source-backed properties and manifests.

## Publication safeguards

- Processed means reproducibly generated, not approved for public publication.
- Keep local source paths out of browser-facing JSON. Use pipeline-relative source identifiers and checksums.
- Do not include personal data, exact sensitive locations, private land ownership or unsupported administrative claims.
- Keep source-provided geometry and IDs intact unless a documented generalization step is applied.
- Null or unavailable values stay null or absent with an explicit quality/caveat field.
- The Static API remains a test data provider and must not be configured as the production data authority.
