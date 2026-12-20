# Bagong Daungan — Open Engineering Study & Interactive Prototype

**A multi-physics digital twin of a 150,000-person spinning city carved inside real Hilda-family asteroid `(39282) 2001 BM36` (~18.8 km across, ~4 AU from the Sun).**

Built for **Planetary Command** / **The Counter**.

![Bagong Daungan — Traders Drum (k3) Axial View](docs/media/traders-drum-city-sky.jpg)

### 🚀 **[Launch the Interactive Prototype (1:24 CAD→Blender Walkthrough + 3D Drum Cart + 2:14 Doc) →](https://onestack-data.github.io/bagong-daungan-engineering-study/)**
### 🛞 **[Drive the Curved Drum Directly (Zero-Dependency 3D WebGL) →](https://onestack-data.github.io/bagong-daungan-engineering-study/drum-carts/)**

---

## How This Study Was Run (Not One-Shot AI Slop)

Between **Oct 19 and Dec 20, 2026 (62 days)**, a human steered vision, taste, and trade-offs while frontier AI **led** the multi-physics engineering study under ruthless adversarial review:

- **Real volume:** **271** engineering-study commits + **318** Blender 3D commits (`589` total), **89 sequential rounds (`R02–R90`)**, and **113+ explicit human engineering decisions**.
- **R01–R03 rubble-pile shock:** Checking real asteroid `(39282) 2001 BM36` showed ice-bearing rubble overburden (`~12–21 kPa`) is ~5× weaker than 1-atm air → forced a full redesign around 24 mm woven Vectran membranes, 26 m cryo-grout liners, and holding surrounding rock at `125.35 K`.
- **Adversarial self-rejection (`R04–R90`):** Multi-chat reviewers repeatedly returned `CANNOT ESTABLISH FEASIBILITY` instead of rubber-stamping ideas.
- **Mechanical dead-ends caught (`R87`, `J1–J5`):** Fixed rear rails colliding with freight carriers and a stuck retractable pilot jamming both central pressure gates → full pivot to a 24-convolution bellows carrier with a 2-stage active scavenge seal (`3.50 m` aft park clearance).
- **Negative-control FEA (`CalculiX 2.23`):** Deliberately ran failing endcap `G1_150` (`688.9 MPa`, `λ₁ = 1.89` knuckle buckling) to prove the mesh catches failure → redesigned to `G3_400` + 4 knuckle rings (`191.0 MPa`, `λ₁ = 34.39`).
- **Blind cold-read QA:** Fresh agents that didn't build the Blender scenes failed early passes (road-blocking spokes, cooling-main collisions) until mesh QA hit `0/0/0/0/0` and CAD v4 hit `0 / 207` OCCT clashes.

---

## Status at a Glance (`closure-2026-12-17`)

- **Computational, CAD & Multi-Physics Closure:** **Complete (`33/33` findings `F01–F33` closed in simulation & CAD)**
- **Physical Qualification (`#617`):** **Intentionally OPEN** — simulations do *not* substitute for physical tests of rubble-pile asteroid regolith, cryogenic grout bonding, full-scale bellows fatigue, and seamed Vectran membrane tear strength.

| Metric | Verified Result | Source |
|---|---|---|
| **CAD Master Assembly** | **215.22 Mt** (`91.17M m³` solid, **73** OCCT solids, **0 / 207 clashes**) | [`study/cad-2026-12-17/CAD-BOM-AND-MASS-BUDGET.md`](study/cad-2026-12-17/CAD-BOM-AND-MASS-BUDGET.md) |
| **Spoil Rock Utilization** | **4.59%** of `1.41B m³` mined rock needed for cast-spoil liners | [`study/cad-2026-12-17/cad-bom-report.json`](study/cad-2026-12-17/cad-bom-report.json) |
| **CalculiX 2.23 3D FEA** | **13 / 13** decks PASS (`C3D20`, `CAX8`, `S8R`, `NLGEOM`, buckling) | [`study/closure-2026-12-17/structural/structural_fea_report.json`](study/closure-2026-12-17/structural/structural_fea_report.json) |
| **Failure-Driven Redesign** | `G1_150` negative control (`688.9 MPa`, `λ₁ = 1.89`) → stiffened `G3_400` (`191.0 MPa`, **`λ₁ = 34.39`**) | [`study/closure-2026-12-17/structural/README.md`](study/closure-2026-12-17/structural/README.md) |
| **Power & Space Radiators** | `3.0 GWe` (`6×500`), **14.67 GWth** rejection (`240k`-ray BM36 trace, `0.00 MW` residual) | [`study/closure-2026-12-17/systems/power_thermal_report.json`](study/closure-2026-12-17/systems/power_thermal_report.json) |
| **Cryo-Rock Thermal Margin** | `125.35 K` steady → `126.69 K` after `30 d` outage (**`1,227.3 d`** to `180 K`) | [`study/closure-2026-12-17/systems/power_thermal_report.json`](study/closure-2026-12-17/systems/power_thermal_report.json) |
| **150k-Person ECLSS** | `99.29%` water closure · `2.91e-11 kg/d` CHON residual · `180 d` farm blackout survival | [`study/closure-2026-12-17/systems/eclss_report.json`](study/closure-2026-12-17/systems/eclss_report.json) |
| **Radiation Shielding (1M Rays)** | Drum **`0.0000 mSv/yr`**, Harbour `0.0484`, Shipyard `0.0155`, Fusion `1.13e-32` | [`study/closure-2026-12-17/survival_construction_radiation/radiation_mc_report.json`](study/closure-2026-12-17/survival_construction_radiation/radiation_mc_report.json) |
| **Refuges & Decompression** | `80× F20` cores (`200k` seats, `217.97 m` max walk, `1 m²` hole `>70 kPa` for `3,146 min`) | [`study/closure-2026-12-17/survival_construction_radiation/survival_shelters_report.json`](study/closure-2026-12-17/survival_construction_radiation/survival_shelters_report.json) |

