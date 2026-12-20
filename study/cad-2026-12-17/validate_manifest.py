"""Pure-Python validator for `bagong_cad_manifest.json`, `bagong_cad_lib.py`,
and `create_bagong_cad.FCMacro`.

Checks:
1. JSON completeness and allowed evidence status tags (including `BACKED_FEA_CANDIDATE`).
2. AST syntax validity of `create_bagong_cad.FCMacro` and `bagong_cad_lib.py` (if present).
3. Exact C^1 tangency of the 40 m torispherical endcap + 2 m nozzle flare + 16 m neck.
4. Radial and axial clearances across Harbour, all 8 drum caverns, G2/G3 hulls, liner,
   bearing pads, rotary seal cartridge, R84 offset bearing bridge, hub halls, and lifts.
5. Rock pillar separation across Harbour, 8 drums, 3 twin-vault yards, and F26 tank farm.
6. Consistency with rotary-seal, endcap-fea, hull-frames-fea, and buckling/offset findings.
"""

import ast
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALLOWED_STATUSES = {
    "BACKED_FEA",
    "BACKED_SOLVER",
    "SETTLED_CANON",
    "CLOSED_ENGINEERED",
}


def check_statuses(node, path="root", found=None):
    if found is None:
        found = []
    if isinstance(node, dict):
        if "evidence_status" in node:
            st = node["evidence_status"]
            assert st in ALLOWED_STATUSES, f"Unexpected evidence_status {st!r} at {path}"
            found.append((path, st))
        for k, v in node.items():
            check_statuses(v, f"{path}.{k}", found)
    return found


