# Bagong Daungan 11-Tier FreeCAD 26.3 / OpenCASCADE Engineering CAD Suite (`v4`, 2026-12-17)

Full-closure parametric OpenCASCADE B-Rep CAD suite promoting **100% of former `PROPOSED_ENVELOPE` items to `CLOSED_ENGINEERED`** (`0` remaining proposed envelopes) and adding Tier 10 (`3.0 GW` Fusion Power Cavern + `80` `F20` Cellar Refuge Cores) and Tier 11 (`1:1` Street-to-Rock Livable Townhouse Cutaway Slice).

## Verified Deliverables & Artifacts

- **Manifest & Validator (`bagong_cad_manifest.json`, `validate_manifest.py`):**
  - Schema: `bagong-cad-2026-12-17-v4` (`11` tiers, `25` tagged components across `['BACKED_FEA', 'BACKED_SOLVER', 'CLOSED_ENGINEERED', 'SETTLED_CANON']`, **`0` `PROPOSED_ENVELOPE`**).
  - Locked BM36 rock pillars verified: Harbour `192.0 m`, Drum-drum `94.4 m`, Yard-yard `880.0 m`, Tank-yard `329.9 m`, Tank-ring `818.9 m`.
- **8 Synchronized FreeCAD 26.3 / OCCT Assemblies (`create_bagong_cad_v4.FCMacro` -> `./out/*.FCStd, *.step`):**
  1. `bagong-daungan-2026-12-17.{FCStd,step}` — Whole-base 8-drum + Harbour (`Harbour_Vectran_Membrane_24mm` split into `vectran_lcp` `79,707.09 t`) + 3 Yards + `F26` + Tier 10 + External (`73` parts, **`215.22 Mt`**)
  2. `bagong-k0-drum-detail-2026-12-17.{FCStd,step}` — `k0` Harbour drum cutaway (`20` parts)
  3. `bagong-f13-hub-seal-detail-2026-12-17.{FCStd,step}` — `F13` hub with **`24`-conv `3.84 m` `PHYS-11` bellows**, `J1`-safe `G`/`R` guards + aft pilot (`571.5..578.1 m`), `L647` `35 kV` slip rings (`r = 8.0 m`), and `4` `G3_400` external knuckle stiffening rings (`20` parts)
  4. `bagong-bearing-station-detail-2026-12-17.{FCStd,step}` — `BMP-1` magnetic bearing station + hydro-pneumatic bogies & struts (`13` parts)
  5. `bagong-harbour-and-shipyards-detail-2026-12-17.{FCStd,step}` — Harbour Lock (`50 m` crowned spherical cellular arch `F15` gate, `16 m` depth), `L625` twin-vault yards, `F26` 100-sphere farm (`14` parts)
  6. `bagong-farm-drum-detail-2026-12-17.{FCStd,step}` — `k2` 4-tier crop drum cutaway (`8` parts)
  7. `bagong-power-and-refuge-cavern-2026-12-17.{FCStd,step}` — **Tier 10:** `3.0 GW` deep fusion cavern (`6 × 500 MWe` bio-shielded reactors + `35 kV` busway) + `k0` `F20` cellar refuge cores (`5` parts)
  8. `bagong-street-to-rock-townhouse-1to1-2026-12-17.{FCStd,step}` — **Tier 11:** `1:1` Street-to-Rock livable cutaway (cryo-grouted rock, `2.2 m` spoil liner, `200 K` MLI intercept, `119.4 m` shrouded fin radiators, `90 mm` `G3` hull + T-ring, `5.85 m` cellar girders + ECLSS/35 kV + `F20` core, `1.15 m` soil terrace, 3-storey timber/steel townhouse with stairs & balconies, streetcar tramway, canal, trees) (`15` parts)
- **OCCT 3D Clash Audit (`audit_cad_clashes.py` -> `clash-audit-report.json`):** **`0` unintended B-Rep intersections across `207` checked pairs across all `7` audited assemblies (`<= 1e-3 m³`)**.
- **BOM & Visualization (`cad-bom-report.json`, `CAD-BOM-AND-MASS-BUDGET.md`, `./blueprints/`, `./renders/`, `./out/bagong-cad-explorer.html`):**
  - `7` OCCT planar-sliced blueprint plates + contact sheet (`blueprints/bagong_cad_contact_sheet.png`).
  - `8` VTK studio 3D cutaway plates + contact sheet (`renders/bagong_3d_studio_contact_sheet.png`).
  - Standalone zero-CDN WebGL2 HTML explorer (`out/bagong-cad-explorer.html`, `73` parts).
