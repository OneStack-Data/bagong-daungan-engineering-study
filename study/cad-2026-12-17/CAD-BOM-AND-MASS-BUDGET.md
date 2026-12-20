# Bagong Daungan Exact OpenCASCADE B-Rep Bill of Materials & Mass Budget

Generated directly from `bagong-daungan-2026-12-17.FCStd` and 5 detail `.FCStd` assemblies via exact OCCT solid `.Volume` & `.Area` evaluation.

## 1. Whole-Base Engineering Quantities & Spoil Balance

| Metric | Value | Notes |
|---|---:|---|
| Total modeled parts (`bagong-daungan-2026-12-17`, 11-tier v4) | **73** | Across 7 functional provenance groups (all 8 drums + Harbour + 3 Yards + F26 + Tier 10 Fusion/Refuges + External) |
| Total solid structural volume | **91,172,385.7 m³** | Sum of exact OCCT B-Rep solid volumes |
| Total structural & outfitting mass | **215,218,389 t** (`215.22 Mt`) | Weighted by `bagong_cad_manifest.json` densities |
| Excavated rock void volume (8 drums + Harbour + 3 yards) | **1,407,366,206 m³** | `1407.37 M m³` spoil mined |
| Cast-spoil liner & rib volume consumed | **64,615,527 m³** | **4.59%** of mined asteroid spoil required for structural lining |
| Pressurized 101.325 kPa volume (8 barrels + Harbour + 3 yards) | **1,101,156,499 m³** | `~1,348,917 t` 1 atm gas fill (plus `3.2M m³` `1.0 MPa` `F26` buffer) |
| City habitable floor deck area (`6` drums × `R = 112 m`) | **8.445 km²** | `84.4 m²/person` @ 100k city ref |
| Farm 4-tier crop deck area (`k2` + `k6` × `R = 112..82 m`) | **9.752 km²** | `65.0 m²/person` @ 150k total ref (4-tier canon) |

## 2. Master Assembly Mass Breakdown by Material

| Material | Density (kg/m³) | Part Count | Volume (m³) | Mass (t) |
|---|---:|---:|---:|---:|
| `cast_spoil` | 2,200 | 15 | 64,615,526.7 | 142,154,159 |
| `steel_s355` | 7,850 | 39 | 5,513,031.3 | 43,277,296 |
| `composite_deck` | 2,400 | 3 | 8,590,873.6 | 20,618,097 |
| `aluminium_truss` | 2,700 | 7 | 2,293,669.8 | 6,192,908 |
| `aerogel_cryo` | 120 | 2 | 9,190,034.6 | 1,102,804 |
| `copper_alloy` | 8,960 | 3 | 118,621.4 | 1,062,848 |
| `ice_shield_core` | 920 | 3 | 794,098.4 | 730,570 |
| `vectran_lcp` | 1,410 | 1 | 56,529.9 | 79,707 |

## 3. Master Assembly Mass Breakdown by Provenance Tier

| Evidence Status | Part Count | Volume (m³) | Mass (t) |
|---|---:|---:|---:|
| `BACKED_FEA` | 19 | 47,796,703.8 | 98,953,753 |
| `SETTLED_CANON` | 21 | 39,081,208.7 | 95,372,956 |
| `CLOSED_ENGINEERED` | 32 | 4,281,475.0 | 20,879,722 |
| `BACKED_SOLVER` | 1 | 12,998.1 | 11,958 |

## 4. Eight-Document Eleven-Tier FreeCAD Assembly Inventory

| Assembly Document | Parts | Total Solid Volume (m³) | Total Mass (t) |
|---|---:|---:|---:|
| `out/bagong-daungan-2026-12-17.FCStd` | 73 | 91,172,385.7 | 215,218,389 |
| `out/bagong-k0-drum-detail-2026-12-17.FCStd` | 20 | 2,702,238.2 | 7,548,483 |
| `out/bagong-f13-hub-seal-detail-2026-12-17.FCStd` | 20 | 41,721.9 | 327,847 |
| `out/bagong-bearing-station-detail-2026-12-17.FCStd` | 13 | 54,176.6 | 220,448 |
| `out/bagong-harbour-and-shipyards-detail-2026-12-17.FCStd` | 14 | 21,952,543.2 | 53,926,792 |
| `out/bagong-farm-drum-detail-2026-12-17.FCStd` | 8 | 2,710,314.7 | 7,347,404 |
| `out/bagong-power-and-refuge-cavern-2026-12-17.FCStd` | 5 | 1,133,912.4 | 2,811,474 |
| `out/bagong-street-to-rock-townhouse-1to1-2026-12-17.FCStd` | 15 | 12,384.5 | 26,162 |
