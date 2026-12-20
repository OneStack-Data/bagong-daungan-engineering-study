"""Detailed mechanical subassembly constructors and 5 focused FreeCAD documents:
  1. `bagong-k0-drum-detail-2026-12-16`      (full k0 cutaway w/ T-frames, cellar girders, shroud, lifts)
  2. `bagong-f13-hub-seal-detail-2026-12-16` (F13 9-fin labyrinth, 8-conv bellows, scavenge ports, R84 box bridge)
  3. `bagong-bearing-station-detail-2026-12-16` (BMP-1 48 rotor poles, 48 stator coils, 12 dual bogies, clevis struts)
  4. `bagong-harbour-and-shipyards-detail-2026-12-16` (Harbour lock gates, F15 pockets, berths, Yards tie wall + ship frame, F26 skirted spheres + compressor hall)
  5. `bagong-farm-drum-detail-2026-12-16`   (k2 Farm 4-tier crop decks, 12 spider trusses, dual 700 MW cooling mains)

Note: `import FreeCAD as App` and `import Part` MUST precede stdlib imports.
"""

import FreeCAD as App
import Part
import math
import pathlib

from .closure_upgrades_v4 import (
    C_FUSION,
    C_ICE,
    C_REFUGE,
    build_tier11_street_to_rock_document,
    make_f15_cellular_arch_outer_gates,
    make_g3_knuckle_stiffening_rings,
    make_j1_safe_guards_and_pilot,
    make_k3_k5_shrouded_fins,
)
from .primitives import (
    MM,
    checked_compound,
    make_annular_cylinder,
    make_bellows_sleeve,
    make_hollow_hemisphere,
    make_revolved_profile_solid,
    make_ribbed_box_bridge,
    make_t_ring_frame,
    make_tube_polyline,
    make_twin_vault_yard_detailed,
    register_part,
    revolve_endcap_solid,
    torispherical_profile,
)

C_STRUCT = (0.55, 0.62, 0.68)
C_LINER = (0.45, 0.42, 0.38)
C_PAD = (0.85, 0.55, 0.20)
C_ROTOR = (0.78, 0.72, 0.25)
C_STATOR = (0.28, 0.55, 0.72)
C_HARB = (0.35, 0.52, 0.68)
C_ENDCAP = (0.72, 0.78, 0.85)
C_SEAL = (0.15, 0.72, 0.55)
C_PLENUM = (0.20, 0.55, 0.85)
C_CANON = (0.75, 0.75, 0.80)
C_FARM = (0.25, 0.70, 0.35)
C_AMBER = (0.92, 0.62, 0.15)
C_PROP = (0.88, 0.25, 0.22)
C_RAD = (0.22, 0.28, 0.36)
C_HOT = (0.82, 0.30, 0.15)
C_COPPER = (0.82, 0.48, 0.22)


def mat_density(manifest: dict, key: str) -> float:
    return float(manifest["materials_kg_m3"][key])


def compute_pad_gap_intervals(l_y0: float, l_y1: float, bearing_ys, pad_w: float):
    half_w = 0.5 * pad_w
    intervals = []
    cur = l_y0
    for yb in bearing_ys:
        if yb - half_w > cur:
            intervals.append((cur, yb - half_w))
        cur = yb + half_w
    if l_y1 > cur:
        intervals.append((cur, l_y1))
    return intervals


def make_g3_profile(manifest: dict):
    barrel = manifest["backed_fea"]["barrel"]
    cap = manifest["backed_fea"]["endcap_40m_torispherical"]
    g3_cap = manifest["backed_fea_candidates"]["g3_400_buckling_safe_endcap"]
    return torispherical_profile(
        cap["nominal_rise_m"],
        barrel["inner_radius_m"],
        cap["knuckle_radius_m"],
        cap["neck_inner_radius_m"],
        cap["nozzle_flare_fillet_radius_m"],
        g3_cap["barrel_thickness_m"],
        g3_cap["knuckle_thickness_m"],
        g3_cap["crown_thickness_m"],
        g3_cap["neck_thickness_m"],
    )


def make_segmented_poles_or_coils(
    r0: float,
    r1: float,
    y0: float,
    y1: float,
    n_count: int,
    fill_frac: float,
    axis_xz=(0.0, 0.0),
    max_angle_deg: float = 360.0,
):
    """Build discrete azimuthal pole shoes or stator coil housing wedges cleanly."""
    pitch_deg = 360.0 / n_count
    span_deg = pitch_deg * fill_frac
    solids = []
    seg_proto = make_annular_cylinder(r0, r1, y0, y1, (0.0, 0.0), angle_deg=span_deg)
    for k in range(n_count):
        ang = k * pitch_deg
        if max_angle_deg < 359.99 and ang > max_angle_deg:
            continue
        s = seg_proto.copy()
        s.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
        s.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
        solids.append(s)
    return solids


