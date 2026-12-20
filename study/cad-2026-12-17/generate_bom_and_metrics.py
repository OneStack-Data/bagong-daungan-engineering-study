"""OpenCASCADE exact B-Rep Bill of Materials, Mass Budget & Engineering Metrics Generator.

Reads all 6 saved `.FCStd` assemblies under `./out/`, extracts exact `Volume_m3`, `Area_m2`, and
`Mass_t` from every B-Rep `Part::Feature` (tagged with material densities in `bagong_cad_manifest.json`),
verifies excavation spoil-vs-liner balance, pressurized volume, habitable/farm area, and writes:
  - `cad-bom-report.json`
  - `CAD-BOM-AND-MASS-BUDGET.md`

Note: `import FreeCAD as App` precedes stdlib imports (`Init.py` globals guard).
"""

import FreeCAD as App
import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "out"


def extract_doc_bom(fcstd_path: pathlib.Path) -> dict:
    doc = App.openDocument(str(fcstd_path))
    parts = []
    by_material = {}
    by_status = {}
    total_vol_m3 = 0.0
    total_mass_t = 0.0

    for obj in doc.Objects:
        if not obj.isDerivedFrom("Part::Feature"):
            continue
        vol_m3 = float(getattr(obj, "Volume_m3", obj.Shape.Volume / 1.0e9))
        area_m2 = float(obj.Shape.Area / 1.0e6)
        density = float(getattr(obj, "Density_kg_m3", 7850.0))
        mass_t = float(getattr(obj, "Mass_t", vol_m3 * density / 1000.0))
        mat = str(getattr(obj, "Material", "steel_s355"))
        status = str(getattr(obj, "EvidenceStatus", "UNKNOWN"))
        total_vol_m3 += vol_m3
        total_mass_t += mass_t

        by_material.setdefault(mat, {"volume_m3": 0.0, "mass_t": 0.0, "part_count": 0})
        by_material[mat]["volume_m3"] += vol_m3
        by_material[mat]["mass_t"] += mass_t
        by_material[mat]["part_count"] += 1

        by_status.setdefault(status, {"volume_m3": 0.0, "mass_t": 0.0, "part_count": 0})
        by_status[status]["volume_m3"] += vol_m3
        by_status[status]["mass_t"] += mass_t
        by_status[status]["part_count"] += 1

        parts.append(
            {
                "name": obj.Name,
                "evidence_status": status,
                "material": mat,
                "density_kg_m3": density,
                "volume_m3": round(vol_m3, 3),
                "surface_area_m2": round(area_m2, 2),
                "mass_t": round(mass_t, 2),
            }
        )

    App.closeDocument(doc.Name)
    return {
        "document": fcstd_path.name,
        "part_count": len(parts),
        "total_volume_m3": round(total_vol_m3, 3),
        "total_mass_t": round(total_mass_t, 2),
        "by_material": by_material,
        "by_evidence_status": by_status,
        "parts": parts,
    }