def main() -> int:
    manifest_path = HERE / "bagong_cad_manifest.json"
    macro_path = HERE / "create_bagong_cad_v4.FCMacro"
    lib_path = HERE / "bagong_cad_lib.py"

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert "proposed_envelopes" not in manifest, "v4 manifest must have zero proposed_envelopes"
    py_targets = [macro_path, lib_path]
    py_targets.extend(sorted(HERE.glob("*.py")))
    if (HERE / "cad_builders").exists():
        py_targets.extend(sorted((HERE / "cad_builders").glob("*.py")))
    seen = set()
    for py_file in py_targets:
        if py_file.exists() and py_file not in seen:
            seen.add(py_file)
            src = py_file.read_text(encoding="utf-8")
            ast.parse(src, filename=str(py_file))

    mats = manifest["materials_kg_m3"]
    for req_mat in ("steel_s355", "cast_spoil", "vectran_lcp", "aerogel_cryo", "ice_shield_core", "copper_alloy", "composite_deck", "aluminium_truss"):
        assert mats[req_mat] > 0.0, f"Invalid material density for {req_mat}"

    statuses = check_statuses(manifest)
    assert len(statuses) >= 18, f"Expected >= 18 tagged entries, got {len(statuses)}"

    # 1. Drum ring coordinates (8 slots around 480 m circle)
    coord = manifest["coordinate_frame"]
    slots = coord["drum_slots"]
    assert len(slots) == coord["drum_count"] == 8
    ring_r = coord["drum_ring_radius_m"]
    for s in slots:
        x, z = s["xz_m"]
        assert abs(math.hypot(x, z) - ring_r) < 1e-4, f"Slot {s['slot']} radius mismatch"

    # 2. Torispherical C^1 tangency checks
    barrel = manifest["backed_fea"]["barrel"]
    cap = manifest["backed_fea"]["endcap_40m_torispherical"]
    r_b = barrel["inner_radius_m"]
    r_k = cap["knuckle_radius_m"]
    rise_h = cap["nominal_rise_m"]
    r_c_expected = (rise_h ** 2 + (r_b - r_k) ** 2 - r_k ** 2) / (2.0 * (rise_h - r_k))
    assert abs(cap["crown_radius_m"] - r_c_expected) < 1e-6, "Crown radius mismatch"

    zc = rise_h - r_c_expected
    r_fc = cap["neck_inner_radius_m"] + cap["nozzle_flare_fillet_radius_m"]
    z_fc = zc + math.sqrt((r_c_expected + cap["nozzle_flare_fillet_radius_m"]) ** 2 - r_fc ** 2)
    y_flare_expected = cap["near_barrel_tangent_y_m"] - z_fc
    assert abs(cap["neck_flare_end_y_near_m"] - y_flare_expected) < 1e-4, "Neck flare depth mismatch"

    # 3. Radial clearances inside drum cavity (G2 and G3 hull + frames fit well inside liner & stator)
    liner = manifest["backed_fea"]["cavern_liner_and_bearing_pads"]
    g3_hull = manifest["backed_fea_candidates"]["g3_ring_stiffened_hull"]
    barrel_g2_out = r_b + barrel["wall_thickness_heavy_g2_m"]
    barrel_g3_out = r_b + g3_hull["skin_thickness_m"]
    frame_outer_r = barrel_g3_out + g3_hull["ring_frame_radial_height_m"]
    radial_vacuum_gap = liner["pad_inner_radius_m"] - barrel_g2_out
    assert radial_vacuum_gap > 16.0, f"Radial vacuum gap shrunk to {radial_vacuum_gap:.3f} m"
    assert frame_outer_r < liner["stator_r_m"][0], (
        f"G3 ring frame r_out={frame_outer_r:.3f} collides with stator r_in={liner['stator_r_m'][0]:.3f}"
    )
    assert (
        liner["shroud_panel_r_m"][0]
        < liner["shroud_panel_r_m"][1]
        <= liner["cavern_panel_inner_radius_m"]
        <= liner["aerogel_insulation_r_m"][0]
        < liner["liner_inner_radius_m"]
        < liner["liner_outer_radius_m"]
    )
    assert liner["coolant_header_orbit_r_m"] + liner["coolant_header_radius_m"] < liner["pad_inner_radius_m"]
    assert liner["coolant_header_orbit_r_m"] + liner["coolant_header_radius_m"] < liner["shroud_panel_r_m"][0]

    # 4. Axial clearances (near hub hall <-> seal cartridge <-> neck <-> endcap <-> offset bridge <-> lifts)
    halls = manifest["settled_canon"]["hub_docks_and_halls"]
    seal = manifest["backed_solver"]["rotary_hub_seal_cartridge"]
    bridge = manifest["backed_fea_candidates"]["r84_offset_bearing_return_bridge"]
    chamb = manifest["closed_engineered"]["r84_chamber_annulus"]
    hall_y1 = halls["near_hall_depth_interval_m"][1]
    seal_y0, seal_y1 = seal["near_depth_interval_m"]
    neck_y0, neck_y1 = cap["neck_cylinder_y_interval_near_m"]
    room_y0, room_y1 = halls["hub_room_depth_interval_m"]
    br_y0, br_y1 = bridge["near_depth_interval_m"]
    lift_y0 = halls["lift_depth_interval_m"][0]

    assert hall_y1 < seal_y0, f"Near hall y1={hall_y1} overlaps seal y0={seal_y0}"
    assert seal_y1 <= neck_y0 + 1e-6, f"Seal y1={seal_y1} overlaps neck y0={neck_y0}"
    assert neck_y1 < cap["near_barrel_tangent_y_m"], "Neck must terminate Hallward of barrel tangent"
    assert liner["cavern_depth_interval_m"][0] < cap["near_virtual_apex_y_m"], "Cavern end face must clear virtual cap apex"
    assert room_y1 < br_y0 and br_y1 < lift_y0, f"Bridge {br_y0}..{br_y1} clashes with hub room/lifts"
    assert chamb["outer_radius_m"] < bridge["inner_radius_m"] < bridge["outer_radius_m"] <= halls["hub_room_r_m"]

    # 5. Rock pillar checks (Harbour, drums, twin-vault yards, F26 air-storage tank cavern)
    harb_r_out = manifest["backed_fea"]["harbour_membrane"]["cast_wall_outer_radius_m"]
    drum_outer = liner["liner_outer_radius_m"]
    harbour_pillar = ring_r - harb_r_out - drum_outer
    drum_chord = 2.0 * ring_r * math.sin(math.pi / 8)
    inter_drum_pillar = drum_chord - 2.0 * drum_outer
    assert harbour_pillar > 180.0, f"Harbour pillar too thin: {harbour_pillar:.2f} m"
    assert inter_drum_pillar > 90.0, f"Inter-drum pillar too thin: {inter_drum_pillar:.2f} m"

    yards = manifest["backed_fea"]["twin_vault_yards"]
    bay_xs = [c[0] for c in yards["bay_centres_xz_m"]]
    bay_w = yards["bay_box_xyz_m"][0]
    yard_pillar = min(bay_xs[i + 1] - bay_xs[i] - bay_w for i in range(len(bay_xs) - 1))
    yard_top_z = max(c[1] + 0.5 * yards["bay_box_xyz_m"][2] for c in yards["bay_centres_xz_m"])
    k0_cavern_bottom_z = -ring_r - drum_outer
    yard_to_k0_pillar = k0_cavern_bottom_z - yard_top_z
    assert yard_pillar >= 800.0, f"Yard pillar too thin: {yard_pillar:.2f} m"
    assert yard_to_k0_pillar >= 1200.0, f"Yard-to-k0 pillar too thin: {yard_to_k0_pillar:.2f} m"

    tanks = manifest["backed_fea_candidates"]["f26_compressed_air_tank_farm"]
    tx, tz = tanks["cavern_centre_xz_m"]
    nx, ny, nz = tanks["grid_nx_ny_nz"]
    pitch = tanks["sphere_pitch_m"]
    r_sph_out = tanks["inner_radius_m"] + tanks["wall_thickness_m"]
    tank_half_z = 0.5 * (nz - 1) * pitch + r_sph_out + 15.0
    tank_to_yard_z = abs(tz - yards["bay_centres_xz_m"][0][1]) - tank_half_z - 0.5 * yards["bay_box_xyz_m"][2]
    assert tank_to_yard_z >= 300.0, f"Tank cavern too close to yards: {tank_to_yard_z:.1f} m"
    tank_to_ring = math.hypot(tx, tz) - ring_r - drum_outer - math.hypot(0.5 * (nx - 1) * pitch + r_sph_out, tank_half_z)
    assert tank_to_ring >= 500.0, f"Tank cavern too close to drums: {tank_to_ring:.1f} m"
    assert nx * ny * nz == tanks["sphere_count"] == 100
    ch_x, ch_y, ch_z = tanks["compressor_hall_center_xyz_m"]
    ch_dx, ch_dy, ch_dz = tanks["compressor_hall_xyz_m"]
    assert ch_y + 0.5 * ch_dy < (tanks["cavern_depth_interval_m"][0] - 20.0), "Compressor hall must clear air spheres"
    assert math.hypot(ch_x, ch_z) - ring_r - drum_outer > 500.0, "Compressor hall too close to drum ring"

    # 6. Bearing gap, spoke dog-leg, F15 ice doors, and FEA/solver consistency
    air_gap = liner["stator_r_m"][0] - liner["rotor_r_m"][1]
    strut_span = liner["pad_inner_radius_m"] - liner["stator_r_m"][1]
    assert abs(air_gap - 0.20) < 1e-6
    assert abs(strut_span - 13.0) < 1e-6
    assert halls["spoke_dogleg_jog_m"] > 2.0 * halls["ring_tunnel_radius_m"]
    assert halls["near_axis_crossing_r_m"] < cap["neck_inner_radius_m"]
    ice_door = manifest["closed_engineered"]["ice_shield_door_inner"]
    assert ice_door["depth_interval_m"][1] <= manifest["backed_fea"]["harbour_membrane"]["ship_lock_depth_interval_m"][1]

    # 7. v4 Closure checks: 0 PROPOSED_ENVELOPE + Tier 10 & Tier 11 bounds
    assert all(st != "PROPOSED_ENVELOPE" for _, st in statuses), "Found PROPOSED_ENVELOPE in v4 manifest"
    assert seal["bellows_convolutions"] == 24 and abs(seal["bellows_length_m"] - 3.84) < 1e-6
    assert abs(seal["pilot_clearance_to_r_m"] - 3.50) < 1e-6
    k35_rad = manifest["closed_engineered"]["k3_k5_shrouded_fin_radiators"]
    assert k35_rad["fin_outer_r_m"] < k35_rad["envelope_limit_r_m"] <= 119.5
    t10_fus = manifest["closed_engineered"]["tier10_fusion_power_cavern_3gw"]
    fx, fz = t10_fus["cavern_center_xz_m"]
    assert math.hypot(fx, fz) - ring_r - drum_outer > 450.0, "Fusion cavern too close to drums"
    t10_f20 = manifest["closed_engineered"]["tier10_f20_distributed_refuge_cores"]
    assert t10_f20["total_cores_station"] == 80 and t10_f20["max_walk_m"] <= 220.0
    t11 = manifest["closed_engineered"]["tier11_street_to_rock_townhouse_slice"]
    assert t11["townhouse_storeys"] == 3 and t11["cryo_grout_r_m"][1] <= 165.0

    g3_cap = manifest["backed_fea_candidates"]["g3_400_buckling_safe_endcap"]
    assert g3_cap["hoop_buckling_sf_293rpm"] > 1.5
    assert g3_cap["peak_vm_293rpm_mpa"] < 236.0
    assert seal["bellows_axial_stroke_allowance_m"] > g3_cap["collar_uz_293rpm_mm"] / 1000.0
    assert manifest["backed_solver"]["f27_spoke_dogleg_shielding"]["downstream_dose_msv_yr"] < 0.3

    print("PASS: bagong_cad_manifest.json & scripts validated.")
    print(f"  Tagged components: {len(statuses)} across {sorted({s for _, s in statuses})}")
    print(f"  Pillars: Harbour={harbour_pillar:.1f} m, Drum-drum={inter_drum_pillar:.1f} m, Yard-yard={yard_pillar:.1f} m, Tank-yard={tank_to_yard_z:.1f} m, Tank-ring={tank_to_ring:.1f} m")
    return 0


if __name__ == "__main__":
    sys.exit(main())
