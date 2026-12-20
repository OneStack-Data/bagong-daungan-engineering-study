# Bagong Daungan `0042:32` Parcel-Level Refuge Audit (`k3` Traders' & `k5` Church-and-Mosque)

Pure-Python `proposal.json`-grade parcel-by-parcel accounting audit satisfying **Record `0042:32, 33, 40–42, 100, 120–122`** and the **refuge prerequisite for `#555` hold release**.

## Verified Summary (`overall_status: PASS`)

| Criterion (`0042:32`) | Target / Rule | `k3` Traders' (`+2.93 rpm`) | `k5` Church-and-Mosque (`−2.93 rpm`) | Status |
|---|---|---|---|---|
| Baseline `capacity.json` parity | Exact seeded match | `7597` plots (`0` overlaps) | `7578` plots (`0` overlaps, landmarks clear) | **PASS** |
| Max building height (`0042:8`) | `<= 3` storeys (`1.00–1.08 g`), `0` on `0.96 g` roofs | `0` plots `>3` storeys (`979` capped) | `0` plots `>3` storeys (`1033` capped) | **PASS** |
| Retained `1 g` housing (`25k` / `50k` surge) | `~21+ m²/person` @ `50k`, `18–22%` convertible | `49.52 m²/p` (`24.76 m²/p` surge; `21.52%` convertible) | `49.91 m²/p` (`24.95 m²/p` surge; `21.16%` convertible) | **PASS** |
| Schools & childcare campuses | `4–5` sites, double-shift `6,000–7,500+` pupils | `5` schools (`25,398 m²` 3-lvl GFA; `16,932` surge cap) | `5` schools (`24,848 m²` 3-lvl GFA; `16,564` surge cap) | **PASS** |
| Maternity hospital & clinics (`0042:40`) | Reach 3 Maternity + `2` clinics (`<= 0.30 mSv/yr`) | `1` hospital (`7,292 m²` GFA) + `2` clinics (`0.0861 mSv/yr`) | `1` hospital (`7,292 m²` GFA) + `2` clinics (`0.0861 mSv/yr`) | **PASS** |
| Dry-food vaults & reserves (`0042:33`) | `>= 4,800 m³` (`3,600 t`), `4,531 t` H2O, `1,046 t` loop | `13,138.6 m³` (`9,854.0 t`) + cisterns | `13,033.5 m³` (`9,775.1 t`) + cisterns | **PASS** |
| Independent heat & power (`0042:41–42`) | `>= 225 MW` internal extraction, `2 x 5 km²`, `200 MWe` | `934.75 MW` shrouded fins + `10 km²` arrays + `230 MWe` | `934.75 MW` shrouded fins + `10 km²` arrays + `230 MWe` | **PASS** |
| Immediate `F20` cellar refuge cores | `10` cores/drum, `25,000` seats, `<= 220 m` walk | `10` cores, `25,000` seats, `217.97 m` (`2.79 min`) | `10` cores, `25,000` seats, `217.97 m` (`2.79 min`) | **PASS** |
| Coupled urban + surge mass (`F10`) | `<= 5.0 Mt` FEA structural payload limit | `1.537 Mt` | `1.543 Mt` | **PASS** |
| Canonical landmarks & heritage preserved | Exact `daungan.py` landmarks & morphology | Twin Avenue A/B Market Arcades (`~182 x 44.6 m`), Lantern Park, Guildhall | Harbour Nazarene Basilica, dual end-wall 3-/5-tier Mosques + Bedug towers, Cloister Park | **PASS** |

## Files
- [run_k3_k5_parcel_audit.py](run_k3_k5_parcel_audit.py) — deterministic generator & verifier
- [k3_parcel_proposal.json](k3_parcel_proposal.json) — `k3` Traders' parcel-by-parcel ledger
- [k5_parcel_proposal.json](k5_parcel_proposal.json) — `k5` Church-and-Mosque parcel-by-parcel ledger
- [k3_k5_refuge_audit_report.json](k3_k5_refuge_audit_report.json) — machine-verifiable gate summary