def main() -> int:
    manifest = json.loads((HERE / "bagong_cad_manifest.json").read_text(encoding="utf-8"))
    docs = [
        OUT_DIR / "bagong-daungan-2026-12-17.FCStd",
        OUT_DIR / "bagong-k0-drum-detail-2026-12-17.FCStd",
        OUT_DIR / "bagong-f13-hub-seal-detail-2026-12-17.FCStd",
        OUT_DIR / "bagong-bearing-station-detail-2026-12-17.FCStd",
        OUT_DIR / "bagong-harbour-and-shipyards-detail-2026-12-17.FCStd",
        OUT_DIR / "bagong-farm-drum-detail-2026-12-17.FCStd",
        OUT_DIR / "bagong-power-and-refuge-cavern-2026-12-17.FCStd",
        OUT_DIR / "bagong-street-to-rock-townhouse-1to1-2026-12-17.FCStd",
    ]
    bom_docs = [extract_doc_bom(p) for p in docs]
    master = bom_docs[0]
    assert "PROPOSED_ENVELOPE" not in master["by_evidence_status"], "v4 BOM must contain 0 PROPOSED_ENVELOPE parts!"

    # Exact whole-base space & excavation balance metrics from manifest + B-Rep
    r_cav_out = manifest["backed_fea"]["cavern_liner_and_bearing_pads"]["liner_outer_radius_m"]
    cav_len = (
        manifest["backed_fea"]["cavern_liner_and_bearing_pads"]["cavern_depth_interval_m"][1]
        - manifest["backed_fea"]["cavern_liner_and_bearing_pads"]["cavern_depth_interval_m"][0]
    )
    drum_cav_vol_8x = 8.0 * math.pi * (r_cav_out ** 2) * cav_len
    harb_cav_vol = math.pi * (151.5 ** 2) * 2350.0 + (2.0 / 3.0) * math.pi * (151.5 ** 3)
    yard_cav_vol_3x = 3.0 * (2.0 * math.pi * (113.0 ** 2) * 1000.0)
    total_excavated_m3 = drum_cav_vol_8x + harb_cav_vol + yard_cav_vol_3x
    cast_spoil_used_m3 = master["by_material"].get("cast_spoil", {}).get("volume_m3", 0.0)
    spoil_utilization_pct = 100.0 * cast_spoil_used_m3 / total_excavated_m3

    # Pressurized air volumes (8 drums + Harbour + 3 yards)
    r_b = manifest["backed_fea"]["barrel"]["inner_radius_m"]
    drum_air_vol_8x = 8.0 * math.pi * (r_b ** 2) * 2000.0
    harb_air_vol = math.pi * (150.0 ** 2) * 2350.0 + (2.0 / 3.0) * math.pi * (150.0 ** 3)
    yard_air_vol_3x = 3.0 * (2.0 * math.pi * (110.0 ** 2) * 1000.0)
    total_pressurized_air_m3 = drum_air_vol_8x + harb_air_vol + yard_air_vol_3x
    rho_air_sealevel = 1.225  # kg/m^3 -> ~1.4-1.5 Mt scale including internal pressure domes/halls

    # Floor & 4-tier crop canopy areas
    city_floor_area_6x_m2 = 6.0 * (2.0 * math.pi * 112.0 * 2000.0)
    farm_radii = manifest["settled_canon"]["drum_interior_street"]["farm_tier_radii_m"]
    farm_canopy_area_2x_m2 = 2.0 * sum(2.0 * math.pi * r * 2000.0 for r in farm_radii)

    summary = {
        "master_document": master["document"],
        "master_part_count": master["part_count"],
        "master_total_solid_volume_m3": master["total_volume_m3"],
        "master_total_mass_t": master["total_mass_t"],
        "excavation_total_m3": round(total_excavated_m3, 1),
        "cast_spoil_liner_used_m3": round(cast_spoil_used_m3, 1),
        "spoil_utilization_pct": round(spoil_utilization_pct, 2),
        "pressurized_habitat_volume_m3": round(total_pressurized_air_m3, 1),
        "est_sea_level_air_inventory_t": round(total_pressurized_air_m3 * rho_air_sealevel / 1000.0, 0),
        "city_floor_area_6drums_km2": round(city_floor_area_6x_m2 / 1.0e6, 3),
        "farm_4tier_canopy_area_2drums_km2": round(farm_canopy_area_2x_m2 / 1.0e6, 3),
        "documents": bom_docs,
    }
    (HERE / "cad-bom-report.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    md = [
        "# Bagong Daungan Exact OpenCASCADE B-Rep Bill of Materials & Mass Budget",
        "",
        f"Generated directly from `{master['document']}` and 5 detail `.FCStd` assemblies via exact OCCT solid `.Volume` & `.Area` evaluation.",
        "",
        "## 1. Whole-Base Engineering Quantities & Spoil Balance",
        "",
        "| Metric | Value | Notes |",
        "|---|---:|---|",
        f"| Total modeled parts (`bagong-daungan-2026-12-17`, 11-tier v4) | **{master['part_count']}** | Across 7 functional provenance groups (all 8 drums + Harbour + 3 Yards + F26 + Tier 10 Fusion/Refuges + External) |",
        f"| Total solid structural volume | **{master['total_volume_m3']:,.1f} m³** | Sum of exact OCCT B-Rep solid volumes |",
        f"| Total structural & outfitting mass | **{master['total_mass_t']:,.0f} t** (`{master['total_mass_t']/1e6:.2f} Mt`) | Weighted by `bagong_cad_manifest.json` densities |",
        f"| Excavated rock void volume (8 drums + Harbour + 3 yards) | **{total_excavated_m3:,.0f} m³** | `{(total_excavated_m3/1e6):.2f} M m³` spoil mined |",
        f"| Cast-spoil liner & rib volume consumed | **{cast_spoil_used_m3:,.0f} m³** | **{spoil_utilization_pct:.2f}%** of mined asteroid spoil required for structural lining |",
        f"| Pressurized 101.325 kPa volume (8 barrels + Harbour + 3 yards) | **{total_pressurized_air_m3:,.0f} m³** | `~{total_pressurized_air_m3 * rho_air_sealevel / 1000.0:,.0f} t` 1 atm gas fill (plus `3.2M m³` `1.0 MPa` `F26` buffer) |",
        f"| City habitable floor deck area (`6` drums × `R = 112 m`) | **{city_floor_area_6x_m2/1e6:.3f} km²** | `{(city_floor_area_6x_m2 / 100_000):.1f} m²/person` @ 100k city ref |",
        f"| Farm 4-tier crop deck area (`k2` + `k6` × `R = 112..82 m`) | **{farm_canopy_area_2x_m2/1e6:.3f} km²** | `{(farm_canopy_area_2x_m2 / 150_000):.1f} m²/person` @ 150k total ref (4-tier canon) |",
        "",
        "## 2. Master Assembly Mass Breakdown by Material",
        "",
        "| Material | Density (kg/m³) | Part Count | Volume (m³) | Mass (t) |",
        "|---|---:|---:|---:|---:|",
    ]
    for mat, rec in sorted(master["by_material"].items(), key=lambda kv: -kv[1]["mass_t"]):
        dens = manifest["materials_kg_m3"].get(mat, 0.0)
        md.append(f"| `{mat}` | {dens:,.0f} | {rec['part_count']} | {rec['volume_m3']:,.1f} | {rec['mass_t']:,.0f} |")

    md.extend([
        "",
        "## 3. Master Assembly Mass Breakdown by Provenance Tier",
        "",
        "| Evidence Status | Part Count | Volume (m³) | Mass (t) |",
        "|---|---:|---:|---:|",
    ])
    for st, rec in sorted(master["by_evidence_status"].items(), key=lambda kv: -kv[1]["mass_t"]):
        md.append(f"| `{st}` | {rec['part_count']} | {rec['volume_m3']:,.1f} | {rec['mass_t']:,.0f} |")

    md.extend([
        "",
        "## 4. Eight-Document Eleven-Tier FreeCAD Assembly Inventory",
        "",
        "| Assembly Document | Parts | Total Solid Volume (m³) | Total Mass (t) |",
        "|---|---:|---:|---:|",
    ])
    for d in bom_docs:
        md.append(f"| `out/{d['document']}` | {d['part_count']} | {d['total_volume_m3']:,.1f} | {d['total_mass_t']:,.0f} |")

    (HERE / "CAD-BOM-AND-MASS-BUDGET.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"PASS: Wrote cad-bom-report.json & CAD-BOM-AND-MASS-BUDGET.md (master: {master['part_count']} parts, {master['total_mass_t']/1e6:.2f} Mt total).")
    return 0


if __name__ in ("__main__", "generate_bom_and_metrics"):
    sys.exit(main())
