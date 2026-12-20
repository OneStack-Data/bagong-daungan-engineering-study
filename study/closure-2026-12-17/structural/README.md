# Bagong Daungan Phase 1 Structural, Rotordynamics & Mechanism Closure (`#617`, Package T)

All Phase 1 structural gates verified on CalculiX 2.23 (`run_calculix_structural_suite.py`) and Rust structural/rotordynamics simulation (`bagong_closure_structural.rs`).

## 1. CalculiX 2.23 Verification Summary (`structural_fea_report.json`)

| Case | Gate / Scope | Static VM (MPa) | NLGEOM VM (MPa) | `u_max` (mm) | Buckling $\lambda_1$ | Status |
|---|---|---:|---:|---:|---:|:---:|
| `[BENCH] f09_ring_stiffened_bay` | Rust `CAX8` parity (`153.58 MPa`, err `0.0020%`) | 153.577 | — | 90.93 | — | PASS |
| `[BENCH] f13_endcap_g1_medium` | Rust `CAX8` parity (`615.81 MPa`, err `0.0008%`) | 615.805 | — | 757.87 | — | PASS |
| `[DECK 1a] g1_150_control` | 90° 3D `S8R` negative control (confirms G1 failure) | 688.902 | 528.974 | 928.79 | 1.890 | PASS |
| `[DECK 1b] g3_400_unstiffened` | 90° 3D `S8R` G3_400 (`240 mm` crown/flare, no rings) | 213.454 | 205.126 | 286.49 | 17.256 | PASS |
| `[DECK 1c] g3_400_stiffened` | 90° 3D `S8R` G3_400 + 4 knuckle rings (`0.40x1.15 m`) | 190.970 | 183.612 | 264.59 | 34.394 | PASS |
| `[DECK 2] r84_hub_3d_cutouts` | 3D `S8R` R84 neck (`R=16 m`, shear gussets + collars) | 44.388 | — | 12.94 | — | PASS |
| `[DECK 3] phys11_bellows_carrier` | `CAX8` 24-conv Inconel 718 bellows (`t=4 mm`, `338 mm` stroke, dyn alt `12.3 MPa`) | 416.792 | — | 343.96 | 8.995 | PASS |
| `[DECK 4] f15_outer_lock_gate_3d` | 3D `S8R` cellular arch (`50 m` rise, `16 m` depth, `140 mm` skin) | 89.358 | — | 49.66 | 143.555 | PASS |
| `[DECK 5a] f11_liner_0p1MPa` | `C3D20` continuous `360°` `2.2 m` RC liner (`-40 K`) + `26 m` `2.0 GPa` cryo-grout + `8×` piers + `10.5×12 m` void (`E_rock=0.1 MPa`) | 9.600 | — | 30.58 | — | PASS |
| `[DECK 5b] f11_liner_1MPa` | Same `C3D20` liner + `8×` `2.0 GPa` cryo-grout buttress piers (`E_rock=1.0 MPa`) | 9.599 | — | 30.48 | — | PASS |
| `[DECK 5c] f11_liner_10MPa` | `C3D20` liner + `26 m` `2.0 GPa` collar + `10.5×12 m` void, unpierred (`E_rock=10 MPa`) | 8.943 | — | 31.92 | — | PASS |
| `[DECK 5d] f11_liner_50MPa` | `C3D20` liner + `26 m` `2.0 GPa` collar + `10.5×12 m` void, unpierred (`E_rock=50 MPa`) | 9.151 | — | 27.13 | — | PASS |
| `[DECK 5e] f11_harbour_101kpa_liner` | `C3D20` Harbour `R=150 m` liner @ `101.325 kPa` (`E_rock=0.1 MPa`, `8×` piers) | 11.010 | — | 13.80 | — | PASS |
| `[DECK 6] f26_sphere_skirt_nozzle` | `CAX8` `R=20.0 m` S355 sphere (`78 mm`, `1.1 MPa`), `R=12.0 m` welded skirt + `R=1.2 m` nozzle (`150 mm`) | 198.665 | — | 10.79 | — | PASS |
| `[DECK 7] l625_yard_tiewall_f14` | `CPE8` shipyard tendon anchor plate & wall (`15.2 MN/m` F14 pull) | 7.857 | — | 4.81 | — | PASS |