def make_bearing_station_template(liner: dict, y_sta: float, idx: int, axis_xz, g3_skin_t: float, rotor_inner_end_r: float, detailed: bool = False, cut_angle_deg: float = 360.0):
    """Build one bearing station `(pad, bearing_frame, rotor, stator, struts, rollers)`.
    If `detailed=True`, emits discrete 48 rotor poles, 48 stator coils, 12 dual-wheel bogies, and strut clevises.
    """
    r_rot0 = max(118.0 + g3_skin_t, rotor_inner_end_r)
    r_rot1 = liner["rotor_r_m"][1]  # 120.0
    r_sta0, r_sta1 = liner["stator_r_m"]  # 120.2, 121.5
    ring_w = liner["ring_width_m"]  # 8.0
    r_pad0 = liner["pad_inner_radius_m"]  # 134.5
    strut_r = liner["strut_radius_m"]  # 0.45

    py0 = y_sta - 0.5 * liner["pad_axial_width_m"]
    py1 = py0 + liner["pad_axial_width_m"]
    pad = make_annular_cylinder(r_pad0, liner["pad_outer_radius_m"], py0, py1, axis_xz, angle_deg=cut_angle_deg)

    ry0, ry1 = y_sta - 0.5 * ring_w, y_sta + 0.5 * ring_w
    bf_y0, bf_y1 = y_sta - 1.0, y_sta + 1.0
    bf_r1 = 119.59
    bearing_frame = make_annular_cylinder(r_rot0, bf_r1, bf_y0, bf_y1, axis_xz, angle_deg=cut_angle_deg)

    if detailed:
        # Rotor backiron rings + 48 discrete pole shoes (r = 119.65..120.0)
        rot_parts = [
            make_annular_cylinder(r_rot0, 119.64, ry0, bf_y0 - 0.02, axis_xz, angle_deg=cut_angle_deg),
            make_annular_cylinder(r_rot0, 119.64, bf_y1 + 0.02, ry1, axis_xz, angle_deg=cut_angle_deg),
            make_annular_cylinder(119.60, 119.64, bf_y0 - 0.02, bf_y1 + 0.02, axis_xz, angle_deg=cut_angle_deg),
        ]
        rot_parts.extend(make_segmented_poles_or_coils(119.65, r_rot1, ry0 + 0.3, ry1 - 0.3, liner["rotor_pole_count"], 0.62, axis_xz, cut_angle_deg))
        rotor = checked_compound(rot_parts, f"rotor_det_{idx}")

        # Stator yoke + external cooling rings + 48 discrete copper-wound coil housings (120.20..120.90)
        # External cooling manifolds sit at r=121.52..121.78 inside |y - y_sta| <= 3.8 to clear dual bogies at y_sta +/- 4.8!
        sta_parts = [
            make_annular_cylinder(120.92, r_sta1, ry0, ry1, axis_xz, angle_deg=cut_angle_deg),
            make_annular_cylinder(121.52, 121.78, ry0 + 0.15, ry0 + 0.55, axis_xz, angle_deg=cut_angle_deg),
            make_annular_cylinder(121.52, 121.78, ry1 - 0.55, ry1 - 0.15, axis_xz, angle_deg=cut_angle_deg),
        ]
        sta_parts.extend(make_segmented_poles_or_coils(r_sta0, 120.90, ry0 + 0.3, ry1 - 0.3, liner["stator_coil_count"], 0.62, axis_xz, cut_angle_deg))
        stator = checked_compound(sta_parts, f"stator_det_{idx}")
    else:
        r_left = make_annular_cylinder(r_rot0, r_rot1, ry0, bf_y0 - 0.01, axis_xz, angle_deg=cut_angle_deg)
        r_right = make_annular_cylinder(r_rot0, r_rot1, bf_y1 + 0.01, ry1, axis_xz, angle_deg=cut_angle_deg)
        r_outer = make_annular_cylinder(bf_r1 + 0.01, r_rot1, bf_y0 - 0.01, bf_y1 + 0.01, axis_xz, angle_deg=cut_angle_deg)
        rotor = checked_compound([r_left, r_right, r_outer], f"rotor_{idx}")
        stator = make_annular_cylinder(r_sta0, r_sta1, ry0, ry1, axis_xz, angle_deg=cut_angle_deg)

    struts = []
    for k_s in range(liner["radial_struts_per_station"]):
        ang_deg = (360.0 / liner["radial_struts_per_station"]) * k_s
        if cut_angle_deg < 359.99 and ang_deg > cut_angle_deg:
            continue
        st = Part.makeCylinder(strut_r * MM, (r_pad0 - r_sta1 - 0.04) * MM, App.Vector((r_sta1 + 0.02) * MM, y_sta * MM, 0.0), App.Vector(1, 0, 0))
        if detailed:
            # Clevis end flange blocks
            fl_in = Part.makeCylinder(0.72 * MM, 0.40 * MM, App.Vector((r_sta1 + 0.02) * MM, y_sta * MM, 0.0), App.Vector(1, 0, 0))
            fl_out = Part.makeCylinder(0.72 * MM, 0.40 * MM, App.Vector((r_pad0 - 0.42) * MM, y_sta * MM, 0.0), App.Vector(1, 0, 0))
            st = st.fuse(fl_in).fuse(fl_out)
        st.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang_deg)
        st.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
        struts.append(st)

    rollers = []
    roller_y_off = 4.8 if idx < liner["bearing_station_count"] - 1 else -4.8
    for k_r in range(liner["backup_rollers_per_station"]):
        ang_deg = (360.0 / liner["backup_rollers_per_station"]) * k_r
        if cut_angle_deg < 359.99 and ang_deg > cut_angle_deg:
            continue
        if detailed:
            yoke = Part.makeBox(1.10 * MM, 1.30 * MM, 1.80 * MM, App.Vector(120.40 * MM, (y_sta + roller_y_off - 0.65) * MM, -0.90 * MM))
            w1 = Part.makeCylinder(0.45 * MM, 0.35 * MM, App.Vector(120.25 * MM, (y_sta + roller_y_off - 0.35) * MM, -0.45 * MM), App.Vector(0, 1, 0))
            w2 = Part.makeCylinder(0.45 * MM, 0.35 * MM, App.Vector(120.25 * MM, (y_sta + roller_y_off - 0.35) * MM, 0.45 * MM), App.Vector(0, 1, 0))
            rb = yoke.fuse(w1).fuse(w2)
        else:
            rb = Part.makeBox(1.20 * MM, 1.25 * MM, 1.40 * MM, App.Vector(120.25 * MM, (y_sta + roller_y_off - 0.625) * MM, -0.70 * MM))
        rb.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang_deg)
        rb.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
        rollers.append(rb)

    return pad, bearing_frame, rotor, stator, struts, rollers


