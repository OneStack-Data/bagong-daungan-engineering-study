"""Exhaustive OpenCASCADE 3D B-Rep boolean clash auditor (70+ pairs across 5 documents).

Evaluates `shape_a.common(shape_b).Volume <= 1e-3 m^3` across all critical structural,
bearing (`BMP-1`), cryo/shroud, F13 labyrinth/bellows/nozzles, R84 bridge/sleeves/spokes,
Harbour/Yards/`F15`/`F26`, and Farm (`k2`) interfaces. Writes `clash-audit-report.json`.

Note: `import FreeCAD as App` precedes stdlib imports (`Init.py` globals guard).
"""

import FreeCAD as App
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "out"
VOL_TOL_MM3 = 1.0e6  # 1e-3 m^3


def obj_map(doc):
    return {o.Name: o.Shape for o in doc.Objects if o.isDerivedFrom("Part::Feature")}


def check_pairs(shapes: dict, doc_label: str, pairs: list):
    results, failures = [], []
    for name_a, name_b, desc in pairs:
        assert name_a in shapes, f"Missing object {name_a} in {doc_label}"
        assert name_b in shapes, f"Missing object {name_b} in {doc_label}"
        sa, sb = shapes[name_a], shapes[name_b]
        if not sa.BoundBox.intersect(sb.BoundBox):
            vol_m3 = 0.0
        else:
            inter = sa.common(sb)
            vol_m3 = inter.Volume / 1.0e9
        passed = (vol_m3 * 1.0e9) <= VOL_TOL_MM3
        entry = {
            "document": doc_label,
            "pair": [name_a, name_b],
            "description": desc,
            "overlap_volume_m3": round(vol_m3, 6),
            "status": "PASS" if passed else "CLASH",
        }
        results.append(entry)
        if not passed:
            failures.append(entry)
    return results, failures