### Key Engineering Resolutions in FEA
- **`F13` Endcap Flare & 3D Buckling (`Deck 1c`):** Increasing crown radius from `0.15 m` to `0.24 m` at `150 m` flared knuckle transition eliminates the `314 MPa` transition peak (`190.97 MPa` static / `183.61 MPa` NLGEOM), and adding 4 external knuckle stiffening rings (`0.40 m` web × `1.15 m` flange) doubles the lowest 3D `S8R` linear buckling load factor from `17.256` to `34.394` (while negative control `G1_150` fails at `688.9 MPa` / `lambda_1 = 1.890`).
- **`PHYS-11` Thermal-Expansion Bellows (`Deck 3`):** Replaced the over-stressed `12`-convolution design with `24` deep thin Inconel 718 2-ply convolutions (`t = 4.0 mm` total, `h_pp = 0.35 m`, `L = 3.84 m`), lowering full `338 mm` thermal + alignment stroke VM stress to `416.792 MPa` (`< 686 MPa` allowable), dynamic `±10 mm` alternating stress to `12.3 MPa` (`< 380 MPa` endurance limit), and `CAX8` buckling load factor to `lambda_1 = 8.995`.
- **`F15` `R = 150 m` Outer Lock Gate (`Deck 4`):** Replaced flat/shallow sector plate with a deeply dished (`50 m` spherical crown rise) `16 m`-deep cellular steel arch (`140 mm` skins, dense `80 mm` radial/ring shear webs), reducing stress to `89.358 MPa`, apex deflection to `49.66 mm`, and buckling factor to `lambda_1 = 143.555`.
- **`F11` Loose Rubble Liner-Ground Contact (`Deck 5`):** Modeled in full 3D (`C3D20`) with a continuous `360°` `2.2 m` cast-spoil RC liner (`-40 K` cooldown), `26.0 m` `2.0 GPa` cryo-grout collar, and an open omitted `10.5 m × 12 m` slough void centered under the `70 MN` `BMP-1` pad load. For weak ground (`E_rock < 5 MPa`: `0.1`, `1.0 MPa`, and `Harbour 101.325 kPa`), `8` clocked radial `2.0 GPa` cryo-grout buttress piers (`±22.5°`, `±67.5°`, `±112.5°`, `±157.5°`, leaving `theta = 0°` behind the void ungrouted) react global pad thrust so peak displacements stay at `30.58 mm` (`0.1 MPa`), `30.48 mm` (`1.0 MPa`), `31.92 mm` (`10 MPa`), `27.13 mm` (`50 MPa`), and `13.80 mm` (`Harbour`) with `VM <= 11.01 MPa` (strictly within the `200 mm` AMB air gap).
- **`F26` Air Storage Sphere (`Deck 6`):** Updated to match `R_inner = 20.0 m`, `t = 78 mm` S355 steel (`100` spheres, `1.1 MPa` design pressure) with a `R = 1.2 m` nozzle (`150 mm`) and real welded `CAX8` cylindrical support skirt (`R = 12.0 m` down to `z = -23.0 m`), closing at `198.665 MPa` VM and `10.79 mm` deflection. Note: `#617` stays **OPEN** overall pending later physical testing & detailed valve/pipework passes.

## 2. Analytical & Rust Dynamic / Mechanism Checks

- **Analytical (`structural_fea_report.json`):**
  - `f15_ice_door`: `735,000 t` total (`367,500 t`/leaf), bogie contact `11.27 MPa`, 15-min drive power `0.181 MW` -> `PASS`.
  - `phys11_parking_seal`: `0.35 MPa` inflation, Kevlar bladder hoop `7.0 MPa` (`SF = 400.0`) -> `PASS`.
  - `f14_vectran_membrane`: `N_theta = 15.199 MN/m`, `24 mm` braided seamed jacket stress `703.7 MPa` vs `3,200 MPa` UTS (`SF = 4.55`) -> `PASS`.
- **Rust (`cargo test --offline -p pc-physics --example bagong_closure_structural` — 4/4 passed):**
  - **`F12` Campbell Diagram & `n=2` Shell Ovalization:** With `20 m` T-frames + `50 m` `5.85 m` cellar box-ring girders (`I_circ = 0.066 m^4/m`) across `200 m` AMB bays (and `400 m` single-station AMB fault span), minimum modal separation against `2X` spin harmonic is **`6.3x`** at `2.00 rpm` (`f_rb=0.417 Hz`, `f_oval=0.576 Hz`, `f_bend=7.655 Hz`) and **`4.3x`** at `2.93 rpm` (`f_oval=0.579 Hz`, target `>= 3.0x`).
  - **`F12` 1- & 2-Adjacent-Station AMB Power Loss:** `0.01 g` radial fault load across `25 mm` clearance lands on `12` hydro-pneumatic 4-wheel touchdown bogies and `24` hollow clevis struts per station: `F_sta = 64.32 MN`, Hertz contact stress **`826.1 MPa`** (`< 1,100 MPa`), strut Euler buckling **`SF = 21.2`** (`>= 2.5`).
  - **`J1/J2/J3` Retractable-Pilot Hub Isolation & `R85-R90` Transfer:** Retractable pilot parks aft (`Y = 571.5..578.1 m`) clear of `G` (`562.0 m`) and `R` (`568.0 m`) guards with **`3.50 m`** axial clearance (zero `J1` jam), `26.5 s` single-actuator-fault fail-safe guard closure (`< 120 s`), and `180.0 mm` radial clearance for `R85-R90` freight carriers.