def make_f13_hub_detail_dict(axis_xz, prof_pts, manifest: dict, detailed: bool = True, cut_deg: float = 360.0):
    """Build complete F13 & R84 resolved rotating hub + labyrinth seal shapes at `axis_xz`."""
    cap = manifest["backed_fea"]["endcap_40m_torispherical"]
    g3_cap = manifest["backed_fea_candidates"]["g3_400_buckling_safe_endcap"]
    seal = manifest["backed_solver"]["rotary_hub_seal_cartridge"]
    halls = manifest["settled_canon"]["hub_docks_and_halls"]
    bridge = manifest["backed_fea_candidates"]["r84_offset_bearing_return_bridge"]
    chamb = manifest["closed_engineered"]["r84_chamber_annulus"]
    keep = manifest["closed_engineered"]["offset_bearing_and_collar_keepout"]
    slips = manifest["closed_engineered"]["k0_slip_rings"]

    t_neck = g3_cap["neck_thickness_m"]
    r_neck = cap["neck_inner_radius_m"]
    neck_y0, _ = cap["neck_cylinder_y_interval_near_m"]
    y_flare_far = cap["far_barrel_tangent_y_m"] + (cap["near_barrel_tangent_y_m"] - cap["neck_flare_end_y_near_m"])
    seal_y0, seal_y1 = seal["near_depth_interval_m"]
    far_seal_y0, far_seal_y1 = seal["far_depth_interval_m"]

    near_cap = revolve_endcap_solid(prof_pts, axis_xz, cap["near_barrel_tangent_y_m"], -1.0, angle_deg=cut_deg)
    near_neck = make_annular_cylinder(r_neck, r_neck + t_neck, neck_y0, cap["neck_flare_end_y_near_m"], axis_xz, angle_deg=cut_deg)
    far_cap = revolve_endcap_solid(prof_pts, axis_xz, cap["far_barrel_tangent_y_m"], +1.0, angle_deg=cut_deg)
    far_neck = make_annular_cylinder(r_neck, r_neck + t_neck, y_flare_far, far_seal_y0, axis_xz, angle_deg=cut_deg)

    # Bolted nozzle flange at Y = 566.20..566.85 m (strictly clear aft of 3.84 m 24-conv bellows ending at 565.94)
    if detailed:
        flange = make_annular_cylinder(r_neck + t_neck + 0.01, r_neck + t_neck + 0.45, neck_y0 + 4.20, neck_y0 + 4.85, axis_xz, angle_deg=cut_deg)
        near_neck = checked_compound([near_neck, flange], "near_neck_flanged")

    seal_solids, plenum_solids, bellows_solids, nozzle_ports = [], [], [], []
    for sy0, sy1 in ((seal_y0, seal_y1), (far_seal_y0, far_seal_y1)):
        rotor_sleeve = make_annular_cylinder(r_neck, r_neck + t_neck, sy0 + 0.1, sy1 - 0.1, axis_xz, angle_deg=cut_deg)
        # Machine 3 circumferential scavenge plenum grooves cleanly out of stator housing (r=16.60..17.20)
        pl_1_cut = make_annular_cylinder(16.58, 17.20, sy0 + 1.4, sy0 + 2.6, axis_xz, angle_deg=cut_deg)
        pl_2_cut = make_annular_cylinder(16.58, 17.20, sy0 + 3.0, sy0 + 4.1, axis_xz, angle_deg=cut_deg)
        pl_3_cut = make_annular_cylinder(16.58, 17.20, sy0 + 4.5, sy0 + 5.5, axis_xz, angle_deg=cut_deg)
        stator_outer = make_annular_cylinder(16.60, seal["cartridge_outer_radius_m"], sy0, sy1, axis_xz, angle_deg=cut_deg).cut(
            checked_compound([pl_1_cut, pl_2_cut, pl_3_cut], "pl_cut")
        )
        seal_solids.extend([rotor_sleeve, stator_outer])
        # Scavenge plenum fluid volumes inside stator grooves (5 mm margin from machined wall -> 0.0 m^3 clash)
        for py_a, py_b in ((1.41, 2.59), (3.01, 4.09), (4.51, 5.49)):
            plenum_solids.append(make_annular_cylinder(16.605, 17.195, sy0 + py_a, sy0 + py_b, axis_xz, angle_deg=cut_deg))
        # 24-convolution PHYS-11 bellows carrier on compliant throat (L = 3.84 m, h_pp = 0.35 m -> Y = 562.10..565.94)
        if abs(sy0 - seal_y0) < 1.0:
            by0, by1 = sy1 + 0.10, sy1 + 0.10 + float(seal.get("bellows_length_m", 3.84))
        else:
            by0, by1 = sy0 - 0.10 - float(seal.get("bellows_length_m", 3.84)), sy0 - 0.10
        if detailed:
            bellows_solids.append(make_bellows_sleeve(16.35, 0.04, 0.175, seal["bellows_convolutions"], by0, by1, axis_xz, angle_deg=cut_deg))
            # 9 explicit tapered labyrinth tooth fins inside seal annulus
            for ti in range(seal["tooth_count_total"]):
                ty = sy0 + 0.70 + ti * 0.50
                fin_pts = [(16.29, ty), (16.57, ty + 0.03), (16.57, ty + 0.07), (16.29, ty + 0.10)]
                seal_solids.append(make_revolved_profile_solid(fin_pts, axis_xz=axis_xz, angle_deg=cut_deg))
            # Static inflatable parking seal collar near hall edge
            seal_solids.append(make_annular_cylinder(16.32, 16.58, sy0 + 0.10, sy0 + 0.45, axis_xz, angle_deg=cut_deg))
            # 8 radial vacuum pump extraction nozzles (r = 18.02 .. 20.50 m, strictly clear of outer collar via cut)
            if abs(sy0 - seal_y0) < 1.0:
                for pi in range(seal["scavenge_port_count"]):
                    ang = (360.0 / seal["scavenge_port_count"]) * pi
                    if cut_deg < 359.99 and ang > cut_deg:
                        continue
                    nozzle = Part.makeCylinder(0.32 * MM, 2.50 * MM, App.Vector(18.02 * MM, (sy0 + 2.5) * MM, 0.0), App.Vector(1, 0, 0))
                    nozzle.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
                    nozzle.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
                    nozzle_ports.append(nozzle)
        else:
            bellows_solids.append(make_annular_cylinder(16.32, 16.58, by0, by1, axis_xz, angle_deg=cut_deg))

    # Offset collar keep-out (cut out any intersecting nozzle clearance bores in detail view)
    collar_keepout = make_annular_cylinder(keep["inner_radius_m"], keep["outer_radius_m"], keep["near_depth_interval_m"][0], keep["near_depth_interval_m"][1], axis_xz, angle_deg=cut_deg)
    if nozzle_ports:
        nozzle_cut_union = checked_compound(nozzle_ports, "nozzle_cut")
        collar_keepout = make_annular_cylinder(keep["inner_radius_m"], keep["outer_radius_m"], keep["near_depth_interval_m"][0], seal_y0 - 0.05, axis_xz, angle_deg=cut_deg)

    # Ribbed hollow box-girder R84 offset bearing return bridges (near + far)
    if detailed:
        br_near = make_ribbed_box_bridge(bridge["inner_radius_m"], bridge["outer_radius_m"], bridge["near_depth_interval_m"][0], bridge["near_depth_interval_m"][1], bridge["box_skin_thick_m"], bridge["radial_web_count"], axis_xz, cut_deg)
        br_far = make_ribbed_box_bridge(bridge["inner_radius_m"], bridge["outer_radius_m"], bridge["far_depth_interval_m"][0], bridge["far_depth_interval_m"][1], bridge["box_skin_thick_m"], bridge["radial_web_count"], axis_xz, cut_deg)
    else:
        br_near = make_annular_cylinder(bridge["inner_radius_m"], bridge["outer_radius_m"], bridge["near_depth_interval_m"][0], bridge["near_depth_interval_m"][1], axis_xz)
        br_far = make_annular_cylinder(bridge["inner_radius_m"], bridge["outer_radius_m"], bridge["far_depth_interval_m"][0], bridge["far_depth_interval_m"][1], axis_xz)

    # Hub Room, Crossing (+ 2 gate rings), 4 Lift Shafts (+ rails & cab envelopes)
    hr_y0, hr_y1 = halls["hub_room_depth_interval_m"]
    hr = make_annular_cylinder(13.85, halls["hub_room_r_m"], hr_y0, hr_y1, axis_xz, angle_deg=cut_deg)
    cross = make_annular_cylinder(3.60, halls["near_axis_crossing_r_m"] + 0.45, halls["near_hall_depth_interval_m"][1], hr_y0, axis_xz, angle_deg=cut_deg)
    j1_guards = make_j1_safe_guards_and_pilot(axis_xz, cut_deg=cut_deg)

    _, lh = halls["lift_shaft_wh_m"]
    ly0, ly1 = halls["lift_depth_interval_m"]
    lifts = []
    for k in range(halls["lift_shaft_count"]):
        ang = 90.0 * k
        bx = Part.makeBox((111.4 - 14.0) * MM, (ly1 - ly0) * MM, lh * MM, App.Vector(14.0 * MM, ly0 * MM, -0.5 * lh * MM))
        bx.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
        bx.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
        lifts.append(bx)

    # 16 utility sleeves & 12 re-clocked reaction spokes in Y = 576..598
    sleeve_solids = []
    for k in range(halls["utility_sleeve_count"]):
        th = math.radians(22.5 * k)
        ux = axis_xz[0] + 8.08 * math.cos(th)
        uz = axis_xz[1] + 8.08 * math.sin(th)
        sleeve_solids.append(Part.makeCylinder(0.90 * MM, 22.0 * MM, App.Vector(ux * MM, 576.0 * MM, uz * MM), App.Vector(0, 1, 0)))

    spoke_solids = []
    for q in range(4):
        for j in (-1, 0, 1):
            ang = 11.25 + 90.0 * q + 22.5 * j
            sp = Part.makeBox(1.8 * MM, 18.0 * MM, 0.9 * MM, App.Vector(7.2 * MM, 578.0 * MM, -0.45 * MM))
            sp.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
            sp.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
            spoke_solids.append(sp)

    slip_sets = [
        make_annular_cylinder(slips["inner_radius_m"], slips["outer_radius_m"], slips["depth_interval_m"][0] + 3.2 * i, slips["depth_interval_m"][0] + 3.2 * i + 2.2, axis_xz, angle_deg=cut_deg)
        for i in range(slips["set_count"])
    ]
    if detailed:
        # 12 stationary L647 35 kV silver-graphite brush-holder blocks outside r=8.4 m slip rings (r = 8.45..9.05 m)
        for bi in range(12):
            ang = 30.0 * bi
            if cut_deg < 359.99 and ang > cut_deg:
                continue
            bh = Part.makeBox(0.60 * MM, 12.0 * MM, 0.45 * MM, App.Vector(8.45 * MM, 541.0 * MM, -0.225 * MM))
            bh.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
            bh.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
            slip_sets.append(bh)

    chambers = []
    cy0, cy1 = chamb["depth_interval_m"]
    for kc in range(3):
        th = math.radians(120.0 * kc)
        cx = axis_xz[0] + 8.08 * math.cos(th)
        cz = axis_xz[1] + 8.08 * math.sin(th)
        chambers.append(make_annular_cylinder(1.5, 1.9, cy0, cy1, (cx, cz)))

    out = {
        "near_cap": near_cap,
        "near_neck": near_neck,
        "far_cap": far_cap,
        "far_neck": far_neck,
        "seal": checked_compound(seal_solids, "labyrinth_seal"),
        "plenum": checked_compound(plenum_solids, "scavenge_plenums"),
        "bellows": checked_compound(bellows_solids, "bellows_carrier"),
        "bridge_near": br_near,
        "bridge_far": br_far,
        "hub_room": hr,
        "crossing": cross,
        "lifts": checked_compound(lifts, "lift_shafts"),
        "sleeves": checked_compound(sleeve_solids, "r84_utility_sleeves"),
        "spokes": checked_compound(spoke_solids, "r84_reclocked_spokes"),
        "slips": checked_compound(slip_sets, "slip_rings"),
        "collar_keepout": collar_keepout,
        "chambers": checked_compound(chambers, "r84_chambers"),
        "knuckle_rings": make_g3_knuckle_stiffening_rings(axis_xz, prof_pts=prof_pts, cut_deg=cut_deg),
        "g_guard": j1_guards["g_guard"],
        "r_guard": j1_guards["r_guard"],
        "pilot": j1_guards["pilot"],
    }
    if nozzle_ports:
        out["nozzle_ports"] = checked_compound(nozzle_ports, "scavenge_nozzles")
    return out


