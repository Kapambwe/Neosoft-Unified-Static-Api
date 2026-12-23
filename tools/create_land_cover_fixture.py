from __future__ import annotations

import argparse
import importlib.util
import json
import os
from pathlib import Path
from typing import Any

import numpy as np


PALETTE = {
    1: ("Water candidate", "#2878B5"),
    2: ("Built-up candidate", "#E76F51"),
    3: ("Dense vegetation", "#217A4B"),
    4: ("Sparse or bare land", "#B99B71"),
    5: ("Mixed vegetation and land cover", "#72A87A"),
    6: ("Candidate cultivated area", "#E7C547"),
}


def configure_raster_environment() -> None:
    spec = importlib.util.find_spec("rasterio")
    if spec is None or spec.origin is None:
        raise RuntimeError("Rasterio is required to export the derived land-cover preview.")
    package_dir = Path(spec.origin).parent
    proj_data = package_dir / "proj_data"
    gdal_data = package_dir / "gdal_data"
    if (proj_data / "proj.db").is_file():
        os.environ["PROJ_LIB"] = str(proj_data)
        os.environ["PROJ_DATA"] = str(proj_data)
    if gdal_data.is_dir():
        os.environ["GDAL_DATA"] = str(gdal_data)


def polygon_parts(geometry: Any) -> list[Any]:
    if geometry.is_empty:
        return []
    if geometry.geom_type == "Polygon":
        return [geometry]
    if geometry.geom_type == "MultiPolygon":
        return list(geometry.geoms)
    if geometry.geom_type == "GeometryCollection":
        return [part for child in geometry.geoms for part in polygon_parts(child)]
    return []


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a district-tagged generalized GeoJSON land-cover fixture from a Sentinel-2 screening raster.")
    parser.add_argument("--data-root", type=Path, default=Path(r"C:\Dev\geospatial-intelligence"))
    parser.add_argument("--run-id", default="ndola-s2-2026q1-20261221T161759Z-1dc40793")
    parser.add_argument("--district-id", default="zmb-ndola")
    parser.add_argument("--district-name", default="Ndola")
    parser.add_argument("--province", default="Copperbelt")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "fixtures/geospatial/land-cover.json")
    parser.add_argument("--append", action="store_true", help="Merge this district into the shared land-cover fixture, replacing any older features for the same district.")
    parser.add_argument("--resolution-metres", type=int, default=100)
    parser.add_argument("--minimum-hectares", type=float, default=1.0)
    args = parser.parse_args()
    if args.resolution_metres % 20 != 0:
        raise ValueError("The generalized resolution must be a multiple of the source 20 m grid.")
    configure_raster_environment()

    import rasterio
    from rasterio.features import shapes
    from rasterio.transform import Affine
    from rasterio.warp import transform_geom
    from shapely.geometry import mapping, shape
    from shapely.ops import unary_union
    from shapely.validation import make_valid

    run_dir = args.data_root / "data/derived/satellite" / args.run_id
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    class_path = args.data_root / manifest["outputs"]["landCoverScreening"]

    with rasterio.open(class_path) as source:
        classes = source.read(1)
        factor = args.resolution_metres // 20
        height = classes.shape[0] // factor
        width = classes.shape[1] // factor
        trimmed = classes[: height * factor, : width * factor]
        blocks = trimmed.reshape(height, factor, width, factor)
        valid_counts = (blocks != 0).sum(axis=(1, 3))
        class_counts = np.stack([(blocks == value).sum(axis=(1, 3)) for value in PALETTE], axis=0)
        winner_index = class_counts.argmax(axis=0)
        winners = np.asarray(list(PALETTE), dtype=np.uint8)[winner_index]
        winning_counts = np.take_along_axis(class_counts, winner_index[None, :, :], axis=0)[0]
        # Retain a generalized cell only when the winning theme is supported by
        # at least half the valid source pixels. This suppresses mixed-edge noise.
        generalized = np.where((valid_counts >= (factor * factor) // 2) & (winning_counts * 2 >= valid_counts), winners, 0).astype(np.uint8)
        transform = source.transform * Affine.scale(factor, factor)
        crs = source.crs

    features: list[dict[str, Any]] = []
    minimum_m2 = args.minimum_hectares * 10000
    for code, (label, color) in PALETTE.items():
        class_geometries = []
        mask = generalized == code
        for geometry_json, _ in shapes(generalized, mask=mask, transform=transform, connectivity=4):
            geometry = shape(geometry_json)
            if geometry.area < minimum_m2:
                continue
            geometry = geometry.simplify(args.resolution_metres * 0.25, preserve_topology=True)
            if not geometry.is_valid:
                geometry = make_valid(geometry)
            class_geometries.extend(part for part in polygon_parts(geometry) if part.area >= minimum_m2)
        if not class_geometries:
            continue
        dissolved = unary_union(class_geometries)
        if not dissolved.is_valid:
            dissolved = make_valid(dissolved)
        for part_index, geometry in enumerate(polygon_parts(dissolved), start=1):
            if geometry.area < minimum_m2:
                continue
            geographic = shape(transform_geom(crs, "OGC:CRS84", mapping(geometry), precision=9))
            if not geographic.is_valid:
                geographic = make_valid(geographic)
            for geo_index, polygon in enumerate(polygon_parts(geographic), start=1):
                if polygon.is_empty or not polygon.is_valid:
                    continue
                features.append(
                    {
                        "type": "Feature",
                        "id": f"{args.district_id}-land-cover-{code}-{part_index:03d}-{geo_index:03d}",
                        "properties": {
                            "districtId": args.district_id,
                            "districtName": args.district_name,
                            "province": args.province,
                            "name": label,
                            "category": label,
                            "classCode": code,
                            "mapColor": color,
                            "areaHectares": round(geometry.area / 10000, 2),
                            "observedAt": "2026 Q1",
                            "source": "Sentinel-2 L2A · Earth Search COG",
                            "quality": "Exploratory screening",
                            "confidence": "Unvalidated",
                            "caveat": "Generalized 100 m rule-based spectral screening. Not a verified crop map, farm boundary, owner, or cadastral parcel.",
                            "observationWindow": "2026-01-01/2026-03-31",
                        },
                        "geometry": mapping(polygon),
                    }
                )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    district_metadata = {
        "districtId": args.district_id,
        "districtName": args.district_name,
        "province": args.province,
        "runId": args.run_id,
        "observationWindow": "2026-01-01/2026-03-31",
    }
    metadata = {
        "classification": "derived-screening-preview",
        "countryCode": "ZMB",
        "districts": [district_metadata],
        "areaOfInterest": f"{args.district_name} ADM2, Zambia",
        "observationWindow": "2026-01-01/2026-03-31",
        "sourceResolutionMetres": 20,
        "displayResolutionMetres": args.resolution_metres,
        "minimumPatchHectares": args.minimum_hectares,
        "classes": [{"code": code, "label": label, "color": color} for code, (label, color) in PALETTE.items()],
        "caveat": "These are exploratory land-cover screening classes. Candidate cultivated areas are not verified farms, cadastral parcels, crop declarations, or ownership records.",
    }
    combined_features = features
    if args.append and args.output.is_file():
        existing = json.loads(args.output.read_text(encoding="utf-8"))
        existing_metadata = existing.get("metadata", {})
        districts = existing_metadata.get("districts") or ([{
            "districtId": existing_metadata.get("districtId"),
            "districtName": existing_metadata.get("districtName"),
            "province": existing_metadata.get("province"),
            "runId": existing_metadata.get("runId"),
            "observationWindow": existing_metadata.get("observationWindow"),
        }] if existing_metadata.get("districtId") else [])
        districts = [district for district in districts if district.get("districtId") != args.district_id]
        metadata["districts"] = districts + [district_metadata]
        metadata["areaOfInterest"] = "Multiple districts, Zambia" if len(metadata["districts"]) > 1 else f"{args.district_name} ADM2, Zambia"
        existing_features = [feature for feature in existing.get("features", [])
                             if feature.get("properties", {}).get("districtId") != args.district_id]
        combined_features = existing_features + features
    output_collection = {
        "type": "FeatureCollection",
        "name": "zambia-sentinel2-land-cover-screening",
        "metadata": metadata,
        "features": combined_features,
    }
    args.output.write_text(json.dumps(output_collection, separators=(",", ":")) + "\n", encoding="utf-8")
    invalid = sum(not shape(feature["geometry"]).is_valid for feature in features)
    print(json.dumps({"output": str(args.output), "features": len(features), "invalidGeometryCount": invalid, "bytes": args.output.stat().st_size}))
    return 0 if invalid == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
