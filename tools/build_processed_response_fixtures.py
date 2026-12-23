"""Build Static API response fixtures from processed geospatial pipeline outputs."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "geospatial"
DEFAULT_PIPELINE_ROOT = Path(r"C:\Dev\geospatial-intelligence")
S2_RUN = "chisamba-s2-2026-mar-aug-20261223T120000Z"
VI_ROOT = "data/derived/vegetation-indices/chisamba-s2-dec2025-aug2026"
S2_ROOT = f"data/derived/satellite/{S2_RUN}"
ET_ROOT = f"data/derived/evapotranspiration/{S2_RUN}/wapor-v3"
NOW = "2026-12-23T12:00:00Z"


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_number(value: str | None) -> float | None:
    if value is None or value.strip() == "":
        return None
    result = float(value)
    return result if result == result and abs(result) != float("inf") else None


def csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def build_chisamba(pipeline: Path) -> dict[str, Any]:
    candidate_path = pipeline / S2_ROOT / "chisamba-sentinel2-mar-aug-2026-centre-pivot-candidates.geojson"
    candidate_collection = read_json(candidate_path)
    ndvi_root = pipeline / VI_ROOT
    candidate_csv = ndvi_root / "chisamba-candidate-monthly-vegetation-indices.csv"
    district_csv = ndvi_root / "chisamba-monthly-vegetation-index-summary.csv"
    processing_summary = read_json(ndvi_root / "processing-summary.json")
    et_path = pipeline / ET_ROOT / "chisamba-centre-pivot-wapor-et-monitoring.geojson"
    et_collection = read_json(et_path)

    candidate_series: dict[str, list[dict[str, Any]]] = {}
    for row in csv_rows(candidate_csv):
        value = parse_number(row.get("mean"))
        if value is None:
            continue
        candidate_series.setdefault(row["candidateId"], []).append({
            "candidateId": row["candidateId"],
            "observationDate": row["observationDate"],
            "month": row["month"],
            "indexName": row["indexName"],
            "mean": value,
            "median": parse_number(row.get("median")),
            "geometryPixelCount": int(row["geometryPixelCount"]),
            "validPixelCount": int(row["validPixelCount"]),
            "validPixelFraction": float(row["validPixelFraction"]),
            "approximateAreaHa": float(row["approximateAreaHa"]),
            "unit": "index",
            "qualityStatus": "Provisional",
        })

    et_by_id = {str(feature.get("id")): feature.get("properties", {}) for feature in et_collection.get("features", [])}
    candidate_features: list[dict[str, Any]] = []
    boundary_items: list[dict[str, Any]] = []
    agriculture_items: list[dict[str, Any]] = []
    field_observations: list[dict[str, Any]] = []
    caveat = "Sentinel-2 image-derived screening geometry. Not cadastral, surveyed, or a legal parcel, and not proof of irrigation, crop, ownership, or water use."
    for source_feature in candidate_collection.get("features", []):
        candidate_id = str(source_feature.get("id") or source_feature.get("properties", {}).get("candidateId"))
        source_properties = dict(source_feature.get("properties") or {})
        series = candidate_series.get(candidate_id, [])
        properties = {
            **source_properties,
            "candidateId": candidate_id,
            "areaHectares": source_properties.get("areaHaApprox"),
            "sourceDataset": "Sentinel-2 L2A plus FAO WaPOR v3",
            "sourceRunId": S2_RUN,
            "sourceResolutionMetres": 20,
            "quality": "Provisional",
            "geometryPrivacy": "Exact",
            "legalCadastralParcel": False,
            "mapColor": "#2A9D62" if source_properties.get("reviewPriority") == "higher-priority" else "#E7B74B",
            "caveat": caveat,
            "vegetationIndexObservations": series,
            "evapotranspirationMonitoring": et_by_id.get(candidate_id, {}).get("evapotranspirationMonitoring"),
        }
        candidate_features.append({"type": "Feature", "id": candidate_id, "geometry": source_feature.get("geometry"), "properties": properties})
        geometry_json = json.dumps(source_feature.get("geometry"), separators=(",", ":"))
        boundary_items.append({
            "publicId": candidate_id,
            "geometryJson": geometry_json,
            "areaHectares": source_properties.get("areaHaApprox"),
            "source": f"Processed source feature from {S2_RUN}",
            "capturedAt": source_properties.get("observationDates", ["2026-08-26"])[-1] + "T00:00:00Z",
            "geometryPrivacy": "Exact",
        })
        agriculture_items.append({
            "publicId": candidate_id,
            "domain": "Agriculture",
            "featureType": source_properties.get("candidateType", ""),
            "name": candidate_id,
            "geometry": source_feature.get("geometry"),
            "properties": {
                "category": source_properties.get("candidateType", ""),
                "cropType": None,
                "areaHectares": source_properties.get("areaHaApprox"),
                "season": "2025-12/2026-08",
                "irrigationStatus": None,
                "soilClass": None,
                "droughtStatus": None,
                "dataQualityNote": caveat,
            },
            "status": "UnderReview",
            "observedAt": source_properties.get("observationDates", ["2026-08-26"])[-1] + "T00:00:00Z",
            "lastUpdatedAt": NOW,
            "quality": "Provisional",
            "geometryPrivacy": "Exact",
            "lineage": [],
        })
        for row in series:
            field_observations.append({
                "publicId": f"{candidate_id}:{row['observationDate']}:{row['indexName']}",
                "observationType": f"{row['indexName']} mean",
                "value": row["mean"],
                "unit": "index",
                "observedAt": row["observationDate"] + "T00:00:00Z",
                "cropType": None,
                "geometryPrivacy": "Exact",
            })

    write_json(FIXTURES / "agriculture.json", {"type": "FeatureCollection", "name": "chisamba-agriculture-screening-candidates", "features": candidate_features})
    write_json(FIXTURES / "agriculture-boundaries.json", {"items": boundary_items, "total": len(boundary_items), "page": 1, "pageSize": len(boundary_items)})
    write_json(FIXTURES / "agriculture-observations.json", {"items": agriculture_items, "total": len(agriculture_items), "page": 1, "pageSize": len(agriculture_items)})
    write_json(FIXTURES / "agriculture-field-observations.json", {"items": field_observations, "total": len(field_observations), "page": 1, "pageSize": len(field_observations)})

    # The route's DTO is a domain summary and has no typed index-band structure.
    # Keep full statistics in a sidecar fixture and leave the DTO endpoint honest.
    district_rows = csv_rows(district_csv)
    safe_processing_summary = {
        "area": processing_summary.get("area"),
        "period": processing_summary.get("period"),
        "observationCount": processing_summary.get("observationCount"),
        "indices": processing_summary.get("indices", []),
        "resolutionMetres": processing_summary.get("resolutionMetres"),
        "cloudMaskSclClassesExcluded": processing_summary.get("cloudMaskSclClassesExcluded", []),
        "products": [
            {key: product.get(key) for key in ("observationDate", "indicesSha256", "validPixelCount", "coveredPixelCount", "validPercentOfCoveredPixels")}
            for product in processing_summary.get("products", [])
        ],
        "limitations": processing_summary.get("limitations", []),
    }
    response_manifest = {
        "fixtureSet": "processed-geospatial-response-preview-v1",
        "districtName": "Chisamba",
        "sourceRunIds": [S2_RUN, "chisamba-s2-dec2025-aug2026"],
        "sourceProducts": ["FAO WaPOR v3 L2-AETI-D, L2-T-D, L1-PCP-D, L1-RET-D, L2-QUAL-NDVI-D"],
        "inputs": [
            {"path": candidate_path.relative_to(pipeline).as_posix(), "sha256": sha256(candidate_path), "featureCount": len(candidate_features)},
            {"path": candidate_csv.relative_to(pipeline).as_posix(), "sha256": sha256(candidate_csv), "nonNullObservationCount": len(field_observations)},
            {"path": district_csv.relative_to(pipeline).as_posix(), "sha256": sha256(district_csv), "districtPeriodCount": len(district_rows)},
            {"path": et_path.relative_to(pipeline).as_posix(), "sha256": sha256(et_path), "featureCount": len(et_collection.get("features", []))},
        ],
        "vegetationIndexProcessing": safe_processing_summary,
        "publication": {"publicVisible": False, "requiresHumanReview": True},
        "limitations": [
            "Candidate polygons are screening geometry and are not cadastral parcels or verified farms.",
            "The nine Sentinel-2 observations are one selected acquisition per month, not monthly median mosaics.",
            "Rows with null statistics are omitted from AgricultureFieldObservation and remain documented in the source CSV.",
            "WaPOR evapotranspiration is a model estimate. Precipitation and reference ET have coarser spatial support than candidate polygons.",
            "District-wide vegetation-index summary has no dedicated current WebApp DTO. It is retained in this manifest until an explicit product contract is added.",
        ],
    }
    write_json(FIXTURES / "agriculture-source-manifest.json", response_manifest)
    return {"candidates": len(candidate_features), "fieldObservations": len(field_observations), "districtObservations": len(district_rows)}


def build_water_response_fixtures() -> dict[str, int]:
    all_features: list[dict[str, Any]] = []
    waterbodies: list[dict[str, Any]] = []
    geometries: list[dict[str, Any]] = []
    source_date = NOW
    for kind in ("wetlands", "lakes", "rivers", "streams", "dams"):
        collection = read_json(FIXTURES / f"{kind}.json")
        for source in collection.get("features", []):
            props = source.get("properties") or {}
            source_id = str(source.get("id") or props.get("id") or f"water-{kind}-{len(all_features)+1}")
            geometry_json = json.dumps(source.get("geometry"), separators=(",", ":")) if source.get("geometry") else None
            name = props.get("name") or source_id
            item = {
                "publicId": source_id,
                "name": name,
                "featureType": kind[:-1] if kind.endswith("s") else kind,
                "catchment": props.get("catchment"),
                "areaHectares": None,
                "geometryJson": geometry_json,
                "geometryPrivacy": "Exact",
                "quality": "Provisional",
                "lastUpdatedAt": source_date,
            }
            all_features.append(item)
            geometries.append({"publicId": source_id, "name": name, "featureType": item["featureType"], "geometryJson": geometry_json, "source": "HOTOSM Zambia Waterways, derived from OpenStreetMap", "quality": "Provisional source-derived geometry", "publishedAt": source_date, "geometryPrivacy": "Exact"})
            if kind in {"lakes", "dams", "wetlands"}:
                waterbodies.append({
                    "publicId": source_id,
                    "name": name,
                    "waterBodyType": kind[:-1] if kind.endswith("s") else kind,
                    "catchment": props.get("catchment"),
                    "areaHectares": None,
                    "qualityStatus": None,
                    "geometryJson": geometry_json,
                    "geometryPrivacy": "Exact",
                    "quality": "Provisional",
                    "lastUpdatedAt": source_date,
                    "lineage": [],
                })
    write_json(FIXTURES / "water-features.json", {"items": all_features, "total": len(all_features), "page": 1, "pageSize": len(all_features)})
    write_json(FIXTURES / "water-geometries.json", {"items": geometries, "total": len(geometries), "page": 1, "pageSize": len(geometries)})
    write_json(FIXTURES / "waterbodies.json", {"items": waterbodies, "total": len(waterbodies), "page": 1, "pageSize": len(waterbodies)})
    write_json(FIXTURES / "response-fixture-manifest.json", {
        "generatedAt": NOW,
        "sourceWaterwaysManifest": "source-manifest.json",
        "waterwayResponseCounts": {"features": len(all_features), "geometries": len(geometries), "waterbodies": len(waterbodies)},
        "notes": ["No water observations, volume, level, quality, risk, or H3 measures are inferred from mapped geometry.", "Source-derived water previews are not approved for production publication."],
    })
    return {"features": len(all_features), "geometries": len(geometries), "waterbodies": len(waterbodies)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pipeline-root", type=Path, default=DEFAULT_PIPELINE_ROOT)
    args = parser.parse_args()
    pipeline = args.pipeline_root.resolve()
    FIXTURES.mkdir(parents=True, exist_ok=True)
    agriculture = build_chisamba(pipeline)
    water = build_water_response_fixtures()
    print(f"Generated Chisamba candidate responses: {agriculture}")
    print(f"Generated source-derived water responses: {water}")
    print("Raw local TIFF files were not exposed as browser tile URLs.")


if __name__ == "__main__":
    main()
