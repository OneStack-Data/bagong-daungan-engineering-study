"""Bagong Daungan 6-Tier Parametric FreeCAD & OpenCASCADE Master Orchestrator (2026-12-16).

Builds and exports 6 synchronized `.FCStd` + `.step` engineering assemblies into `./out/`:
  1. `bagong-daungan-2026-12-16.{FCStd,step}`                 - Full whole-base master assembly (all 8 populated drums)
  2. `bagong-k0-drum-detail-2026-12-16.{FCStd,step}`         - k0 Harbour drum cutaway (T-frames, shroud, cellar, lifts)
  3. `bagong-f13-hub-seal-detail-2026-12-16.{FCStd,step}`    - F13 rotating hub, 9-fin labyrinth, 8-conv bellows, R84 box bridge
  4. `bagong-bearing-station-detail-2026-12-16.{FCStd,step}` - BMP-1 48 rotor poles, 48 stator coils, 12 dual bogies, clevis struts
  5. `bagong-harbour-and-shipyards-detail-2026-12-16.{FCStd,step}` - Harbour lock/F15 pockets/berths, Yards tie wall, F26 100-sphere farm
  6. `bagong-farm-drum-detail-2026-12-16.{FCStd,step}`       - k2 Farm North 4-tier crop decks, 12 spider trusses, dual 700 MW mains
  + `k0-endcap-seal-subassembly.step`

Note: `import FreeCAD as App` and `import Part` precede stdlib imports.
"""

import FreeCAD as App
import Part
import math
import pathlib

from cad_builders.assemblies_detail import (
    C_AMBER,
    C_CANON,
    C_COPPER,
    C_ENDCAP,
    C_FARM,
    C_HARB,
    C_HOT,
    C_LINER,
    C_PAD,
    C_PLENUM,
    C_PROP,
    C_RAD,
    C_ROTOR,
    C_SEAL,
    C_STATOR,
    C_STRUCT,
    build_detail_documents,
    compute_pad_gap_intervals,
    make_bearing_station_template,
    make_f13_hub_detail_dict,
    make_f26_tank_farm_dict,
    make_farm_internals_dict,
    make_g3_profile,
    make_harbour_complex_dict,
    mat_density,
)
from cad_builders.closure_upgrades_v4 import (
    make_k3_k5_shrouded_fins,
    make_tier10_fusion_and_refuges,
)
from cad_builders.primitives import (
    MM,
    checked_compound,
    load_manifest,
    make_annular_cylinder,
    make_t_ring_frame,
    make_tube_polyline,
    make_twin_vault_yard_detailed,
    register_part,
)


def _translated_copy(shape, dx_m: float, dz_m: float):
    s = shape.copy()
    s.translate(App.Vector(dx_m * MM, 0.0, dz_m * MM))
    return s


