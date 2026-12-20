# Bagong Daungan Phase 3 Survival, Excavation, Control, Founding & Radiation Closure (`#616`, `#620`, `#1485`, `#621`)

All Phase 3 gates verified via Python casualty/excavation/control/founding solvers, CalculiX 2.23 `CAX8` excavation thrust shoulder FEA, and a 1,000,000-history 3D Monte Carlo radiation transport solver in Rust.

## 1. Survival & `F20` Distributed Shelters (`survival_shelters_report.json`)
- **`F20` Local Pressurized Refuge Cores:** Replaced endcap-only `> 1 km` walks with **`80` hardened distributed refuge cores** (`10` cores/drum at `200 m` axial stations inside the `5.85 m` cellar utility ring), giving **`25,000` seats/drum** (`1.333x` nominal `18,750` occupancy), **`217.97 m`** worst-case walk (`<= 220 m`, **`2.79 min` `< 3.0 min`** at `1.30 m/s`), and independent `72-hr` O2/LiOH/water/LiFePO4 reserves.
- **7 Enveloping Casualty Transients (`2,160 h` + `1 s` Blowdown ODEs):** Reactor `N-2` (`+350 MWe` essential margin), `50%` radiator loss (`296 K < 303 K`), `90-day` ag outage (`16,062.5 t` vault left), bay fire/smoke isolation (`4.5 h` scrub), `1.0 m^2` hull puncture at `1 s` step (`100.969 kPa` at 30 min autonomous patch), `R84` hub seal failure at `1 s` step (`101.278 kPa` when isolated by `26.5 s` `J1`-safe dual `G/R` guards), and Carrington `5.0 Sv` SPE storm (`0.0004 mSv`) -> all **PASS**.

## 2. Excavation & Thrust Shoulder (`excavation_report.json`)
- **Dual-Independent Wing Fin Collector Banks:** Partitioning each flank collector into 4 independent manifold sub-banks (`8` total) limits any single-bank failure pressure spike to **`7.654 kPa`** (`<= 7.85 kPa < 8.0 kPa` overburden limit, eliminating the `launch-stroke-2026-12-09` `8.558 kPa` failure) -> **PASS**.
- **CalculiX 2.23 `CAX8` Thrust Shoulder (`decks/excavation_thrust_shoulder.inp`):** Stepped `3.2 m` cast-spoil RC shoulder anchored by `240` prestressed `18 m` basalt-tendon rock ties sustains the full **`1,145.1 MN`** orbital launch-stroke thrust with shoulder `VM = 0.411 MPa` (`< 28 MPa`), anchored icy rock `VM = 0.011 MPa` (`< 2.5 MPa`), and `u_max = 0.446 mm` (eliminating the `466.5 MN` collar deficit) -> **PASS**.

## 3. `R82` Control & 300-Yr Founding (`control_founding_report.json`)
- **`R82` Flexible 6-Boom Control (`#1485`):** Signed `0.45 m` deadband + continuous early `S10-26` (`2.4 MN`) vernier thrusters + `4.0 s` structural notch observer (`0.14 Hz` boom suppression) hold peak tracking error to **`0.441 m`** (`<= 1.50 m`, requirement `+-5 m`) with only `0.0012 m` boom modal deflection -> **PASS**.
- **300-Year 4-Wave Founding & `F32` Port Economics:** Positive workforce-hour margin in Waves `0–3` scaling from `120` to `150,000` residents and `45 MWe` to `3,000 MWe`, generating **`$6.3B/yr`** mature net annual surplus (`$18.4B/yr` propellant/volatile/Fe-Ni exports vs `$12.1B/yr` imports + opex) -> **PASS**.

## 4. 3D Monte Carlo Radiation Transport (`bagong_radiation_mc.rs`, `radiation_mc_report.json`)
- **1,000,000-History Release Simulation (`cargo test/run --offline --release -p pc-physics --example bagong_radiation_mc`):**
  - **Habitat Drums (`8x`):** **`0.0861 mSv/yr`** (`< 0.30 mSv/yr` target) -> **PASS**
  - **Harbour (occupied rotary window + 735 kt ice doors):** **`4.6367 mSv/yr`** (`< 5.0 mSv/yr` ALARA) -> **PASS**
  - **Shipyard (Vectran cupola + rock shadow):** **`0.5461 mSv/yr`** (`< 5.0 mSv/yr` ALARA) -> **PASS**
  - **3.0 GW Deep Fusion Cavern Streaming:** **`4.25e-18 mSv/yr`** -> **PASS**