def main() -> int:
    doc_whole = App.openDocument(str(OUT_DIR / "bagong-daungan-2026-12-17.FCStd"))
    doc_f13 = App.openDocument(str(OUT_DIR / "bagong-f13-hub-seal-detail-2026-12-17.FCStd"))
    doc_bmp = App.openDocument(str(OUT_DIR / "bagong-bearing-station-detail-2026-12-17.FCStd"))
    doc_hy = App.openDocument(str(OUT_DIR / "bagong-harbour-and-shipyards-detail-2026-12-17.FCStd"))
    doc_fm = App.openDocument(str(OUT_DIR / "bagong-farm-drum-detail-2026-12-17.FCStd"))
    doc_t10 = App.openDocument(str(OUT_DIR / "bagong-power-and-refuge-cavern-2026-12-17.FCStd"))
    doc_t11 = App.openDocument(str(OUT_DIR / "bagong-street-to-rock-townhouse-1to1-2026-12-17.FCStd"))

    s_whole = obj_map(doc_whole)
    s_f13 = obj_map(doc_f13)
    s_bmp = obj_map(doc_bmp)
    s_hy = obj_map(doc_hy)
    s_fm = obj_map(doc_fm)
    s_t10 = obj_map(doc_t10)
    s_t11 = obj_map(doc_t11)

    whole_pairs = [
        ("k0_PressureBarrel_G3_90mm", "k0_ExternalT_RingFrames_20mPitch", "G3 skin vs 20 m T-section ring frames"),
        ("k0_PressureBarrel_G3_90mm", "k0_BearingStationFrames_11x", "G3 skin vs 11 bearing station frames"),
        ("k0_ExternalT_RingFrames_20mPitch", "k0_BearingStationFrames_11x", "20 m T-rings vs bearing frames"),
        ("k0_BearingStationFrames_11x", "k0_MagneticRotors_11x", "Bearing frames vs magnetic rotors"),
        ("k0_MagneticRotors_11x", "k0_MagneticStators_11x", "0.20 m magnetic bearing air gap"),
        ("k0_MagneticStators_11x", "k0_RadialStruts_11x24", "Magnetic stators vs 24 radial struts"),
        ("k0_MagneticStators_11x", "k0_BackupRollers_11x12", "Magnetic stators vs backup rollers"),
        ("k0_RadialStruts_11x24", "k0_CryoCoolantHeaders_12x", "Bearing struts vs 12 clocked coolant headers"),
        ("k0_BearingPads_11x", "k0_CryoCoolantHeaders_12x", "Bearing pads vs 12 coolant headers"),
        ("k0_ThermalShroud250K", "k0_CryoCoolantHeaders_12x", "250 K shroud vs 12 coolant headers"),
        ("k0_ThermalShroud250K", "k0_BearingPads_11x", "250 K shroud vs bearing pads"),
        ("k0_ThermalShroud250K", "k0_AerogelInsulation_0p5m", "250 K shroud vs segmented aerogel"),
        ("k0_BearingPads_11x", "k0_AerogelInsulation_0p5m", "Bearing pads vs segmented 0.5 m aerogel"),
        ("k0_BearingPads_11x", "k0_CastSpoilLiner", "Bearing pads vs cast spoil liner"),
        ("k0_AerogelInsulation_0p5m", "k0_CastSpoilLiner", "Aerogel blanket vs cast spoil liner"),
        ("k0_HabitableFloorDeck_112m", "k0_PressureBarrel_G3_90mm", "112 m floor deck vs 118 m G3 hull"),
        ("k0_BearingStationFrames_11x", "k0_NearEndcap_G3_400mm", "Bearing station 0 frame vs near G3_400 endcap"),
        ("k0_MagneticRotors_11x", "k0_NearEndcap_G3_400mm", "Bearing station 0 rotor vs near G3_400 endcap"),
        ("k0_LiftShafts_4x", "k0_NearEndcap_G3_400mm", "4 radial lift shafts vs near G3_400 endcap"),
        ("k0_LiftShafts_4x", "k0_R84_OffsetBearingBridges_NearFar", "Lift shafts vs R84 offset bridges"),
        ("Harbour_HollowLiner_And_Dome", "HarbourSpokes_DogLeg_8x", "Harbour cast liner/dome vs 8 spokes"),
        ("Harbour_HollowLiner_And_Dome", "Harbour_Berths_Shrines_And_Rails", "Harbour membrane vs berths/shrines/rails"),
        ("Harbour_HollowLiner_And_Dome", "F15_DoorRetractionPockets", "Harbour wall vs F15 lateral pockets"),
        ("Harbour_Vectran_Membrane_24mm", "Harbour_HollowLiner_And_Dome", "24 mm Vectran pressure bladder vs cast-spoil wall"),
        ("Harbour_Vectran_Membrane_24mm", "F15_OuterLockGate_Y2_6", "24 mm Vectran pressure bladder vs F15 arched outer lock gate"),
        ("Harbour_Vectran_Membrane_24mm", "Harbour_Berths_Shrines_And_Rails", "24 mm Vectran pressure bladder vs berths/shrines/rails"),
        ("F15_InnerIceShieldDoor_10m_Y390", "Harbour_HollowLiner_And_Dome", "F15 inner ice door vs Harbour wall"),
        ("F15_OuterLockGate_Y2_6", "Harbour_HollowLiner_And_Dome", "Outer lock gate vs Harbour wall"),
        ("HubHalls_NearAndFar_16x", "HarbourSpokes_DogLeg_8x", "Hub halls vs 8 dog-leg spokes"),
        ("HubHalls_NearAndFar_16x", "RingTunnels_NearFar_And_Galleries", "Hub halls vs ring tunnels/galleries"),
        ("HubHalls_NearAndFar_16x", "HubHall_DockingPorts_24x", "Hub halls vs 24 docking port rings"),
        ("HubDocks_8x", "HubHalls_NearAndFar_16x", "Airless docks vs near hub halls"),
        ("HarbourSpokes_DogLeg_8x", "F27_DogLegRadiationBaffles_16x", "Dog-leg spokes vs hollow F27 baffles"),
        ("Drums_k1_to_k7_HollowLiners", "Harbour_HollowLiner_And_Dome", "k1..k7 liners vs Harbour wall"),
        ("Drums_k1_to_k7_HollowLiners", "k0_CastSpoilLiner", "k1..k7 liners vs k0 liner"),
        ("Drums_k1_to_k7_HollowLiners", "F15_DoorRetractionPockets", "k2/k6 liners vs F15 door pockets"),
        ("Drums_k1_to_k7_G3_HullsAndTRings", "Drums_k1_to_k7_BearingStations", "k1..k7 G3 hulls/rings vs bearing stations"),
        ("Farms_k2_k6_FourTierCropDecks", "Farms_k2_k6_SpiderTrusses_And_700MWMains", "Farm 4-tier decks vs spider trusses & mains"),
        ("Farms_k2_k6_FourTierCropDecks", "Drums_k1_to_k7_G3_HullsAndTRings", "Farm 4-tier decks vs G3 hulls"),
        ("F26_AirStorageFarm_100Spheres", "Drums_k1_to_k7_HollowLiners", "F26 air tank farm vs drum caverns"),
        ("F26_AirStorageFarm_100Spheres", "YardBay_1_HollowTwinVault", "F26 air tank farm vs shipyard Bay 1"),
        ("F26_AirStorageFarm_100Spheres", "F26_ManifoldHeaders", "F26 air spheres vs manifold headers"),
        ("F26_AirStorageFarm_100Spheres", "F26_CompressorHall", "F26 air spheres vs compressor hall"),
        ("YardAccessLine_Y520_Z1840", "YardBay_2_HollowTwinVault", "Yard access header vs Yard Bay 2 twin vault"),
        ("YardAccessLine_Y520_Z1840", "F26_CompressorHall", "Yard access line vs F26 compressor hall"),
        ("k0_NearEndcap_G3_400mm", "k0_KnuckleStiffeningRings_4x", "Endcap G3_400 vs 4 external knuckle rings"),
        ("Drums_k3_k5_ShroudedFinRadiators", "Drums_k1_to_k7_HollowLiners", "k3/k5 r<119.5m fin radiators vs liners"),
        ("Tier10_FusionCavern_3GW_Liner", "Drums_k1_to_k7_HollowLiners", "Tier 10 3 GW fusion cavern vs drum ring"),
        ("Tier10_Fusion35kV_Busway", "Drums_k1_to_k7_HollowLiners", "Fusion 35 kV busway vs drum ring"),
        ("Tier10_F20_RefugeCores_80x", "Drums_k1_to_k7_G3_HullsAndTRings", "80x F20 refuge cores vs G3 hulls"),
        ("Tier10_F20_RefugeCores_80x", "k0_PressureBarrel_G3_90mm", "k0 F20 refuge cores vs G3 hull"),
        ("Tier10_F20_RefugeCores_80x", "k0_HabitableFloorDeck_112m", "k0 F20 refuge cores vs 112 m floor deck"),
        ("k0_J1_Guard_G_Y562", "k0_J1_Guard_R_Y568", "Dual G & R guards 6.0 m spacing"),
        ("k0_J1_Guard_R_Y568", "k0_J1_RetractablePilot_Y571_578", "J1 pilot 3.50 m clear aft of R guard"),
        ("k0_J1_RetractablePilot_Y571_578", "k0_NearAxisCrossing_7p2m", "J1 pilot inside 7.2 m bore"),
    ]

    f13_pairs = [
        ("k0_2Stage_LabyrinthSeal_9Teeth", "k0_Neck_16m_Cylinder_Flanged", "9-fin labyrinth vs 16 m flanged neck"),
        ("k0_2Stage_LabyrinthSeal_9Teeth", "k0_ScavengePlenums_1kPa_100Pa_10Pa", "Labyrinth fins/stator vs scavenge plenums"),
        ("k0_2Stage_LabyrinthSeal_9Teeth", "k0_BellowsCarrier_24Conv_3p84m", "Labyrinth seal vs 24-conv 3.84 m bellows"),
        ("k0_BellowsCarrier_24Conv_3p84m", "k0_Neck_16m_Cylinder_Flanged", "24-conv 3.84 m bellows vs 16 m neck & flange"),
        ("k0_VacuumExtractionNozzles_8x", "k0_OffsetCollarHousing", "8 vacuum nozzles vs offset collar housing"),
        ("k0_2Stage_LabyrinthSeal_9Teeth", "k0_NearHubHall_Flange", "Labyrinth seal vs near hub hall"),
        ("k0_R84_UtilitySleeves_16x", "k0_R84_ReactionSpokes_12x", "R84 16 utility sleeves vs 12 re-clocked spokes"),
        ("k0_R84_UtilitySleeves_16x", "k0_R84_TransferChambers_3x", "Utility sleeves vs 3 transfer chambers"),
        ("k0_R84_RibbedOffsetBridge_Y601_610", "k0_HubRoom_28m", "Ribbed R84 offset bridge vs hub room"),
        ("k0_R84_RibbedOffsetBridge_Y601_610", "k0_LiftShafts_4x", "Ribbed R84 offset bridge vs 4 lift shafts"),
        ("k0_R84_RibbedOffsetBridge_Y601_610", "k0_R84_TransferChambers_3x", "Ribbed R84 offset bridge vs transfer chambers"),
        ("k0_OffsetCollarHousing", "k0_2Stage_LabyrinthSeal_9Teeth", "Static jacket housing vs seal cartridge"),
        ("k0_SlipRings_35kV_4x_And_Brushes", "k0_OffsetCollarHousing", "35 kV slip rings & brushes vs collar housing"),
        ("k0_SlipRings_35kV_4x_And_Brushes", "k0_NearHubHall_Flange", "35 kV slip rings & brushes vs near hub hall flange"),
        ("k0_NearEndcap_G3_400_Cutaway", "k0_KnuckleStiffeningRings_4x", "Near G3_400 endcap vs 4 knuckle rings"),
        ("k0_J1_Guard_G_Y562", "k0_NearAxisCrossing_7p2m", "J1 Guard G vs 7.2 m crossing bore"),
        ("k0_J1_Guard_R_Y568", "k0_NearAxisCrossing_7p2m", "J1 Guard R vs 7.2 m crossing bore"),
        ("k0_J1_RetractablePilot_Y571_578", "k0_J1_Guard_R_Y568", "J1 retractable pilot 3.50 m clear of R guard"),
        ("k0_J1_RetractablePilot_Y571_578", "k0_NearAxisCrossing_7p2m", "J1 retractable pilot inside 7.2 m bore"),
    ]

    t10_keys = sorted(s_t10.keys())
    t10_pairs = [
        (t10_keys[i], t10_keys[j], f"Tier 10 pairwise {t10_keys[i]} vs {t10_keys[j]}")
        for i in range(len(t10_keys))
        for j in range(i + 1, len(t10_keys))
    ]
    t11_keys = sorted(s_t11.keys())
    t11_pairs = [
        (t11_keys[i], t11_keys[j], f"Tier 11 pairwise {t11_keys[i]} vs {t11_keys[j]}")
        for i in range(len(t11_keys))
        for j in range(i + 1, len(t11_keys))
    ]

    bmp_pairs = [
        ("BMP1_G3_Skin_90mm", "BMP1_TRingFrame_Y840", "BMP-1 90 mm skin vs T-ring frame Y=840"),
        ("BMP1_BearingFrame_Y820", "BMP1_Rotor_48Poles", "BMP-1 bearing frame vs 48 rotor pole shoes"),
        ("BMP1_Rotor_48Poles", "BMP1_Stator_48Coils", "BMP-1 0.20 m air gap: 48 rotor poles vs 48 stator coils"),
        ("BMP1_Stator_48Coils", "BMP1_DualWheelBogies_12x", "BMP-1 48 stator coils vs 12 dual-wheel bogies"),
        ("BMP1_Stator_48Coils", "BMP1_Struts_24x_Clevis", "BMP-1 stator coils vs 24 clevis struts"),
        ("BMP1_Struts_24x_Clevis", "BMP1_CryoHeaders_12x", "BMP-1 clevis struts vs 12 clocked cryo headers"),
        ("BMP1_BearingPad_Y820", "BMP1_Shroud250K_Bay", "BMP-1 pad vs 250 K shroud panels"),
        ("BMP1_BearingPad_Y820", "BMP1_Aerogel_Bay", "BMP-1 pad vs segmented aerogel"),
    ]

    hy_pairs = [
        ("Harbour_HollowLiner_Cutaway", "F15_OuterLockGates_Y2_6", "Harbour cutaway vs sliding outer lock gates"),
        ("Harbour_Vectran_Membrane_24mm_Cutaway", "Harbour_HollowLiner_Cutaway", "24 mm Vectran cutaway bladder vs Harbour cast wall"),
        ("Harbour_Vectran_Membrane_24mm_Cutaway", "F15_OuterLockGates_Y2_6", "24 mm Vectran cutaway bladder vs F15 outer lock gate"),
        ("Harbour_HollowLiner_Cutaway", "F15_InnerIceShieldDoor_10m_Y390", "Harbour cutaway vs 10 m ice shield door"),
        ("Harbour_ExternalHoopRibs", "Harbour_HollowLiner_Cutaway", "Harbour hoop ribs vs liner wall"),
        ("F26_AirSpheres_100x", "F26_SupportSkirts_100x", "F26 spheres vs support skirts"),
        ("F26_SupportSkirts_100x", "F26_ManifoldHeaders", "F26 support skirts vs manifold headers"),
    ]

    fm_pairs = [
        ("k2_FourTierCropDecks_112_82m", "k2_SpiderTrusses_12x10", "k2 4-tier crop decks vs segmented spider trusses"),
        ("k2_FourTierCropDecks_112_82m", "k2_DualCoolingMains_700MW", "k2 4-tier crop decks vs dual 700 MW mains"),
        ("k2_SpiderTrusses_12x10", "k2_DualCoolingMains_700MW", "k2 spider trusses vs dual 700 MW mains"),
    ]

    all_res, all_fail = [], []
    for shapes, lbl, pairs in (
        (s_whole, "bagong-daungan-2026-12-17", whole_pairs),
        (s_f13, "bagong-f13-hub-seal-detail-2026-12-17", f13_pairs),
        (s_bmp, "bagong-bearing-station-detail-2026-12-17", bmp_pairs),
        (s_hy, "bagong-harbour-and-shipyards-detail-2026-12-17", hy_pairs),
        (s_fm, "bagong-farm-drum-detail-2026-12-17", fm_pairs),
        (s_t10, "bagong-power-and-refuge-cavern-2026-12-17", t10_pairs),
        (s_t11, "bagong-street-to-rock-townhouse-1to1-2026-12-17", t11_pairs),
    ):
        r, f = check_pairs(shapes, lbl, pairs)
        all_res.extend(r)
        all_fail.extend(f)

    report = {
        "total_pairs_checked": len(all_res),
        "clash_count": len(all_fail),
        "tolerance_m3": VOL_TOL_MM3 / 1.0e9,
        "status": "PASS" if (not all_fail and len(all_res) >= 150) else "FAIL",
        "results": all_res,
    }
    (HERE / "clash-audit-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for d in (doc_whole, doc_f13, doc_bmp, doc_hy, doc_fm, doc_t10, doc_t11):
        App.closeDocument(d.Name)

    if all_fail or len(all_res) < 150:
        print(f"FAIL: {len(all_fail)} OCCT boolean clashes across {len(all_res)} pairs:")
        for f in all_fail:
            print(f"  - {f['document']}: {f['pair']} = {f['overlap_volume_m3']} m^3 ({f['description']})")
        return 1

    print(f"PASS: 0 unintended OCCT boolean clashes across {len(all_res)} checked pairs (7 assemblies).")
    return 0


if __name__ in ("__main__", "audit_cad_clashes"):
    sys.exit(main())