def make_f26_tank_farm_dict(manifest: dict):
    """Build F26 100 skirted spheres, 10 manifold headers + 5 cross headers, and compressor hall."""
    tanks = manifest["backed_fea_candidates"]["f26_compressed_air_tank_farm"]
    tx, tz = tanks["cavern_centre_xz_m"]
    nx, ny, nz = tanks["grid_nx_ny_nz"]
    pitch = tanks["sphere_pitch_m"]
    r_sph_out = tanks["inner_radius_m"] + tanks["wall_thickness_m"]
    r_sph_in = tanks["inner_radius_m"]
    y_mid_t = 0.5 * sum(tanks["cavern_depth_interval_m"])
    r_pipe = tanks["manifold_pipe_radius_m"]

    sphere_solids, skirt_solids, manifold_solids = [], [], []
    sph_proto = Part.makeSphere(r_sph_out * MM).cut(Part.makeSphere(r_sph_in * MM))
    for ix in range(nx):
        sx = tx + (ix - 0.5 * (nx - 1)) * pitch
        for iz in range(nz):
            sz = tz + (iz - 0.5 * (nz - 1)) * pitch
            # Manifold pipe runs cleanly at z = sz - 24.5 m (4.4 m clearance below spheres!), Y = 400..1150
            manifold_solids.append(Part.makeCylinder(r_pipe * MM, 750.0 * MM, App.Vector(sx * MM, 400.0 * MM, (sz - 24.5) * MM), App.Vector(0, 1, 0)))
            for iy in range(ny):
                sy = y_mid_t + (iy - 0.5 * (ny - 1)) * pitch
                s = sph_proto.copy()
                s.translate(App.Vector(sx * MM, sy * MM, sz * MM))
                sphere_solids.append(s)
                # Equatorial support skirt (r=12.0..12.3 m down to sz - 23.0 m, stopping cleanly above manifold)
                sk_out = Part.makeCylinder(12.3 * MM, 6.5 * MM, App.Vector(sx * MM, sy * MM, (sz - 23.0) * MM), App.Vector(0, 0, 1))
                sk_in = Part.makeCylinder(12.0 * MM, 6.5 * MM, App.Vector(sx * MM, sy * MM, (sz - 23.0) * MM), App.Vector(0, 0, 1))
                skirt_solids.append(sk_out.cut(sk_in))

    # Transverse cross-header tying the 5 manifold lines together at Y = 402 m (Z = tz - 35 - 24.5 = -1509.5)
    manifold_solids.append(Part.makeCylinder(r_pipe * MM, ((nx - 1) * pitch) * MM, App.Vector((tx - 0.5 * (nx - 1) * pitch) * MM, 402.0 * MM, (tz - 0.5 * (nz - 1) * pitch - 24.5) * MM), App.Vector(1, 0, 0)))

    cx, cy, cz = tanks["compressor_hall_center_xyz_m"]
    dx, dy, dz = tanks["compressor_hall_xyz_m"]
    comp_hall = Part.makeBox(dx * MM, dy * MM, dz * MM, App.Vector((cx - 0.5 * dx) * MM, (cy - 0.5 * dy) * MM, (cz - 0.5 * dz) * MM))

    return {
        "spheres": checked_compound(sphere_solids, "f26_100_spheres"),
        "skirts": checked_compound(skirt_solids, "f26_support_skirts"),
        "manifolds": checked_compound(manifold_solids, "f26_manifolds"),
        "compressor_hall": comp_hall,
    }


def make_harbour_complex_dict(manifest: dict, cut_deg: float = 360.0):
    """Build Harbour liner+dome, outer/inner F15 gates + pockets, berths, shrines, rails, bus cars, substations."""
    harb = manifest["backed_fea"]["harbour_membrane"]
    r_in = harb["inner_radius_m"]
    r_out = harb["cast_wall_outer_radius_m"]
    cyl_len = harb["cylinder_length_m"]

    if cut_deg >= 359.99:
        liner_dome = make_annular_cylinder(r_in, r_out, 0.0, cyl_len, (0.0, 0.0)).fuse(
            make_hollow_hemisphere(r_in, r_out, harb["hemisphere_dome_centre_y_m"], (0.0, 0.0))
        )
        vectran_membrane = make_annular_cylinder(r_in - 0.050, r_in - 0.026, 0.0, cyl_len, (0.0, 0.0)).fuse(
            make_hollow_hemisphere(r_in - 0.050, r_in - 0.026, harb["hemisphere_dome_centre_y_m"], (0.0, 0.0))
        )
    else:
        liner_dome = make_annular_cylinder(r_in, r_out, 0.0, cyl_len, (0.0, 0.0), angle_deg=cut_deg)
        vectran_membrane = make_annular_cylinder(r_in - 0.050, r_in - 0.026, 0.0, cyl_len, (0.0, 0.0), angle_deg=cut_deg)

    # External stiffening ribs along lock & vault every 100 m (r = 151.55..153.2)
    rib_solids = [
        make_annular_cylinder(r_out + 0.05, r_out + 1.8, yr - 1.5, yr + 1.5, (0.0, 0.0), angle_deg=cut_deg)
        for yr in range(50, 2350, 100)
    ]

    # F15 Upgraded Cellular Arch Outer Gate (Y=2..18 m, 16 m depth, 140 mm skins) + 10 m inner ice-core shield door (Y=390..400)
    outer_gates = make_f15_cellular_arch_outer_gates(cut_deg=cut_deg)
    inner_ice_l = Part.makeBox(149.4 * MM, 10.0 * MM, 260.0 * MM, App.Vector(-149.4 * MM, 390.0 * MM, -130.0 * MM))
    inner_ice_r = Part.makeBox(149.4 * MM, 10.0 * MM, 260.0 * MM, App.Vector(0.2 * MM, 390.0 * MM, -130.0 * MM))
    clip_inner = Part.makeCylinder(149.8 * MM, 12.0 * MM, App.Vector(0, 389.0 * MM, 0), App.Vector(0, 1, 0))
    inner_ice_doors = checked_compound([inner_ice_l.common(clip_inner), inner_ice_r.common(clip_inner)], "inner_ice_door")

    # Recessed lateral F15 door pockets outside cast liner (x = +-152.5..+-302 m, Y = 388..402 m)
    pockets = checked_compound(
        [
            Part.makeBox(149.5 * MM, 14.0 * MM, 300.0 * MM, App.Vector(-302.0 * MM, 388.0 * MM, -150.0 * MM)).cut(
                Part.makeBox(145.5 * MM, 10.5 * MM, 294.0 * MM, App.Vector(-300.0 * MM, 389.75 * MM, -147.0 * MM))
            ),
            Part.makeBox(149.5 * MM, 14.0 * MM, 300.0 * MM, App.Vector(152.5 * MM, 388.0 * MM, -150.0 * MM)).cut(
                Part.makeBox(145.5 * MM, 10.5 * MM, 294.0 * MM, App.Vector(154.5 * MM, 389.75 * MM, -147.0 * MM))
            ),
        ],
        "f15_pockets",
    )

    # Berths b0..b6 + merchant lighters, shrines, rails, bus cars, substations (all r < 149.5 m)
    internals = []
    for bi in range(7):
        side = -1.0 if bi % 2 == 0 else 1.0
        by = 560.0 + bi * 240.0
        bx0 = side * 95.0 - (30.0 if side < 0 else 0.0)
        internals.append(Part.makeBox(30.0 * MM, 160.0 * MM, 18.0 * MM, App.Vector(bx0 * MM, by * MM, -9.0 * MM)))
        # Docked freighter lighter hull beside alternate berths
        if bi in (1, 3, 5):
            ship_x = side * 72.0
            internals.append(Part.makeCylinder(9.0 * MM, 120.0 * MM, App.Vector(ship_x * MM, (by + 20.0) * MM, 0.0), App.Vector(0, 1, 0)))
    for side in (-1.0, 1.0):
        internals.append(Part.makeBox(18.0 * MM, 28.0 * MM, 16.0 * MM, App.Vector((side * 105.0 - 9.0) * MM, 460.0 * MM, 72.0 * MM)))
        internals.append(Part.makeBox(12.0 * MM, 12.0 * MM, 6.0 * MM, App.Vector((side * 125.0 - 6.0) * MM, 430.0 * MM, -3.0 * MM)))
    for ang_deg in (45.0, 135.0, 225.0, 315.0):
        th = math.radians(ang_deg)
        rx, rz = 147.0 * math.cos(th), 147.0 * math.sin(th)
        internals.append(Part.makeCylinder(1.2 * MM, 1920.0 * MM, App.Vector(rx * MM, 410.0 * MM, rz * MM), App.Vector(0, 1, 0)))
    # 2 bus cars on +/-45 deg upper rail guideways
    internals.append(Part.makeBox(2.4 * MM, 8.0 * MM, 2.6 * MM, App.Vector(98.0 * MM, 900.0 * MM, 98.0 * MM)))
    internals.append(Part.makeBox(2.4 * MM, 8.0 * MM, 2.6 * MM, App.Vector(-100.4 * MM, 1500.0 * MM, 98.0 * MM)))

    return {
        "liner_dome": liner_dome,
        "vectran_membrane": vectran_membrane,
        "ribs": checked_compound(rib_solids, "harbour_ribs"),
        "outer_gates": outer_gates,
        "inner_ice_doors": inner_ice_doors,
        "pockets": pockets,
        "internals": checked_compound(internals, "harbour_internals"),
    }


