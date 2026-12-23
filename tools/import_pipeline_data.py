"""Create small, reproducible UI-preview fixtures from the geospatial pipeline release.

The exported features keep their source IDs, geometries, source properties, and
pipeline provenance. They are selected examples, not a complete national release.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "geospatial"
DEFAULT_PIPELINE_ROOT = Path(r"C:\Dev\geospatial-intelligence")
RELEASE_ID = "20261221T075517Z-c6e06ed4"
WATER_TYPES = ("wetlands", "lakes", "rivers", "streams", "dams")
UNAVAILABLE_LAYERS = ("forest", "mining", "agriculture", "council", "land")
SOURCE = "HOTOSM Zambia Waterways, derived from OpenStreetMap"
CAVEAT = (
    "Source-derived local preview record from the HOTOSM Zambia Waterways export. "
    "Volunteer mapping coverage and attributes vary. The pipeline registry marks "
    "this dataset as not approved for production publication."
)


def category(properties: dict) -> str | None:
    waterway = str(properties.get("waterway") or "").casefold()
    water = str(properties.get("water") or "").casefold()
    natural = str(properties.get("natural_class") or "").casefold()
    if natural == "wetland" or water == "wetland":
        return "wetlands"
    if waterway == "stream":
        return "streams"
    if waterway == "river" or water == "river":
        return "rivers"
    if waterway == "dam":
        return "dams"
    if water in {"lake", "reservoir"}:
        return "lakes"
    return None


def load_pipeline_manifest(pipeline_root: Path) -> tuple[Path, dict]:
    derived_root = pipeline_root / "data" / "derived" / f"{RELEASE_ID}-zambia-waterways-provinces"
    manifest_path = derived_root / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Expected pipeline release manifest at {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("dataset_id") != "zambia-waterways" or manifest.get("run_id") != RELEASE_ID:
        raise ValueError("Pipeline manifest does not match the expected waterways release.")
    return derived_root, manifest


def keep_smallest(buffer: list[dict], feature: dict, limit: int) -> None:
    """Keep the smallest original geometries for a compact, deterministic preview."""
    buffer.append(feature)
    buffer.sort(key=lambda item: (
        len(json.dumps(item.get("geometry"), separators=(",", ":")).encode("utf-8")),
        str(item.get("id", "")),
    ))
    del buffer[limit:]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def import_records(pipeline_root: Path, per_province: int) -> dict[str, int]:
    derived_root, manifest = load_pipeline_manifest(pipeline_root)
    selected: dict[str, list[dict]] = {kind: [] for kind in WATER_TYPES}
    seen_ids: dict[str, set[str]] = {kind: set() for kind in WATER_TYPES}
    source_files = [item for item in manifest["files"] if item["key"] != "unassigned"]

    for source_file in source_files:
        province = source_file["key"]
        path = derived_root / source_file["path"]
        if not path.is_file():
            raise FileNotFoundError(f"Missing pipeline partition: {path}")
        actual_sha256 = sha256_file(path)
        if actual_sha256 != source_file.get("sha256"):
            raise ValueError(f"Pipeline partition checksum mismatch: {path}")
        collection = json.loads(path.read_text(encoding="utf-8"))
        named: dict[str, list[dict]] = {kind: [] for kind in WATER_TYPES}
        unnamed: dict[str, list[dict]] = {kind: [] for kind in WATER_TYPES}

        for feature in collection.get("features", []):
            properties = feature.get("properties") or {}
            kind = category(properties)
            if kind is None:
                continue
            lineage = properties.get("__pipeline") or {}
            if lineage.get("datasetId") != "zambia-waterways" or lineage.get("licenseId") != "ODbL-1.0":
                raise ValueError(f"Source provenance or license is missing for feature {feature.get('id')} in {path}")
            source_id = str(feature.get("id") or properties.get("id") or "")
            if not source_id or source_id in seen_ids[kind]:
                continue
            candidate = copy.deepcopy(feature)
            candidate_properties = candidate.setdefault("properties", {})
            # These are aliases of fields in the source, retained for the current UI DTO.
            candidate_properties["province"] = properties.get("adm1_name")
            candidate_properties["district"] = properties.get("adm2_name")
            candidate_properties["source"] = SOURCE
            candidate_properties["sourceLicense"] = "ODbL-1.0"
            candidate_properties["sourceSnapshotDate"] = "2026-12-01"
            candidate_properties["caveat"] = CAVEAT
            if properties.get("name"):
                keep_smallest(named[kind], candidate, per_province)
            else:
                keep_smallest(unnamed[kind], candidate, per_province)
            seen_ids[kind].add(source_id)

        for kind in WATER_TYPES:
            # Prefer source-named features. Fill remaining slots with genuine source
            # features so sparse categories remain represented without inventing names.
            candidates = named[kind][:per_province]
            candidates += unnamed[kind][: max(0, per_province - len(candidates))]
            selected[kind].extend(candidates)

    counts: dict[str, int] = {}
    for kind in WATER_TYPES:
        selected[kind].sort(key=lambda feature: str(feature.get("id", "")))
        collection = {"type": "FeatureCollection", "features": selected[kind]}
        (FIXTURES / f"{kind}.json").write_text(
            json.dumps(collection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        counts[kind] = len(selected[kind])

    empty_collection = {"type": "FeatureCollection", "features": []}
    for kind in UNAVAILABLE_LAYERS:
        (FIXTURES / f"{kind}.json").write_text(
            json.dumps(empty_collection, indent=2) + "\n", encoding="utf-8"
        )

    layers = [
        {"id": "water", "name": "Water resources", "domain": "Water", "description": "Source-derived OpenStreetMap water features for local preview. Coverage and tags vary by province.", "color": "#168aad", "defaultVisible": True},
        {"id": "wetlands", "name": "Wetlands", "domain": "Water", "description": "Wetland-tagged source features from the HOTOSM Zambia Waterways release.", "color": "#2a9d8f", "defaultVisible": False},
        {"id": "lakes", "name": "Lakes", "domain": "Water", "description": "Lake and reservoir-tagged source features from the HOTOSM Zambia Waterways release.", "color": "#168aad", "defaultVisible": False},
        {"id": "rivers", "name": "Rivers", "domain": "Water", "description": "River-tagged source features from the HOTOSM Zambia Waterways release.", "color": "#277da1", "defaultVisible": False},
        {"id": "streams", "name": "Streams", "domain": "Water", "description": "Stream-tagged source features. River-join details are not supplied by this source.", "color": "#4d908e", "defaultVisible": False},
        {"id": "dams", "name": "Dams", "domain": "Water", "description": "Dam-tagged source features from the HOTOSM Zambia Waterways release.", "color": "#577590", "defaultVisible": False},
        {"id": "forest", "name": "Forests", "domain": "Forest", "description": "No verified source-backed forest records are included in this preview.", "color": "#588157", "defaultVisible": False},
        {"id": "mining", "name": "Mining", "domain": "Mining", "description": "No mining records are included until source publication metadata is verified.", "color": "#bc6c25", "defaultVisible": False},
        {"id": "agriculture", "name": "Agriculture", "domain": "Agriculture", "description": "Downloaded agriculture data is tabular and has no verified map geometry in this preview.", "color": "#7cb518", "defaultVisible": False},
        {"id": "council", "name": "Council land", "domain": "Council", "description": "No verified council-land source dataset is included in this preview.", "color": "#6c757d", "defaultVisible": False},
        {"id": "land", "name": "Land", "domain": "Land", "description": "No verified public land-parcel source dataset is included in this preview.", "color": "#a98467", "defaultVisible": False},
    ]
    (FIXTURES / "layers.json").write_text(
        json.dumps(layers, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (FIXTURES / "source-manifest.json").write_text(
        json.dumps(
            {
                "datasetId": manifest["dataset_id"],
                "pipelineRunId": manifest["run_id"],
                "sourceFeatureCount": manifest["feature_count"],
                "selectedPreviewCounts": counts,
                "selection": f"Up to {per_province} source features per category and province, preferring named records. This is not a complete national layer.",
                "provider": SOURCE,
                "license": "ODbL-1.0",
                "snapshotDate": "2026-12-01",
                "sourceSha256": manifest["source_sha256"],
                "verifiedPartitionCount": len(source_files),
                "publishable": False,
                "publicationCaveat": "Local UI preview only until the pipeline's publication review is complete.",
                "unassignedSourceFeatureCount": manifest.get("unassigned_count", 0),
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pipeline-root", type=Path, default=DEFAULT_PIPELINE_ROOT)
    parser.add_argument("--per-province", type=int, default=1)
    args = parser.parse_args()
    if args.per_province < 1 or args.per_province > 100:
        parser.error("--per-province must be between 1 and 100")
    counts = import_records(args.pipeline_root, args.per_province)
    print(f"Imported source-derived preview features from pipeline release {RELEASE_ID}")
    for kind, count in counts.items():
        print(f"  {kind}: {count}")
    print("  Other Overview categories: empty until verified source data is available")


if __name__ == "__main__":
    main()