def build_all_documents(out_dir: pathlib.Path) -> dict:
    manifest = load_manifest()
    out_dir.mkdir(parents=True, exist_ok=True)

    slots = manifest["coordinate_frame"]["drum_slots"]
    k0_axis = tuple(slots[0]["xz_m"])
    barrel = manifest["backed_fea"]["barrel"]
    b_y0, b_y1 = barrel["depth_interval_m"]
    liner = manifest["backed_fea"]["cavern_liner_and_bearing_pads"]
    l_y0, l_y1 = liner["cavern_depth_interval_m"]
    g3_hull = manifest["backed_fea_candidates"]["g3_ring_stiffened_hull"]
    g3_cap = manifest["backed_fea_candidates"]["g3_400_buckling_safe_endcap"]
    street = manifest["settled_canon"]["drum_interior_street"]
    halls = manifest["settled_canon"]["hub_docks_and_halls"]
    seal_meta = manifest["backed_solver"]["rotary_hub_seal_cartridge"]
    br_meta = manifest["backed_fea_candidates"]["r84_offset_bearing_return_bridge"]
    yards = manifest["backed_fea"]["twin_vault_yards"]
    tanks_meta = manifest["backed_fea_candidates"]["f26_compressed_air_tank_farm"]
    harb_meta = manifest["backed_fea"]["harbour_membrane"]
    hb_meta = manifest["settled_canon"]["harbour_berths_and_shrines"]
    rad_meta = manifest["settled_canon"]["radiators"]
    bm_meta = manifest["settled_canon"]["asteroid_body_bm36"]
    f27_meta = manifest["backed_solver"]["f27_spoke_dogleg_shielding"]
    ice_in = manifest["closed_engineered"]["ice_shield_door_inner"]

    g3_skin_t = g3_hull["skin_thickness_m"]
    prof_pts = make_g3_profile(manifest)
    bearing_ys = [liner["bearing_first_y_m"] + i * liner["bearing_station_pitch_m"] for i in range(liner["bearing_station_count"])]
    aero_intervals = compute_pad_gap_intervals(l_y0, l_y1, bearing_ys, liner["pad_axial_width_m"])

    # =========================================================================
    # BUILD ORIGIN-CENTERED CANONICAL DRUM TEMPLATES ONCE (for rapid instancing)
    # =========================================================================
    origin = (0.0, 0.0)
    tpl_liner = make_annular_cylinder(liner["liner_inner_radius_m"], liner["liner_outer_radius_m"], l_y0, l_y1, origin)
    tpl_aero = checked_compound([make_annular_cylinder(liner["aerogel_insulation_r_m"][0], liner["aerogel_insulation_r_m"][1], ay0, ay1, origin) for ay0, ay1 in aero_intervals], "tpl_aero")
    tpl_shroud = checked_compound([make_annular_cylinder(liner["shroud_panel_r_m"][0], liner["shroud_panel_r_m"][1], ay0, ay1, origin) for ay0, ay1 in aero_intervals], "tpl_shroud")
    tpl_cool = checked_compound(
        [
            Part.makeCylinder(
                liner["coolant_header_radius_m"] * MM,
                (l_y1 - l_y0) * MM,
                App.Vector((liner["coolant_header_orbit_r_m"] * math.cos(math.radians(liner["coolant_header_clock_offset_deg"] + 30.0 * k))) * MM, l_y0 * MM, (liner["coolant_header_orbit_r_m"] * math.sin(math.radians(liner["coolant_header_clock_offset_deg"] + 30.0 * k))) * MM),
                App.Vector(0, 1, 0),
            )
            for k in range(liner["coolant_header_count"])
        ],
        "tpl_cool",
    )

    tpl_pads, tpl_bfs, tpl_rots, tpl_stas, tpl_strs, tpl_rls = [], [], [], [], [], []
    for idx, yb in enumerate(bearing_ys):
        pad, bf, rot, sta, sts, rls = make_bearing_station_template(liner, yb, idx, origin, g3_skin_t, 118.45, detailed=False)
        tpl_pads.append(pad); tpl_bfs.append(bf); tpl_rots.append(rot); tpl_stas.append(sta)
        tpl_strs.extend(sts); tpl_rls.extend(rls)
    tpl_pads_c = checked_compound(tpl_pads, "tpl_pads")
    tpl_bfs_c = checked_compound(tpl_bfs, "tpl_bfs")
    tpl_rots_c = checked_compound(tpl_rots, "tpl_rots")
    tpl_stas_c = checked_compound(tpl_stas, "tpl_stas")
    tpl_strs_c = checked_compound(tpl_strs, "tpl_strs")
    tpl_rls_c = checked_compound(tpl_rls, "tpl_rls")

    tpl_barrel = make_annular_cylinder(barrel["inner_radius_m"], barrel["inner_radius_m"] + g3_skin_t, b_y0, b_y1, origin)
    rf_r0 = barrel["inner_radius_m"] + g3_skin_t
    rf_proto = make_t_ring_frame(rf_r0, 0.0, g3_hull["ring_frame_width_m"], g3_hull["ring_frame_radial_height_m"], g3_hull["t_frame_flange_width_m"], g3_hull["t_frame_flange_thick_m"], origin)
    tpl_rings = []
    for y_rf in range(640, 2601, 20):
        if any(abs(y_rf - yb) < 1.5 for yb in bearing_ys):
            continue
        s = rf_proto.copy()
        s.translate(App.Vector(0.0, y_rf * MM, 0.0))
        tpl_rings.append(s)
    tpl_rings_c = checked_compound(tpl_rings, "tpl_rings")

    tpl_hub = make_f13_hub_detail_dict(origin, prof_pts, manifest, detailed=False)
    tpl_endcaps = tpl_hub["near_cap"].fuse(tpl_hub["near_neck"]).fuse(tpl_hub["far_cap"]).fuse(tpl_hub["far_neck"])
    tpl_bridges = tpl_hub["bridge_near"].fuse(tpl_hub["bridge_far"])
    tpl_city_deck = make_annular_cylinder(111.5, street["floor_radius_m"], b_y0, b_y1, origin)
    tpl_farm_dict = make_farm_internals_dict(origin, manifest)

    # =========================================================================
    # DOCUMENT 1: WHOLE-BASE MASTER ASSEMBLY (ALL 8 POPULATED DRUMS)
    # =========================================================================
    doc_whole = App.newDocument("bagong-daungan-2026-12-17")
    gw_struct = doc_whole.addObject("App::DocumentObjectGroup", "01_Backed_Structure")
    gw_cand = doc_whole.addObject("App::DocumentObjectGroup", "02_Backed_FEA_Candidates")
    gw_seal = doc_whole.addObject("App::DocumentObjectGroup", "03_Backed_Seal_And_Shielding")
    gw_canon = doc_whole.addObject("App::DocumentObjectGroup", "04_Settled_Canon_Envelopes")
    gw_prop = doc_whole.addObject("App::DocumentObjectGroup", "05_Closed_Engineered_Mechanisms")
    gw_ext = doc_whole.addObject("App::DocumentObjectGroup", "06_Asteroid_And_External_Arrays")
    gw_t10 = doc_whole.addObject("App::DocumentObjectGroup", "07_Tier10_Fusion_And_Refuge")

    # Populate k0 explicitly (for dedicated clash audit & fine inspection) + k1..k7 across all 8 slots!
    k1_7_liners, k1_7_aerogels, k1_7_shrouds = [], [], []
    k1_7_pads, k1_7_bfs, k1_7_rots, k1_7_stas = [], [], [], []
    k1_7_hulls, k1_7_rings, k1_7_caps, k1_7_seals, k1_7_bridges, k1_7_city_decks = [], [], [], [], [], []
    farm_decks, farm_trusses, farm_cools = [], [], []

    for idx, sl in enumerate(slots):
        dx, dz = sl["xz_m"]
        if idx == 0:
            register_part(doc_whole, gw_struct, "k0_CastSpoilLiner", _translated_copy(tpl_liner, dx, dz), liner["evidence_status"], liner["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 70)
            register_part(doc_whole, gw_struct, "k0_AerogelInsulation_0p5m", _translated_copy(tpl_aero, dx, dz), liner["evidence_status"], liner["source_ref"], "aerogel_cryo", mat_density(manifest, "aerogel_cryo"), C_CANON, 75)
            register_part(doc_whole, gw_struct, "k0_ThermalShroud250K", _translated_copy(tpl_shroud, dx, dz), liner["evidence_status"], liner["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_PLENUM, 75)
            register_part(doc_whole, gw_struct, "k0_CryoCoolantHeaders_12x", _translated_copy(tpl_cool, dx, dz), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM)
            register_part(doc_whole, gw_struct, "k0_BearingPads_11x", _translated_copy(tpl_pads_c, dx, dz), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PAD)
            register_part(doc_whole, gw_cand, "k0_BearingStationFrames_11x", _translated_copy(tpl_bfs_c, dx, dz), g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
            register_part(doc_whole, gw_struct, "k0_MagneticRotors_11x", _translated_copy(tpl_rots_c, dx, dz), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
            register_part(doc_whole, gw_struct, "k0_MagneticStators_11x", _translated_copy(tpl_stas_c, dx, dz), liner["evidence_status"], liner["source_ref"], "copper_alloy", mat_density(manifest, "copper_alloy"), C_STATOR)
            register_part(doc_whole, gw_struct, "k0_RadialStruts_11x24", _translated_copy(tpl_strs_c, dx, dz), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PAD)
            register_part(doc_whole, gw_struct, "k0_BackupRollers_11x12", _translated_copy(tpl_rls_c, dx, dz), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STATOR)
            register_part(doc_whole, gw_cand, "k0_PressureBarrel_G3_90mm", _translated_copy(tpl_barrel, dx, dz), g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
            register_part(doc_whole, gw_cand, "k0_ExternalT_RingFrames_20mPitch", _translated_copy(tpl_rings_c, dx, dz), g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
            register_part(doc_whole, gw_cand, "k0_NearEndcap_G3_400mm", _translated_copy(tpl_hub["near_cap"].fuse(tpl_hub["near_neck"]), dx, dz), g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ENDCAP)
            register_part(doc_whole, gw_cand, "k0_FarEndcap_G3_400mm", _translated_copy(tpl_hub["far_cap"].fuse(tpl_hub["far_neck"]), dx, dz), g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ENDCAP)
            register_part(doc_whole, gw_seal, "k0_LabyrinthSeals_NearFar", _translated_copy(tpl_hub["seal"], dx, dz), seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
            register_part(doc_whole, gw_seal, "k0_ScavengePlenums_1kPa_100Pa_10Pa", _translated_copy(tpl_hub["plenum"], dx, dz), seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM)
            register_part(doc_whole, gw_seal, "k0_BellowsCarriers_NearFar", _translated_copy(tpl_hub["bellows"], dx, dz), seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)
            register_part(doc_whole, gw_cand, "k0_R84_OffsetBearingBridges_NearFar", _translated_copy(tpl_bridges, dx, dz), br_meta["evidence_status"], br_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
            register_part(doc_whole, gw_canon, "k0_HabitableFloorDeck_112m", _translated_copy(tpl_city_deck, dx, dz), street["evidence_status"], street["source_ref"], "composite_deck", mat_density(manifest, "composite_deck"), C_AMBER, 35)
            register_part(doc_whole, gw_canon, "k0_HubRoom_28m", _translated_copy(tpl_hub["hub_room"], dx, dz), halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_CANON)
            register_part(doc_whole, gw_canon, "k0_NearAxisCrossing_7p2m", _translated_copy(tpl_hub["crossing"], dx, dz), halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_CANON)
            register_part(doc_whole, gw_canon, "k0_LiftShafts_4x", _translated_copy(tpl_hub["lifts"], dx, dz), halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)
            register_part(doc_whole, gw_cand, "k0_KnuckleStiffeningRings_4x", _translated_copy(tpl_hub["knuckle_rings"], dx, dz), g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
            register_part(doc_whole, gw_prop, "k0_OffsetCollarHousing", _translated_copy(tpl_hub["collar_keepout"], dx, dz), manifest["closed_engineered"]["offset_bearing_and_collar_keepout"]["evidence_status"], manifest["closed_engineered"]["offset_bearing_and_collar_keepout"]["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT, 40)
            register_part(doc_whole, gw_prop, "k0_SlipRings_35kV_4x", _translated_copy(tpl_hub["slips"], dx, dz), manifest["closed_engineered"]["k0_slip_rings"]["evidence_status"], manifest["closed_engineered"]["k0_slip_rings"]["source_ref"], "copper_alloy", mat_density(manifest, "copper_alloy"), C_COPPER)
            register_part(doc_whole, gw_prop, "k0_R84_UtilitySleeves_16x", _translated_copy(tpl_hub["sleeves"], dx, dz), halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM)
            register_part(doc_whole, gw_prop, "k0_R84_ReactionSpokes_12x", _translated_copy(tpl_hub["spokes"], dx, dz), halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
            register_part(doc_whole, gw_prop, "k0_R84_TransferChambers_3x", _translated_copy(tpl_hub["chambers"], dx, dz), manifest["closed_engineered"]["r84_chamber_annulus"]["evidence_status"], manifest["closed_engineered"]["r84_chamber_annulus"]["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL, 40)
            register_part(doc_whole, gw_prop, "k0_J1_Guard_G_Y562", _translated_copy(tpl_hub["g_guard"], dx, dz), seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
            register_part(doc_whole, gw_prop, "k0_J1_Guard_R_Y568", _translated_copy(tpl_hub["r_guard"], dx, dz), seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
            register_part(doc_whole, gw_prop, "k0_J1_RetractablePilot_Y571_578", _translated_copy(tpl_hub["pilot"], dx, dz), seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)
        else:
            k1_7_liners.append(_translated_copy(tpl_liner, dx, dz))
            k1_7_aerogels.append(_translated_copy(tpl_aero, dx, dz))
            k1_7_shrouds.append(_translated_copy(tpl_shroud, dx, dz))
            k1_7_pads.append(_translated_copy(tpl_pads_c, dx, dz))
            k1_7_bfs.append(_translated_copy(tpl_bfs_c, dx, dz))
            k1_7_rots.append(_translated_copy(tpl_rots_c, dx, dz))
            k1_7_stas.append(_translated_copy(tpl_stas_c, dx, dz))
            k1_7_hulls.append(_translated_copy(tpl_barrel, dx, dz))
            k1_7_rings.append(_translated_copy(tpl_rings_c, dx, dz))
            k1_7_caps.append(_translated_copy(tpl_endcaps, dx, dz))
            k1_7_seals.append(_translated_copy(tpl_hub["seal"], dx, dz))
            k1_7_bridges.append(_translated_copy(tpl_bridges, dx, dz))
            if sl["kind"] == "farm":
                farm_decks.append(_translated_copy(tpl_farm_dict["decks"], dx, dz))
                farm_trusses.append(_translated_copy(tpl_farm_dict["trusses"], dx, dz))
                farm_cools.append(_translated_copy(tpl_farm_dict["cooling_mains"], dx, dz))
            else:
                k1_7_city_decks.append(_translated_copy(tpl_city_deck, dx, dz))

    register_part(doc_whole, gw_struct, "Drums_k1_to_k7_HollowLiners", checked_compound(k1_7_liners, "k1_7_l"), liner["evidence_status"], liner["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 75)
    register_part(doc_whole, gw_struct, "Drums_k1_to_k7_AerogelAndShroud", checked_compound(k1_7_aerogels + k1_7_shrouds, "k1_7_as"), liner["evidence_status"], liner["source_ref"], "aerogel_cryo", mat_density(manifest, "aerogel_cryo"), C_CANON, 80)
    register_part(doc_whole, gw_struct, "Drums_k1_to_k7_BearingStations", checked_compound(k1_7_pads + k1_7_bfs + k1_7_rots + k1_7_stas, "k1_7_br"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
    register_part(doc_whole, gw_cand, "Drums_k1_to_k7_G3_HullsAndTRings", checked_compound(k1_7_hulls + k1_7_rings, "k1_7_h"), g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT, 40)
    register_part(doc_whole, gw_cand, "Drums_k1_to_k7_Endcaps_G3_400", checked_compound(k1_7_caps, "k1_7_c"), g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ENDCAP)
    register_part(doc_whole, gw_seal, "Drums_k1_to_k7_LabyrinthSeals_R84Bridges", checked_compound(k1_7_seals + k1_7_bridges, "k1_7_sb"), seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
    register_part(doc_whole, gw_canon, "Drums_k1_k3_k4_k5_k7_CityDecks", checked_compound(k1_7_city_decks, "k1_7_cd"), street["evidence_status"], street["source_ref"], "composite_deck", mat_density(manifest, "composite_deck"), C_AMBER, 40)
    register_part(doc_whole, gw_canon, "Farms_k2_k6_FourTierCropDecks", checked_compound(farm_decks, "farm_d"), street["evidence_status"], street["source_ref"], "composite_deck", mat_density(manifest, "composite_deck"), C_FARM, 25)
    register_part(doc_whole, gw_canon, "Farms_k2_k6_SpiderTrusses_And_700MWMains", checked_compound(farm_trusses + farm_cools, "farm_tc"), street["evidence_status"], street["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_PLENUM)
    k35_fins = [make_k3_k5_shrouded_fins(tuple(slots[i]["xz_m"])) for i in (3, 5)]
    k35_meta = manifest["closed_engineered"]["k3_k5_shrouded_fin_radiators"]
    register_part(doc_whole, gw_prop, "Drums_k3_k5_ShroudedFinRadiators", checked_compound(k35_fins, "k35_fins"), k35_meta["evidence_status"], k35_meta["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_STATOR)

    # Harbour, Yards, F26 Tank Farm
    harb_w = make_harbour_complex_dict(manifest, cut_deg=360.0)
    register_part(doc_whole, gw_struct, "Harbour_HollowLiner_And_Dome", harb_w["liner_dome"], harb_meta["evidence_status"], harb_meta["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 55)
    register_part(doc_whole, gw_struct, "Harbour_Vectran_Membrane_24mm", harb_w["vectran_membrane"], harb_meta["evidence_status"], harb_meta["source_ref"], "vectran_lcp", mat_density(manifest, "vectran_lcp"), C_HARB, 35)
    register_part(doc_whole, gw_struct, "Harbour_ExternalHoopRibs", harb_w["ribs"], harb_meta["evidence_status"], harb_meta["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER)
    register_part(doc_whole, gw_prop, "F15_OuterLockGate_Y2_6", harb_w["outer_gates"], ice_in["evidence_status"], harb_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PROP, 35)
    register_part(doc_whole, gw_prop, "F15_InnerIceShieldDoor_10m_Y390", harb_w["inner_ice_doors"], ice_in["evidence_status"], ice_in["source_ref"], "ice_shield_core", mat_density(manifest, "ice_shield_core"), C_PROP, 35)
    register_part(doc_whole, gw_prop, "F15_DoorRetractionPockets", harb_w["pockets"], ice_in["evidence_status"], ice_in["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 55)
    register_part(doc_whole, gw_canon, "Harbour_Berths_Shrines_And_Rails", harb_w["internals"], hb_meta["evidence_status"], hb_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)

    vy0, vy1 = yards["bay_depth_interval_m"]
    for idx, (bx, bz) in enumerate(yards["bay_centres_xz_m"]):
        register_part(doc_whole, gw_struct, f"YardBay_{idx + 1}_HollowTwinVault", make_twin_vault_yard_detailed(bx, bz, vy0, vy1, yards["vault_arch_radius_m"], with_ship_skeleton=(idx == 1)), yards["evidence_status"], yards["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_HARB, 45)

    f26_w = make_f26_tank_farm_dict(manifest)
    register_part(doc_whole, gw_cand, "F26_AirStorageFarm_100Spheres", f26_w["spheres"], tanks_meta["evidence_status"], tanks_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM, 20)
    register_part(doc_whole, gw_cand, "F26_SupportSkirts_100x", f26_w["skirts"], tanks_meta["evidence_status"], tanks_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
    register_part(doc_whole, gw_cand, "F26_ManifoldHeaders", f26_w["manifolds"], tanks_meta["evidence_status"], tanks_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)
    register_part(doc_whole, gw_cand, "F26_CompressorHall", f26_w["compressor_hall"], tanks_meta["evidence_status"], tanks_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STATOR, 35)

    # All 8 docks, 16 hub halls, 24 docking ports, ring tunnels, 8 dog-leg spokes + F27 baffles, Yard line
    docks, halls_sol, ports_sol, spokes_sol, baffles_sol, ring_tunnels = [], [], [], [], [], []
    ring_r = manifest["coordinate_frame"]["drum_ring_radius_m"]
    harb_out_r = harb_meta["cast_wall_outer_radius_m"]
    rtun = halls["ring_tunnel_radius_m"]
    gal_r = halls["cooled_service_gallery_radius_m"]
    gal_dy = halls["service_gallery_depth_offset_m"]
    jog = halls["spoke_dogleg_jog_m"]
    r_jog = halls["spoke_dogleg_radius_m"]
    for idx, sl in enumerate(slots):
        ax = tuple(sl["xz_m"])
        ux, uz = ax[0] / ring_r, ax[1] / ring_r
        tx_vec, tz_vec = -uz, ux
        docks.append(make_annular_cylinder(24.2, halls["dock_radius_m"], halls["dock_depth_interval_m"][0], halls["dock_depth_interval_m"][1], ax))
        hy0, hy1 = halls["near_hall_depth_interval_m"]
        fy0, fy1 = halls["far_hall_depth_interval_m"]
        halls_sol.append(make_annular_cylinder(29.0, halls["near_hall_radius_m"], hy0, hy1, ax))
        halls_sol.append(make_annular_cylinder(29.0, halls["far_hall_radius_m"], fy0, fy1, ax))
        for dp_i in range(3):
            da = math.radians(120.0 * dp_i)
            ports_sol.append(make_annular_cylinder(1.8, 2.5, 496.0, 499.9, (ax[0] + 12.0 * math.cos(da), ax[1] + 12.0 * math.sin(da))))

        spoke_end_r = ring_r - 30.0 - rtun - 0.5
        p0 = ((harb_out_r + rtun + 0.5) * ux, 520.0, (harb_out_r + rtun + 0.5) * uz)
        p1 = (r_jog * ux, 520.0, r_jog * uz)
        p2 = (r_jog * ux + jog * tx_vec, 520.0, r_jog * uz + jog * tz_vec)
        p3 = (spoke_end_r * ux + jog * tx_vec, 520.0, spoke_end_r * uz + jog * tz_vec)
        p4 = (spoke_end_r * ux, 520.0, spoke_end_r * uz)
        sp_shape = make_tube_polyline([p0, p1, p2, p3, p4], rtun)
        spokes_sol.append(sp_shape)
        baffles_sol.append(Part.makeSphere((rtun + 3.0) * MM, App.Vector(*(c * MM for c in p1))).cut(sp_shape))
        baffles_sol.append(Part.makeSphere((rtun + 3.0) * MM, App.Vector(*(c * MM for c in p2))).cut(sp_shape))

        ang0 = math.atan2(ax[1], ax[0])
        next_ax = slots[(idx + 1) % 8]["xz_m"]
        ang1 = math.atan2(next_ax[1], next_ax[0])
        d_ang = (ang1 - ang0) % (2.0 * math.pi)
        ang_margin = math.asin(31.5 / ring_r)
        a_s, a_e = ang0 + ang_margin, ang0 + d_ang - ang_margin
        mid_a = 0.5 * (a_s + a_e)
        ring_tunnels.append(make_tube_polyline([(ring_r * math.cos(a), 520.0, ring_r * math.sin(a)) for a in (a_s, mid_a, a_e)], rtun))
        ring_tunnels.append(make_tube_polyline([(ring_r * math.cos(a), 2720.0, ring_r * math.sin(a)) for a in (a_s, mid_a, a_e)], rtun))
        ring_tunnels.append(make_tube_polyline([(ring_r * math.cos(a), 520.0 - gal_dy, ring_r * math.sin(a)) for a in (a_s, mid_a, a_e)], gal_r))

    register_part(doc_whole, gw_canon, "HubDocks_8x", checked_compound(docks, "docks"), halls["evidence_status"], halls["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_CANON, 40)
    register_part(doc_whole, gw_canon, "HubHalls_NearAndFar_16x", checked_compound(halls_sol, "halls"), halls["evidence_status"], halls["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_CANON, 30)
    register_part(doc_whole, gw_canon, "HubHall_DockingPorts_24x", checked_compound(ports_sol, "ports"), halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_CANON)
    register_part(doc_whole, gw_canon, "HarbourSpokes_DogLeg_8x", checked_compound(spokes_sol, "spokes"), halls["evidence_status"], halls["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_AMBER)
    register_part(doc_whole, gw_seal, "F27_DogLegRadiationBaffles_16x", checked_compound(baffles_sol, "baffles"), f27_meta["evidence_status"], f27_meta["source_ref"], "ice_shield_core", mat_density(manifest, "ice_shield_core"), C_SEAL)
    register_part(doc_whole, gw_canon, "RingTunnels_NearFar_And_Galleries", checked_compound(ring_tunnels, "ring_tun"), halls["evidence_status"], halls["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_CANON)

    yg_z = yards["yard_line_gallery_z_m"]
    yard_stem = make_tube_polyline([(0.0, 520.0, -510.2), (0.0, 520.0, -1080.0), (20.0, 520.0, -1080.0), (20.0, 520.0, yg_z), (0.0, 520.0, yg_z)], rtun)
    yard_header = Part.makeCylinder(rtun * MM, 2800.0 * MM, App.Vector(-1400.0 * MM, 520.0 * MM, yg_z * MM), App.Vector(1, 0, 0))
    register_part(doc_whole, gw_canon, "YardAccessLine_Y520_Z1840", yard_stem.fuse(yard_header), yards["evidence_status"], yards["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_AMBER)

    # External Arrays: 5 main cool sectors + 4 dedicated family reserve sectors + 140/200 K cryo + 1000 K plant + BM36 pit collar + 4 comms dishes
    cold_panels = []
    for sec in range(5):
        ang = math.radians(15.0 + sec * 72.0)
        for row in range(3):
            rr = 2850.0 + row * 240.0
            cx, cz = rr * math.cos(ang), rr * math.sin(ang)
            box = Part.makeBox(200.0 * MM, 6.0 * MM, 40.0 * MM, App.Vector(-100.0 * MM, -320.0 * MM, -20.0 * MM))
            box.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), math.degrees(ang))
            box.translate(App.Vector(cx * MM, 0.0, cz * MM))
            cold_panels.append(box)
    fam_rad_panels = []
    for sec in range(4):
        ang = math.radians(45.0 + sec * 90.0)
        rr = 3650.0
        cx, cz = rr * math.cos(ang), rr * math.sin(ang)
        box = Part.makeBox(250.0 * MM, 6.0 * MM, 80.0 * MM, App.Vector(-125.0 * MM, -340.0 * MM, -40.0 * MM))
        box.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), math.degrees(ang))
        box.translate(App.Vector(cx * MM, 0.0, cz * MM))
        fam_rad_panels.append(box)
    hot_panels = [Part.makeBox(100.0 * MM, 5.0 * MM, 70.0 * MM, App.Vector((-1650.0 + hp * 130.0) * MM, -360.0 * MM, 2800.0 * MM)) for hp in range(12)]
    cryo_panels = [Part.makeBox(160.0 * MM, 5.0 * MM, 80.0 * MM, App.Vector((-700.0 + cp * 200.0) * MM, -340.0 * MM, -2900.0 * MM)) for cp in range(8)]
    dishes = []
    for di in range(4):
        da = math.radians(di * 90.0)
        dx_c, dz_c = 2500.0 * math.cos(da), 2500.0 * math.sin(da)
        dishes.append(Part.makeCone(5.0 * MM, 45.0 * MM, 22.0 * MM, App.Vector(dx_c * MM, -160.0 * MM, dz_c * MM), App.Vector(0, -1, 0)))

    register_part(doc_whole, gw_ext, "ExternalCoolVanes_5Sectors", checked_compound(cold_panels, "cold_vanes"), rad_meta["evidence_status"], rad_meta["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_RAD)
    register_part(doc_whole, gw_ext, "FamilyReserveRadiators_4Wings", checked_compound(fam_rad_panels, "fam_rad"), rad_meta["evidence_status"], rad_meta["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_STATOR)
    register_part(doc_whole, gw_ext, "ExternalHotArray_1000K_12x", checked_compound(hot_panels, "hot_array"), rad_meta["evidence_status"], rad_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_HOT)
    register_part(doc_whole, gw_ext, "ExternalCryoFields_140K_200K", checked_compound(cryo_panels, "cryo_fields"), rad_meta["evidence_status"], rad_meta["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_PLENUM)
    register_part(doc_whole, gw_ext, "BM36_HarbourPitCollar_2600m", make_annular_cylinder(bm_meta["pit_floor_r_m"], bm_meta["pit_floor_r_m"] + 40.0, -40.0, 0.0, origin), bm_meta["evidence_status"], bm_meta["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 50)
    register_part(doc_whole, gw_ext, "SurfaceCommsDishes_4x", checked_compound(dishes, "dishes"), bm_meta["evidence_status"], bm_meta["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_CANON)

    t10_stats = make_tier10_fusion_and_refuges(manifest, doc_whole=doc_whole, group_whole=gw_t10, out_dir=out_dir)

    doc_whole.recompute()
    whole_count = len([o for o in doc_whole.Objects if o.isDerivedFrom("Part::Feature")])
    doc_whole.saveAs(str(out_dir / "bagong-daungan-2026-12-17.FCStd"))
    Part.export([o for o in doc_whole.Objects if o.isDerivedFrom("Part::Feature")], str(out_dir / "bagong-daungan-2026-12-17.step"))

    det_stats = build_detail_documents(out_dir, manifest)

    for doc in list(App.listDocuments().values()):
        App.closeDocument(doc.Name)

    return {
        "whole_count": whole_count,
        **t10_stats,
        **det_stats,
    }