def make_farm_internals_dict(axis_xz, manifest: dict, cut_deg: float = 360.0):
    """Build 4 concentric crop decks (82..112 m), segmented spider trusses (0 overlap!), and 2x700 MW cooling mains."""
    ax_x, ax_z = axis_xz
    street = manifest["settled_canon"]["drum_interior_street"]
    barrel = manifest["backed_fea"]["barrel"]
    b_y0, b_y1 = barrel["depth_interval_m"]
    radii = street["farm_tier_radii_m"]  # [112, 102, 92, 82]

    tier_solids = []
    for rf in radii:
        tier_solids.append(make_annular_cylinder(rf - 0.45, rf, b_y0, b_y1, axis_xz, angle_deg=cut_deg))

    # 12 radial spider truss spokes cleanly segmented in the inter-tier voids (0.0 m^3 clash with decks!)
    truss_solids = []
    n_sp = street["farm_spider_truss_count"]
    r_bands = [(24.0, 81.45), (82.05, 91.50), (92.05, 101.50), (102.05, 111.50)]
    for y_tr in range(640, 2601, 200):
        for ks in range(n_sp):
            ang = (360.0 / n_sp) * ks
            if cut_deg < 359.99 and ang > cut_deg:
                continue
            for ra, rb in r_bands:
                sp = Part.makeBox((rb - ra) * MM, 0.90 * MM, 0.60 * MM, App.Vector(ra * MM, (y_tr - 0.45) * MM, -0.30 * MM))
                sp.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
                sp.translate(App.Vector(ax_x * MM, 0.0, ax_z * MM))
                truss_solids.append(sp)

    # Dual independent 700 MW cooling mains along drum core axis
    r_cool = street["farm_coolant_main_radius_m"]
    cool_mains = checked_compound(
        [
            Part.makeCylinder(r_cool * MM, (b_y1 - b_y0) * MM, App.Vector((ax_x - 4.5) * MM, b_y0 * MM, ax_z * MM), App.Vector(0, 1, 0)),
            Part.makeCylinder(r_cool * MM, (b_y1 - b_y0) * MM, App.Vector((ax_x + 4.5) * MM, b_y0 * MM, ax_z * MM), App.Vector(0, 1, 0)),
        ],
        "farm_dual_700mw_mains",
    )

    return {
        "decks": checked_compound(tier_solids, "farm_4tier_decks"),
        "trusses": checked_compound(truss_solids, "farm_spider_trusses"),
        "cooling_mains": cool_mains,
    }