---

## Reproduce the Solvers Locally (Zero Dependencies)

Requires only a standard Rust toolchain (`cargo`). Runs completely offline in seconds:

```bash
git clone https://github.com/OneStack-Data/bagong-daungan-engineering-study.git
cd bagong-daungan-engineering-study

# 1. Structural dynamics, Campbell whirl, J1-J3 seal clearance & R85-R90 carrier routing
cargo run --release --example bagong_closure_structural

# 2. Coupled 7-mode power, thermal, ECLSS & Harbour airlock ODE simulation
cargo run --release --example bagong_coupled_habitat_sim

# 3. 1,000,000-history 3D CSG Monte Carlo radiation transport
cargo run --release --example bagong_radiation_mc
```

## What's Inside

- **`docs/`** — Live interactive web prototype (GitHub Pages): **1:24 CAD → Engineering → Blender Walkthrough** (moving FreeCAD v4 CAD, rotating hub seals & magnetic bearings, Blender city flythroughs, eye-level curved-street Blender walk, real-time NeDO neural cloth residents, playable Rust/WebGL payoff & receipts), **embedded 3D WebGL Drum Cart simulator** (`docs/drum-carts/`), 2:14 chaptered engineering documentary, 11-hotspot interactive blueprint explorer, 20-image Cycles/CAD gallery, live dropped-ball Coriolis simulator, 7-mode power & thermal explorer, casualty & Harbour lock ODE tester, CalculiX FEA/BOM charts, and searchable `F01–F33` closure matrix.
- **`study/closure-2026-12-17/`** — Complete `F01–F33` closure matrix, master design basis, **all 13 CalculiX `2.23` `.inp` FEA decks** (including `*HEAT TRANSFER` cryo-rock transient), Python ODE/thermal/ECLSS/lock/excavation scripts, and verified JSON reports.
- **`study/cad-2026-12-17/`** — Parametric FreeCAD `26.3` / OpenCASCADE B-Rep builders, clash audit (`0/207`), exact BOM & mass budget, studio cutaway renders, and engineering cross-section blueprints (`BP-01..BP-07`).
- **`examples/`** — Three standalone zero-dependency Rust solvers extracted cleanly from the project's physics engine.

## Visual Highlights

| Bill of Materials (215.22 Mt) | CalculiX 2.23 3D FEA Suite | 1M-Ray Radiation MC & ECLSS |
| :---: | :---: | :---: |
| ![](docs/media/plate-01-bom-mass-budget.jpg) | ![](docs/media/plate-02-calculix-fea-suite.jpg) | ![](docs/media/plate-03-radiation-eclss-survival.jpg) |

## Full 1080p Master Documentary & Release Archive

Download the full uncompressed `HIGH`-CRF `1920×1080 @ 24 fps` showcase video (`36.73 MB`) and full-res PNG data plates from the [v1.0-closure-2026-12-17 Release](https://github.com/OneStack-Data/bagong-daungan-engineering-study/releases/tag/v1.0-closure-2026-12-17).

## Citation & License

- **Code & solvers:** MIT License (see [`LICENSE`](LICENSE))
- **Reports, blueprints & media:** CC BY 4.0
- **Citation metadata:** [`CITATION.cff`](CITATION.cff) (ready for Zenodo DOI archiving)