def build_detail_documents(out_dir: pathlib.Path, manifest: dict) -> dict:
    """Build and export all 5 focused engineering detail `.FCStd` + `.step` documents."""
    slots = manifest["coordinate_frame"]["drum_slots"]
    k0_axis = tuple(slots[0]["xz_m"])
    k2_axis = tuple(slots[2]["xz_m"])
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
    ice_in = manifest["closed_engineered"]["ice_shield_door_inner"]

    g3_skin_t = g3_hull["skin_thickness_m"]
    prof_pts = make_g3_profile(manifest)
    bearing_ys = [liner["bearing_first_y_m"] + i * liner["bearing_station_pitch_m"] for i in range(liner["bearing_station_count"])]
    aero_intervals = compute_pad_gap_intervals(l_y0, l_y1, bearing_ys, liner["pad_axial_width_m"])

    # Shared helper for k0 12 coolant headers & 91 T-section external ring frames
    cool_headers = []
    for kc in range(liner["coolant_header_count"]):
        th = math.radians(liner["coolant_header_clock_offset_deg"] + 30.0 * kc)
        hx = k0_axis[0] + liner["coolant_header_orbit_r_m"] * math.cos(th)
        hz = k0_axis[1] + liner["coolant_header_orbit_r_m"] * math.sin(th)
        cool_headers.append(Part.makeCylinder(liner["coolant_header_radius_m"] * MM, (l_y1 - l_y0) * MM, App.Vector(hx * MM, l_y0 * MM, hz * MM), App.Vector(0, 1, 0)))

    rf_r0 = barrel["inner_radius_m"] + g3_skin_t
    rf_proto_240 = make_t_ring_frame(rf_r0, 0.0, g3_hull["ring_frame_width_m"], g3_hull["ring_frame_radial_height_m"], g3_hull["t_frame_flange_width_m"], g3_hull["t_frame_flange_thick_m"], (0.0, 0.0), angle_deg=240.0)
    t_rings_cut = []
    for y_rf in range(640, 2601, 20):
        if any(abs(y_rf - yb) < 1.5 for yb in bearing_ys):
            continue
        s = rf_proto_240.copy()
        s.translate(App.Vector(k0_axis[0] * MM, y_rf * MM, k0_axis[1] * MM))
        t_rings_cut.append(s)

    # -------------------------------------------------------------------------
    # DETAIL 1: K0 DRUM CUTAWAY ASSEMBLY
    # -------------------------------------------------------------------------
    doc_k0 = App.newDocument("bagong-k0-drum-detail-2026-12-17")
    gk_s = doc_k0.addObject("App::DocumentObjectGroup", "01_k0_Structure_Cutaway")
    gk_c = doc_k0.addObject("App::DocumentObjectGroup", "02_k0_Endcaps_Seals_Bridge")
    pads_k0, bfs_k0, rots_k0, stas_k0, strs_k0, rls_k0 = [], [], [], [], [], []
    for idx, yb in enumerate(bearing_ys):
        pad, bf, rot, sta, sts, rls = make_bearing_station_template(liner, yb, idx, k0_axis, g3_skin_t, 118.45, detailed=False, cut_angle_deg=270.0)
        pads_k0.append(pad); bfs_k0.append(bf); rots_k0.append(rot); stas_k0.append(sta)
        strs_k0.extend(sts); rls_k0.extend(rls)
    shroud_solids = [make_annular_cylinder(liner["shroud_panel_r_m"][0], liner["shroud_panel_r_m"][1], ay0, ay1, k0_axis, 210.0) for ay0, ay1 in aero_intervals]
    aero_solids = [make_annular_cylinder(liner["aerogel_insulation_r_m"][0], liner["aerogel_insulation_r_m"][1], ay0, ay1, k0_axis, 210.0) for ay0, ay1 in aero_intervals]
    cellar_girders = [make_annular_cylinder(112.05, 117.90, yc - 0.35, yc + 0.35, k0_axis, 270.0) for yc in range(650, 2600, 100)]
    transit_tube = make_annular_cylinder(1.8, 2.2, 601.0, 2630.0, k0_axis)

    register_part(doc_k0, gk_s, "k0_CastLiner_Cutaway", make_annular_cylinder(liner["liner_inner_radius_m"], liner["liner_outer_radius_m"], l_y0, l_y1, k0_axis, 210.0), liner["evidence_status"], liner["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 45)
    register_part(doc_k0, gk_s, "k0_Aerogel_Cutaway", checked_compound(aero_solids, "k0_aero"), liner["evidence_status"], liner["source_ref"], "aerogel_cryo", mat_density(manifest, "aerogel_cryo"), C_CANON, 55)
    register_part(doc_k0, gk_s, "k0_ThermalShroud250K_Cutaway", checked_compound(shroud_solids, "k0_shroud"), liner["evidence_status"], liner["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_PLENUM, 45)
    register_part(doc_k0, gk_s, "k0_PressureBarrel_G3_Cutaway", make_annular_cylinder(barrel["inner_radius_m"], barrel["inner_radius_m"] + g3_skin_t, b_y0, b_y1, k0_axis, 240.0), g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
    register_part(doc_k0, gk_s, "k0_T_RingFrames_20m_Cutaway", checked_compound(t_rings_cut, "t_rings"), g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
    register_part(doc_k0, gk_s, "k0_StreetDeck_112m_Cutaway", make_annular_cylinder(111.5, street["floor_radius_m"], b_y0, b_y1, k0_axis, 270.0), street["evidence_status"], street["source_ref"], "composite_deck", mat_density(manifest, "composite_deck"), C_AMBER, 25)
    register_part(doc_k0, gk_s, "k0_CellarRingGirders", checked_compound(cellar_girders, "cellar_girders"), street["evidence_status"], street["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
    register_part(doc_k0, gk_s, "k0_ZeroG_TransitRail", transit_tube, street["evidence_status"], street["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_CANON)
    register_part(doc_k0, gk_s, "k0_BearingPads_11x", checked_compound(pads_k0, "k0_pads"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PAD)
    register_part(doc_k0, gk_s, "k0_BearingStationFrames_11x", checked_compound(bfs_k0, "k0_bf"), g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
    register_part(doc_k0, gk_s, "k0_MagneticRotors_11x", checked_compound(rots_k0, "k0_rot"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
    register_part(doc_k0, gk_s, "k0_MagneticStators_11x", checked_compound(stas_k0, "k0_sta"), liner["evidence_status"], liner["source_ref"], "copper_alloy", mat_density(manifest, "copper_alloy"), C_STATOR)
    register_part(doc_k0, gk_s, "k0_RadialStruts_11x", checked_compound(strs_k0, "k0_str"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PAD)
    register_part(doc_k0, gk_s, "k0_BackupRollers_11x", checked_compound(rls_k0, "k0_rls"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STATOR)
    register_part(doc_k0, gk_s, "k0_CryoCoolantHeaders_12x", checked_compound(cool_headers, "k0_cool"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM)

    k0_sub = make_f13_hub_detail_dict(k0_axis, prof_pts, manifest, detailed=False, cut_deg=270.0)
    register_part(doc_k0, gk_c, "k0_NearEndcap_G3_400_Cutaway", k0_sub["near_cap"], g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ENDCAP)
    register_part(doc_k0, gk_c, "k0_FarEndcap_G3_400_Cutaway", k0_sub["far_cap"], g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ENDCAP)
    register_part(doc_k0, gk_c, "k0_LabyrinthSeals", k0_sub["seal"], seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
    register_part(doc_k0, gk_c, "k0_R84_OffsetBridges", k0_sub["bridge_near"].fuse(k0_sub["bridge_far"]), br_meta["evidence_status"], br_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
    register_part(doc_k0, gk_c, "k0_LiftShafts_4x", k0_sub["lifts"], halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)

    doc_k0.recompute()
    doc_k0.saveAs(str(out_dir / "bagong-k0-drum-detail-2026-12-17.FCStd"))
    Part.export([o for o in doc_k0.Objects if o.isDerivedFrom("Part::Feature")], str(out_dir / "bagong-k0-drum-detail-2026-12-17.step"))

    # -------------------------------------------------------------------------
    # DETAIL 2: F13 ROTATING HUB & LABYRINTH SEAL ASSEMBLY
    # -------------------------------------------------------------------------
    doc_f13 = App.newDocument("bagong-f13-hub-seal-detail-2026-12-17")
    gf_s = doc_f13.addObject("App::DocumentObjectGroup", "01_F13_Seal_And_Neck")
    gf_r = doc_f13.addObject("App::DocumentObjectGroup", "02_R84_Bridge_And_Internals")
    f13_det = make_f13_hub_detail_dict(k0_axis, prof_pts, manifest, detailed=True, cut_deg=270.0)
    register_part(doc_f13, gf_s, "k0_NearEndcap_G3_400_Cutaway", f13_det["near_cap"], g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ENDCAP)
    register_part(doc_f13, gf_s, "k0_KnuckleStiffeningRings_4x", f13_det["knuckle_rings"], g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
    register_part(doc_f13, gf_s, "k0_Neck_16m_Cylinder_Flanged", f13_det["near_neck"], g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ENDCAP)
    register_part(doc_f13, gf_s, "k0_2Stage_LabyrinthSeal_9Teeth", f13_det["seal"], seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
    register_part(doc_f13, gf_s, "k0_ScavengePlenums_1kPa_100Pa_10Pa", f13_det["plenum"], seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM, 25)
    register_part(doc_f13, gf_s, "k0_BellowsCarrier_24Conv_3p84m", f13_det["bellows"], seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)
    register_part(doc_f13, gf_s, "k0_VacuumExtractionNozzles_8x", f13_det["nozzle_ports"], seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM)
    register_part(doc_f13, gf_r, "k0_NearHubHall_Flange", make_annular_cylinder(29.0, 30.0, 535.0, 540.0, k0_axis, 270.0), halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_CANON)
    register_part(doc_f13, gf_r, "k0_SlipRings_35kV_4x_And_Brushes", f13_det["slips"], manifest["closed_engineered"]["k0_slip_rings"]["evidence_status"], manifest["closed_engineered"]["k0_slip_rings"]["source_ref"], "copper_alloy", mat_density(manifest, "copper_alloy"), C_COPPER)
    register_part(doc_f13, gf_r, "k0_OffsetCollarHousing", f13_det["collar_keepout"], manifest["closed_engineered"]["offset_bearing_and_collar_keepout"]["evidence_status"], manifest["closed_engineered"]["offset_bearing_and_collar_keepout"]["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT, 55)
    register_part(doc_f13, gf_r, "k0_NearAxisCrossing_7p2m", f13_det["crossing"], halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_CANON)
    register_part(doc_f13, gf_r, "k0_J1_Guard_G_Y562", f13_det["g_guard"], seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
    register_part(doc_f13, gf_r, "k0_J1_Guard_R_Y568", f13_det["r_guard"], seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
    register_part(doc_f13, gf_r, "k0_J1_RetractablePilot_Y571_578", f13_det["pilot"], seal_meta["evidence_status"], seal_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)
    register_part(doc_f13, gf_r, "k0_R84_UtilitySleeves_16x", f13_det["sleeves"], halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM)
    register_part(doc_f13, gf_r, "k0_R84_ReactionSpokes_12x", f13_det["spokes"], halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
    register_part(doc_f13, gf_r, "k0_R84_TransferChambers_3x", f13_det["chambers"], manifest["closed_engineered"]["r84_chamber_annulus"]["evidence_status"], manifest["closed_engineered"]["r84_chamber_annulus"]["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL, 40)
    register_part(doc_f13, gf_r, "k0_HubRoom_28m", f13_det["hub_room"], halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_CANON, 45)
    register_part(doc_f13, gf_r, "k0_R84_RibbedOffsetBridge_Y601_610", f13_det["bridge_near"], br_meta["evidence_status"], br_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_SEAL)
    register_part(doc_f13, gf_r, "k0_LiftShafts_4x", f13_det["lifts"], halls["evidence_status"], halls["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)

    doc_f13.recompute()
    doc_f13.saveAs(str(out_dir / "bagong-f13-hub-seal-detail-2026-12-17.FCStd"))
    Part.export([o for o in doc_f13.Objects if o.isDerivedFrom("Part::Feature")], str(out_dir / "bagong-f13-hub-seal-detail-2026-12-17.step"))
    sub_names = {"k0_NearEndcap_G3_400_Cutaway", "k0_KnuckleStiffeningRings_4x", "k0_Neck_16m_Cylinder_Flanged", "k0_2Stage_LabyrinthSeal_9Teeth", "k0_BellowsCarrier_24Conv_3p84m", "k0_R84_RibbedOffsetBridge_Y601_610"}
    Part.export([o for o in doc_f13.Objects if o.Name in sub_names], str(out_dir / "k0-endcap-seal-subassembly.step"))

    # -------------------------------------------------------------------------
    # DETAIL 3: BMP-1 MAGNETIC BEARING STATION CLOSE-UP (Y = 810..845 m)
    # -------------------------------------------------------------------------
    doc_bmp = App.newDocument("bagong-bearing-station-detail-2026-12-17")
    gb_m = doc_bmp.addObject("App::DocumentObjectGroup", "01_BMP1_Magnetic_Bearing_Bay")
    pad1, bf1, rot1, sta1, str1, rl1 = make_bearing_station_template(liner, 820.0, 1, k0_axis, g3_skin_t, 118.09, detailed=True, cut_angle_deg=240.0)
    t_adj = make_t_ring_frame(rf_r0, 840.0, g3_hull["ring_frame_width_m"], g3_hull["ring_frame_radial_height_m"], g3_hull["t_frame_flange_width_m"], g3_hull["t_frame_flange_thick_m"], k0_axis, angle_deg=240.0)
    bay_cool = [Part.makeCylinder(liner["coolant_header_radius_m"] * MM, 35.0 * MM, App.Vector((k0_axis[0] + liner["coolant_header_orbit_r_m"] * math.cos(math.radians(7.5 + 30.0 * k))) * MM, 810.0 * MM, (k0_axis[1] + liner["coolant_header_orbit_r_m"] * math.sin(math.radians(7.5 + 30.0 * k))) * MM), App.Vector(0, 1, 0)) for k in range(12)]
    bay_aero = checked_compound([make_annular_cylinder(liner["aerogel_insulation_r_m"][0], liner["aerogel_insulation_r_m"][1], 810.0, 815.0, k0_axis, 210.0), make_annular_cylinder(liner["aerogel_insulation_r_m"][0], liner["aerogel_insulation_r_m"][1], 825.0, 845.0, k0_axis, 210.0)], "bay_aero")
    bay_shroud = checked_compound([make_annular_cylinder(liner["shroud_panel_r_m"][0], liner["shroud_panel_r_m"][1], 810.0, 815.0, k0_axis, 210.0), make_annular_cylinder(liner["shroud_panel_r_m"][0], liner["shroud_panel_r_m"][1], 825.0, 845.0, k0_axis, 210.0)], "bay_shroud")

    register_part(doc_bmp, gb_m, "BMP1_CastLiner_Bay", make_annular_cylinder(liner["liner_inner_radius_m"], liner["liner_outer_radius_m"], 810.0, 845.0, k0_axis, 210.0), liner["evidence_status"], liner["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 40)
    register_part(doc_bmp, gb_m, "BMP1_Aerogel_Bay", bay_aero, liner["evidence_status"], liner["source_ref"], "aerogel_cryo", mat_density(manifest, "aerogel_cryo"), C_CANON, 50)
    register_part(doc_bmp, gb_m, "BMP1_Shroud250K_Bay", bay_shroud, liner["evidence_status"], liner["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_PLENUM, 45)
    register_part(doc_bmp, gb_m, "BMP1_BearingPad_Y820", pad1, liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PAD)
    register_part(doc_bmp, gb_m, "BMP1_BearingFrame_Y820", bf1, g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
    register_part(doc_bmp, gb_m, "BMP1_Rotor_48Poles", rot1, liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
    register_part(doc_bmp, gb_m, "BMP1_Stator_48Coils", sta1, liner["evidence_status"], liner["source_ref"], "copper_alloy", mat_density(manifest, "copper_alloy"), C_COPPER)
    register_part(doc_bmp, gb_m, "BMP1_Struts_24x_Clevis", checked_compound(str1, "str1"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PAD)
    register_part(doc_bmp, gb_m, "BMP1_DualWheelBogies_12x", checked_compound(rl1, "rl1"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STATOR)
    register_part(doc_bmp, gb_m, "BMP1_CryoHeaders_12x", checked_compound(bay_cool, "bay_cool"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM)
    register_part(doc_bmp, gb_m, "BMP1_G3_Skin_90mm", make_annular_cylinder(barrel["inner_radius_m"], barrel["inner_radius_m"] + g3_skin_t, 810.0, 845.0, k0_axis, 240.0), g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
    register_part(doc_bmp, gb_m, "BMP1_TRingFrame_Y840", t_adj, g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
    register_part(doc_bmp, gb_m, "BMP1_StreetDeck_112m", make_annular_cylinder(111.5, street["floor_radius_m"], 810.0, 845.0, k0_axis, 270.0), street["evidence_status"], street["source_ref"], "composite_deck", mat_density(manifest, "composite_deck"), C_AMBER, 25)

    doc_bmp.recompute()
    doc_bmp.saveAs(str(out_dir / "bagong-bearing-station-detail-2026-12-17.FCStd"))
    Part.export([o for o in doc_bmp.Objects if o.isDerivedFrom("Part::Feature")], str(out_dir / "bagong-bearing-station-detail-2026-12-17.step"))

    # -------------------------------------------------------------------------
    # DETAIL 4: HARBOUR, SHIPYARDS & F26 100-SPHERE AIR TANK FARM
    # -------------------------------------------------------------------------
    doc_hy = App.newDocument("bagong-harbour-and-shipyards-detail-2026-12-17")
    gh_h = doc_hy.addObject("App::DocumentObjectGroup", "01_Harbour_And_F15_Doors")
    gh_y = doc_hy.addObject("App::DocumentObjectGroup", "02_Shipyard_TwinVaults_And_F26")
    harb_det = make_harbour_complex_dict(manifest, cut_deg=220.0)
    f26_det = make_f26_tank_farm_dict(manifest)

    register_part(doc_hy, gh_h, "Harbour_HollowLiner_Cutaway", harb_det["liner_dome"], harb_meta["evidence_status"], harb_meta["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 45)
    register_part(doc_hy, gh_h, "Harbour_Vectran_Membrane_24mm_Cutaway", harb_det["vectran_membrane"], harb_meta["evidence_status"], harb_meta["source_ref"], "vectran_lcp", mat_density(manifest, "vectran_lcp"), C_HARB, 30)
    register_part(doc_hy, gh_h, "Harbour_ExternalHoopRibs", harb_det["ribs"], harb_meta["evidence_status"], harb_meta["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER)
    register_part(doc_hy, gh_h, "F15_OuterLockGates_Y2_6", harb_det["outer_gates"], ice_in["evidence_status"], harb_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PROP, 25)
    register_part(doc_hy, gh_h, "F15_InnerIceShieldDoor_10m_Y390", harb_det["inner_ice_doors"], ice_in["evidence_status"], ice_in["source_ref"], "ice_shield_core", mat_density(manifest, "ice_shield_core"), C_PROP, 30)
    register_part(doc_hy, gh_h, "F15_DoorRetractionPockets", harb_det["pockets"], ice_in["evidence_status"], ice_in["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 50)
    register_part(doc_hy, gh_h, "Harbour_Berths_Lighters_Shrines_Rails", harb_det["internals"], hb_meta["evidence_status"], hb_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)

    vy0, vy1 = yards["bay_depth_interval_m"]
    for idx, (bx, bz) in enumerate(yards["bay_centres_xz_m"]):
        register_part(doc_hy, gh_y, f"YardBay_{idx + 1}_DetailedTwinVault", make_twin_vault_yard_detailed(bx, bz, vy0, vy1, yards["vault_arch_radius_m"], with_ship_skeleton=(idx == 1)), yards["evidence_status"], yards["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_HARB, 40)
    register_part(doc_hy, gh_y, "F26_AirSpheres_100x", f26_det["spheres"], tanks_meta["evidence_status"], tanks_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM, 20)
    register_part(doc_hy, gh_y, "F26_SupportSkirts_100x", f26_det["skirts"], tanks_meta["evidence_status"], tanks_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
    register_part(doc_hy, gh_y, "F26_ManifoldHeaders", f26_det["manifolds"], tanks_meta["evidence_status"], tanks_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_AMBER)
    register_part(doc_hy, gh_y, "F26_CompressorHall", f26_det["compressor_hall"], tanks_meta["evidence_status"], tanks_meta["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STATOR, 25)

    doc_hy.recompute()
    doc_hy.saveAs(str(out_dir / "bagong-harbour-and-shipyards-detail-2026-12-17.FCStd"))
    Part.export([o for o in doc_hy.Objects if o.isDerivedFrom("Part::Feature")], str(out_dir / "bagong-harbour-and-shipyards-detail-2026-12-17.step"))

    # -------------------------------------------------------------------------
    # DETAIL 5: FARM DRUM (k2 FARM NORTH) 4-TIER CROP CUTAWAY
    # -------------------------------------------------------------------------
    doc_fm = App.newDocument("bagong-farm-drum-detail-2026-12-17")
    gfm = doc_fm.addObject("App::DocumentObjectGroup", "01_FarmNorth_k2_FourTier_Cutaway")
    fm_det = make_farm_internals_dict(k2_axis, manifest, cut_deg=240.0)
    fm_liners = [make_annular_cylinder(liner["liner_inner_radius_m"], liner["liner_outer_radius_m"], l_y0, l_y1, k2_axis, 210.0)]
    fm_hull = make_annular_cylinder(barrel["inner_radius_m"], barrel["inner_radius_m"] + g3_skin_t, b_y0, b_y1, k2_axis, 225.0)
    fm_cap_n = revolve_endcap_solid(prof_pts, k2_axis, manifest["backed_fea"]["endcap_40m_torispherical"]["near_barrel_tangent_y_m"], -1.0, angle_deg=240.0)
    fm_cap_f = revolve_endcap_solid(prof_pts, k2_axis, manifest["backed_fea"]["endcap_40m_torispherical"]["far_barrel_tangent_y_m"], +1.0, angle_deg=240.0)
    fm_pads = [make_bearing_station_template(liner, yb, idx, k2_axis, g3_skin_t, 118.45, detailed=False, cut_angle_deg=225.0)[0] for idx, yb in enumerate(bearing_ys)]
    fm_rings = []
    for y_rf in range(640, 2601, 20):
        if any(abs(y_rf - yb) < 1.5 for yb in bearing_ys):
            continue
        s = rf_proto_240.copy()
        s.translate(App.Vector(k2_axis[0] * MM, y_rf * MM, k2_axis[1] * MM))
        fm_rings.append(s)

    register_part(doc_fm, gfm, "k2_CastLiner_Cutaway", checked_compound(fm_liners, "fm_l"), liner["evidence_status"], liner["source_ref"], "cast_spoil", mat_density(manifest, "cast_spoil"), C_LINER, 45)
    register_part(doc_fm, gfm, "k2_BearingPads_11x", checked_compound(fm_pads, "fm_p"), liner["evidence_status"], liner["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PAD)
    register_part(doc_fm, gfm, "k2_G3_Hull_Cutaway", fm_hull, g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_STRUCT)
    register_part(doc_fm, gfm, "k2_T_RingFrames_20m", checked_compound(fm_rings, "fm_r"), g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ROTOR)
    register_part(doc_fm, gfm, "k2_Endcaps_G3_400_Cutaway", fm_cap_n.fuse(fm_cap_f), g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_ENDCAP)
    register_part(doc_fm, gfm, "k2_FourTierCropDecks_112_82m", fm_det["decks"], street["evidence_status"], street["source_ref"], "composite_deck", mat_density(manifest, "composite_deck"), C_FARM, 25)
    register_part(doc_fm, gfm, "k2_SpiderTrusses_12x10", fm_det["trusses"], street["evidence_status"], street["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_AMBER)
    register_part(doc_fm, gfm, "k2_DualCoolingMains_700MW", fm_det["cooling_mains"], street["evidence_status"], street["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_PLENUM)

    doc_fm.recompute()
    doc_fm.saveAs(str(out_dir / "bagong-farm-drum-detail-2026-12-17.FCStd"))
    Part.export([o for o in doc_fm.Objects if o.isDerivedFrom("Part::Feature")], str(out_dir / "bagong-farm-drum-detail-2026-12-17.step"))

    t11_stats = build_tier11_street_to_rock_document(manifest, out_dir)

    return {
        "k0_count": len([o for o in doc_k0.Objects if o.isDerivedFrom("Part::Feature")]),
        "f13_count": len([o for o in doc_f13.Objects if o.isDerivedFrom("Part::Feature")]),
        "bmp1_count": len([o for o in doc_bmp.Objects if o.isDerivedFrom("Part::Feature")]),
        "harbour_yards_count": len([o for o in doc_hy.Objects if o.isDerivedFrom("Part::Feature")]),
        "farm_count": len([o for o in doc_fm.Objects if o.isDerivedFrom("Part::Feature")]),
        **t11_stats,
    }
