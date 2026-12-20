"""OpenCASCADE B-Rep builder for k0 6 m under-floor cellar, 9 MW isolation bays,
axial lamp spine, lift shafts/cabs, hub isolation doors, and F26-to-Harbour air-recovery manifold.

Note: `import FreeCAD as App` and `import Part` MUST precede stdlib imports (`Init.py` globals guard).
"""

import FreeCAD as App
import Part
import math
import pathlib

from .primitives import (
    MM,
    checked_compound,
    load_manifest,
    make_annular_cylinder,
    make_tube_polyline,
    register_part,
)

# Studio RGB palette matching assemblies_detail.py
C_STRUCT = (0.55, 0.62, 0.68)
C_DECK = (0.90, 0.62, 0.16)
C_GIRDER = (0.48, 0.56, 0.64)
C_COOL = (0.14, 0.64, 0.90)
C_FAN = (0.10, 0.78, 0.74)
C_TRUNK = (0.84, 0.48, 0.18)
C_BAY9MW = (0.12, 0.76, 0.54)
C_LAMP = (0.98, 0.84, 0.24)
C_RAIL = (0.76, 0.82, 0.88)
C_SHAFT = (0.64, 0.70, 0.76)
C_CAB = (0.92, 0.34, 0.22)
C_DOOR = (0.86, 0.26, 0.24)
C_RECOVERY = (0.12, 0.70, 0.68)

# Clocking angles inside the [0, 240] deg solid cutaway arc.
# Note: make_annular_cylinder(..., 240.0) & rotate(+ang around +Y) map
# angle theta to (cos(theta), -sin(theta)) in (X, Z) around k0_axis.
COOL_DUCT_ANGLES_DEG = [10.0 + 20.0 * k for k in range(12)]  # 12 ducts: 10..230 deg
UTILITY_TRUNK_ANGLES_DEG = [20.0, 40.0, 60.0, 80.0, 160.0, 180.0, 200.0, 220.0]  # 4 water + 4 HV, clear of 135 deg bay
BAY_9MW_AZIMUTH_DEG = 135.0
BAY_9MW_Y_CENTERS = [700.0, 1100.0, 1500.0, 1900.0, 2300.0]
FAN_Y_CENTERS = [800.0, 1600.0, 2400.0]
FAN_DUCT_INDICES = [0, 1, 3, 4, 7, 8, 10, 11]  # 8 ducts x 3 bays = 24 blower housings
RISER_Y_CENTERS = [780.0, 1180.0, 1580.0, 1980.0, 2380.0]  # Civic, Market, Middle, Workshop, Far
RISER_ANGLES_DEG = [20.0, 60.0, 160.0, 200.0, 40.0]


def polar_xz(axis_xz, r_m: float, theta_deg: float):
    """Map polar (r, theta_deg) in FreeCAD's +Y-revolved cutaway convention to global (X, Z) m."""
    th = math.radians(theta_deg)
    return axis_xz[0] + r_m * math.cos(th), axis_xz[1] - r_m * math.sin(th)


def _place_from_local_x(shape, axis_xz, theta_deg: float):
    """Rotate a shape built along +X at (0, y, 0) by +theta_deg around +Y and translate to axis_xz."""
    s = shape.copy()
    s.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), theta_deg)
    s.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
    return s


def _make_hollow_axial_pipe(x_m: float, z_m: float, y0_m: float, y1_m: float, r_in_m: float, r_out_m: float):
    length_mm = (y1_m - y0_m) * MM
    base = App.Vector(x_m * MM, y0_m * MM, z_m * MM)
    dir_y = App.Vector(0, 1, 0)
    outer = Part.makeCylinder(r_out_m * MM, length_mm, base, dir_y)
    inner = Part.makeCylinder(r_in_m * MM, length_mm, base, dir_y)
    return outer.cut(inner)


def build_notched_cellar_girders(axis_xz):
    """Build 20 cellar ring girders (Y=650..2550, 270 deg) machined with +25 mm duct/trunk bores."""
    proto = make_annular_cylinder(112.05, 117.90, -0.35, 0.35, (0.0, 0.0), angle_deg=270.0)
    cutters = []
    for ang in COOL_DUCT_ANGLES_DEG:
        cx, cz = polar_xz((0.0, 0.0), 116.4, ang)
        cutters.append(Part.makeCylinder((0.65 + 0.025) * MM, 1.2 * MM, App.Vector(cx * MM, -0.6 * MM, cz * MM), App.Vector(0, 1, 0)))
    for ang in UTILITY_TRUNK_ANGLES_DEG:
        cx, cz = polar_xz((0.0, 0.0), 113.5, ang)
        cutters.append(Part.makeCylinder((0.40 + 0.025) * MM, 1.2 * MM, App.Vector(cx * MM, -0.6 * MM, cz * MM), App.Vector(0, 1, 0)))

    proto_notched = proto.cut(checked_compound(cutters, "girder_sleeves"))
    assert proto_notched.isValid() and proto_notched.Volume > 0.0, "Notched girder prototype invalid"

    girders = []
    for yc in range(650, 2600, 100):
        g = proto_notched.copy()
        g.translate(App.Vector(axis_xz[0] * MM, yc * MM, axis_xz[1] * MM))
        girders.append(g)
    return checked_compound(girders, "k0_CellarRingGirders_Notched")


def build_cooling_plenum_and_fans(axis_xz):
    """Build 12 L646 axial cooling ducts (r=116.4 m) and 24 circulation fan housings at Y=800,1600,2400."""
    ducts = []
    for ang in COOL_DUCT_ANGLES_DEG:
        dx, dz = polar_xz(axis_xz, 116.4, ang)
        ducts.append(_make_hollow_axial_pipe(dx, dz, 625.0, 2615.0, 0.61, 0.65))

    fans = []
    for yb in FAN_Y_CENTERS:
        for idx in FAN_DUCT_INDICES:
            ang = COOL_DUCT_ANGLES_DEG[idx]
            fx, fz = polar_xz(axis_xz, 116.4, ang)
            # Annular blower shroud 20 mm clear outside r_pipe=0.65 m (0.67..0.92 m)
            shroud = _make_hollow_axial_pipe(fx, fz, yb - 1.6, yb + 1.6, 0.67, 0.92)
            # Intake/exhaust flange collars (0.67..1.02 m) at both ends
            fl_a = _make_hollow_axial_pipe(fx, fz, yb - 1.85, yb - 1.62, 0.67, 1.02)
            fl_b = _make_hollow_axial_pipe(fx, fz, yb + 1.62, yb + 1.85, 0.67, 1.02)
            fans.append(shroud.fuse(fl_a).fuse(fl_b))

    return checked_compound(ducts, "k0_L646_CoolingPlenumDucts_12x"), checked_compound(fans, "k0_L646_CirculationFans_24x")


def build_utility_trunks_and_risers(axis_xz):
    """Build 4 water/greywater + 4 HV conduits (r=113.5 m) and 5 radial riser manifolds (r=112.05..113.05 m)."""
    solids = []
    for idx, ang in enumerate(UTILITY_TRUNK_ANGLES_DEG):
        tx, tz = polar_xz(axis_xz, 113.5, ang)
        r_in = 0.36 if idx % 2 == 0 else 0.32  # thicker wall on shielded HV conduits
        solids.append(_make_hollow_axial_pipe(tx, tz, 625.0, 2615.0, r_in, 0.40))

    # 5 radial riser manifolds feeding Civic, Market, Middle, Workshop, and Far reaches
    for yr, ang in zip(RISER_Y_CENTERS, RISER_ANGLES_DEG):
        # Strictly within r=112.05..113.05 m (50 mm clear of deck r=112.0 & trunk r_min=113.10)
        riser = Part.makeBox(1.00 * MM, 2.80 * MM, 1.10 * MM, App.Vector(112.05 * MM, (yr - 1.40) * MM, -0.55 * MM))
        solids.append(_place_from_local_x(riser, axis_xz, ang))

    return checked_compound(solids, "k0_UtilityTrunkMains_8x")


def build_9mw_isolation_bays(axis_xz):
    """Build 5 modular 9 MW independent life-support bays (L649) at Y=700, 1100, 1500, 1900, 2300 m."""
    bay_solids = []
    for yc in BAY_9MW_Y_CENTERS:
        # Base skid deck (r = 112.30..112.55, Y = yc +/- 9.6, tan Z = -8.5..+8.5)
        skid = Part.makeBox(0.25 * MM, 19.2 * MM, 17.0 * MM, App.Vector(112.30 * MM, (yc - 9.6) * MM, -8.5 * MM))
        # End structural framing bulkheads (clear of r_max <= 115.05 including corner curvature)
        bh_near = Part.makeBox(2.05 * MM, 0.35 * MM, 16.0 * MM, App.Vector(112.58 * MM, (yc - 9.6) * MM, -8.0 * MM))
        bh_far = Part.makeBox(2.05 * MM, 0.35 * MM, 16.0 * MM, App.Vector(112.58 * MM, (yc + 9.25) * MM, -8.0 * MM))
        bay_parts = [skid, bh_near, bh_far]

        # 4 CO2 scrubber pressure drums along axial bay (r_cyl = 0.82 m, center at r=113.60)
        for z_off in (-6.4, -3.8, 3.8, 6.4):
            drum = Part.makeCylinder(0.82 * MM, 6.4 * MM, App.Vector(113.60 * MM, (yc - 3.2) * MM, z_off * MM), App.Vector(0, 1, 0))
            bay_parts.append(drum)

        # 2 O2 electrolyser skids centered in bay (r = 112.60..114.55, tan Z = -2.2..+2.2)
        for y_off in (-6.8, 1.8):
            elec = Part.makeBox(1.95 * MM, 5.0 * MM, 4.4 * MM, App.Vector(112.60 * MM, (yc + y_off) * MM, -2.2 * MM))
            bay_parts.append(elec)

        # Reserve O2/N2 spherical/cylindrical manifold tanks at bay ends
        for z_off in (-5.6, 5.6):
            res_n = Part.makeCylinder(0.60 * MM, 3.6 * MM, App.Vector(113.55 * MM, (yc - 8.6) * MM, z_off * MM), App.Vector(0, 1, 0))
            res_f = Part.makeCylinder(0.60 * MM, 3.6 * MM, App.Vector(113.55 * MM, (yc + 5.0) * MM, z_off * MM), App.Vector(0, 1, 0))
            bay_parts.extend([res_n, res_f])

        for p in bay_parts:
            bay_solids.append(_place_from_local_x(p, axis_xz, BAY_9MW_AZIMUTH_DEG))

    return checked_compound(bay_solids, "k0_Independent9MW_LifeSupportBays_5x")


def build_axial_lamp_spine_and_rail(axis_xz):
    """Build 2 km axial lamp truss (r<=1.35 m, Y=620..2620) and zero-G transit rail cutaway (r=1.8..2.2, Y=601..2630)."""
    ax_x, ax_z = axis_xz
    spine_parts = []
    # Central luminous core (r=0..0.55 m)
    spine_parts.append(Part.makeCylinder(0.55 * MM, 2000.0 * MM, App.Vector(ax_x * MM, 620.0 * MM, ax_z * MM), App.Vector(0, 1, 0)))
    # 3 longitudinal truss chords at r_orbit = 1.18 m (r_chord = 0.14 m -> max r = 1.32 m < 1.35 m)
    for k in range(3):
        th = math.radians(120.0 * k)
        cx = ax_x + 1.18 * math.cos(th)
        cz = ax_z - 1.18 * math.sin(th)
        spine_parts.append(Part.makeCylinder(0.14 * MM, 2000.0 * MM, App.Vector(cx * MM, 620.0 * MM, cz * MM), App.Vector(0, 1, 0)))
    # 41 annular truss batten rings every 50 m (r = 0.58..1.34 m, clear of core and chords)
    ring_proto = make_annular_cylinder(0.60, 1.34, -0.15, 0.15, (0.0, 0.0), 360.0)
    # Cut chord bores from ring proto so zero self-overlap
    chord_cuts = []
    for k in range(3):
        th = math.radians(120.0 * k)
        chord_cuts.append(Part.makeCylinder(0.15 * MM, 0.5 * MM, App.Vector(1.18 * math.cos(th) * MM, -0.25 * MM, -1.18 * math.sin(th) * MM), App.Vector(0, 1, 0)))
    ring_proto = ring_proto.cut(checked_compound(chord_cuts, "ring_chord_cuts"))
    for yr in range(625, 2620, 50):
        r_copy = ring_proto.copy()
        r_copy.translate(App.Vector(ax_x * MM, yr * MM, ax_z * MM))
        spine_parts.append(r_copy)

    lamp_spine = checked_compound(spine_parts, "k0_AxialLampLine_Spine")
    transit_rail = make_annular_cylinder(1.80, 2.20, 601.0, 2630.0, axis_xz, angle_deg=240.0)
    return lamp_spine, transit_rail


def build_lift_shafts_cabs_and_lobbies(axis_xz):
    """Build 8 hollow U-channel lift shafts (4 near Y=612..618, 4 far Y=2622..2628) and 8 staggered cabs + lobbies with 0 clash."""
    shaft_solids = []
    cab_lobby_solids = []

    near_cab_radii = [25.0, 52.0, 78.0, 102.0]
    far_cab_radii = [102.0, 78.0, 52.0, 25.0]

    for end_idx, (y_center, cab_radii, lobby_y0) in enumerate((
        (615.0, near_cab_radii, 612.10),
        (2625.0, far_cab_radii, 2626.75),
    )):
        # Outer 3.2 m (Y) x 2.6 m (Z) shaft machined into opposing C-channel guide rails
        # Y_outer = [y_center - 1.6, y_center + 1.6], Z_outer = [-1.3, +1.3]
        # Clear channel interior: Y in [y_center - 1.35, y_center + 1.35], Z in [-1.05, +1.05]
        for k in range(4):
            ang = 90.0 * k
            rail_near = Part.makeBox((111.4 - 14.0) * MM, 0.25 * MM, 2.60 * MM, App.Vector(14.0 * MM, (y_center - 1.60) * MM, -1.30 * MM))
            rail_far = Part.makeBox((111.4 - 14.0) * MM, 0.25 * MM, 2.60 * MM, App.Vector(14.0 * MM, (y_center + 1.35) * MM, -1.30 * MM))
            lip_top_a = Part.makeBox((111.4 - 14.0) * MM, 0.45 * MM, 0.22 * MM, App.Vector(14.0 * MM, (y_center - 1.35) * MM, 1.08 * MM))
            lip_top_b = Part.makeBox((111.4 - 14.0) * MM, 0.45 * MM, 0.22 * MM, App.Vector(14.0 * MM, (y_center + 0.90) * MM, 1.08 * MM))
            lip_bot_a = Part.makeBox((111.4 - 14.0) * MM, 0.45 * MM, 0.22 * MM, App.Vector(14.0 * MM, (y_center - 1.35) * MM, -1.30 * MM))
            lip_bot_b = Part.makeBox((111.4 - 14.0) * MM, 0.45 * MM, 0.22 * MM, App.Vector(14.0 * MM, (y_center + 0.90) * MM, -1.30 * MM))
            stop_in = Part.makeBox(0.35 * MM, 2.70 * MM, 2.16 * MM, App.Vector(14.0 * MM, (y_center - 1.35) * MM, -1.08 * MM))
            stop_out = Part.makeBox(0.35 * MM, 2.70 * MM, 2.16 * MM, App.Vector(111.05 * MM, (y_center - 1.35) * MM, -1.08 * MM))

            shaft_frame = checked_compound(
                [rail_near, rail_far, lip_top_a, lip_top_b, lip_bot_a, lip_bot_b, stop_in, stop_out],
                f"shaft_{end_idx}_{k}",
            )
            shaft_solids.append(_place_from_local_x(shaft_frame, axis_xz, ang))

            # Staggered elevator cab strictly inside clear channel (2.2 m Y x 1.7 m Z x 3.6 m radial)
            rc = cab_radii[k]
            cab = Part.makeBox(3.60 * MM, 2.20 * MM, 1.70 * MM, App.Vector((rc - 1.80) * MM, (y_center - 1.10) * MM, -0.85 * MM))
            cab_lobby_solids.append(_place_from_local_x(cab, axis_xz, ang))

            # Street-level boarding lobby alongside shaft (clear of shaft rails Y=+/-1.60 & deck Y>=620)
            lobby = Part.makeBox(2.40 * MM, 1.15 * MM, 2.40 * MM, App.Vector(108.50 * MM, lobby_y0 * MM, -1.20 * MM))
            cab_lobby_solids.append(_place_from_local_x(lobby, axis_xz, ang))

    return checked_compound(shaft_solids, "k0_LiftShafts_8x_NearFar"), checked_compound(cab_lobby_solids, "k0_LiftCabs_And_Lobbies")


def build_hub_isolation_doors(axis_xz):
    """Build L649 pressure bulkhead gates at Y=580.5 m & Y=2659.5 m (r=0..3.15 m, clear of transit rail)."""
    ax_x, ax_z = axis_xz
    doors = []
    for yd in (580.5, 2659.5):
        disc = Part.makeCylinder(3.15 * MM, 0.50 * MM, App.Vector(ax_x * MM, (yd - 0.25) * MM, ax_z * MM), App.Vector(0, 1, 0))
        boss = Part.makeCylinder(1.25 * MM, 0.80 * MM, App.Vector(ax_x * MM, (yd - 0.40) * MM, ax_z * MM), App.Vector(0, 1, 0))
        door = disc.fuse(boss)
        for rk in range(6):
            rib = Part.makeBox(2.90 * MM, 0.70 * MM, 0.22 * MM, App.Vector(0.20 * MM, (yd - 0.35) * MM, -0.11 * MM))
            door = door.fuse(_place_from_local_x(rib, axis_xz, 60.0 * rk))
        doors.append(door)
    return checked_compound(doors, "k0_HubIsolationDoors_NearFar")


def build_f26_to_harbour_air_recovery(manifest: dict):
    """Build 0042:28 / L650 F26-to-Harbour air-recovery manifold at Y=320 m (twin R=2.2 m ducts + Z=-175 m vault)."""
    # Harbour outer wall is r_out = 151.5 m around (0, 0). Start ducts at Z = -156.5 m (radius 156.61 m, >2.9 m clear).
    # Connect cleanly down to Z = -1429.5 m (0.5 m above F26_CompressorHall top face Z=-1430 at (-700, 320, -1450)).
    duct_w = make_tube_polyline(
        [
            (-6.0, 320.0, -156.5),
            (-6.0, 320.0, -175.0),
            (-6.0, 320.0, -240.0),
            (-706.0, 320.0, -1380.0),
            (-706.0, 320.0, -1429.5),
        ],
        2.2,
    )
    duct_e = make_tube_polyline(
        [
            (6.0, 320.0, -156.5),
            (6.0, 320.0, -175.0),
            (6.0, 320.0, -240.0),
            (-694.0, 320.0, -1380.0),
            (-694.0, 320.0, -1429.5),
        ],
        2.2,
    )

    # Z = -175 m isolation valve vault (26 x 14 x 14 m shell hollowed with 2.25 m duct bores so 0 self-clash)
    vault_outer = Part.makeBox(26.0 * MM, 14.0 * MM, 14.0 * MM, App.Vector(-13.0 * MM, 313.0 * MM, -182.0 * MM))
    vault_inner = Part.makeBox(22.0 * MM, 10.0 * MM, 10.0 * MM, App.Vector(-11.0 * MM, 315.0 * MM, -180.0 * MM))
    bore_w = Part.makeCylinder(2.25 * MM, 18.0 * MM, App.Vector(-6.0 * MM, 320.0 * MM, -184.0 * MM), App.Vector(0, 0, 1))
    bore_e = Part.makeCylinder(2.25 * MM, 18.0 * MM, App.Vector(6.0 * MM, 320.0 * MM, -184.0 * MM), App.Vector(0, 0, 1))
    vault_shell = vault_outer.cut(vault_inner).cut(bore_w).cut(bore_e)

    # Two inline isolation valve actuator collars around the ducts inside the vault (bored 2.22 m)
    valves = []
    for vx in (-6.0, 6.0):
        v_body = Part.makeCylinder(2.90 * MM, 4.20 * MM, App.Vector(vx * MM, 320.0 * MM, -177.1 * MM), App.Vector(0, 0, 1))
        v_bore = Part.makeCylinder(2.22 * MM, 5.00 * MM, App.Vector(vx * MM, 320.0 * MM, -177.5 * MM), App.Vector(0, 0, 1))
        valves.append(v_body.cut(v_bore))

    # Top manifold flange collars below Harbour lock (Z = -156.5..-154.0, bored 2.22 m -> outside r_out=151.5 m)
    collars = []
    for vx in (-6.0, 6.0):
        c_body = Part.makeCylinder(2.85 * MM, 2.20 * MM, App.Vector(vx * MM, 320.0 * MM, -156.5 * MM), App.Vector(0, 0, 1))
        c_bore = Part.makeCylinder(2.22 * MM, 3.00 * MM, App.Vector(vx * MM, 320.0 * MM, -157.0 * MM), App.Vector(0, 0, 1))
        collars.append(c_body.cut(c_bore))

    return checked_compound([duct_w, duct_e, vault_shell] + valves + collars, "F26_To_Harbour_AirRecoveryManifold_Y320")


def build_k0_cellar_isolation_document(out_dir: pathlib.Path, manifest: dict = None):
    """Build and export `bagong-k0-cellar-and-isolation-2026-12-16.{FCStd,step}` in 3 groups."""
    if manifest is None:
        manifest = load_manifest()
    out_dir.mkdir(parents=True, exist_ok=True)

    slots = manifest["coordinate_frame"]["drum_slots"]
    k0_axis = tuple(slots[0]["xz_m"])
    barrel = manifest["backed_fea"]["barrel"]
    b_y0, b_y1 = barrel["depth_interval_m"]
    g3_hull = manifest["backed_fea_candidates"]["g3_ring_stiffened_hull"]
    street = manifest["settled_canon"]["drum_interior_street"]
    halls = manifest["settled_canon"]["hub_docks_and_halls"]
    tanks_meta = manifest["backed_fea_candidates"]["f26_compressed_air_tank_farm"]
    dens = manifest["materials_kg_m3"]

    doc = App.newDocument("bagong-k0-cellar-and-isolation-2026-12-16")
    g_shell = doc.addObject("App::DocumentObjectGroup", "01_k0_Shell_And_Notched_Girders")
    g_plenum = doc.addObject("App::DocumentObjectGroup", "02_k0_6m_Cellar_Plenum_Systems")
    g_spine = doc.addObject("App::DocumentObjectGroup", "03_k0_Spine_Lifts_And_F26_Recovery")

    # Group 01
    hull_shape = make_annular_cylinder(barrel["inner_radius_m"], barrel["inner_radius_m"] + g3_hull["skin_thickness_m"], b_y0, b_y1, k0_axis, 240.0)
    deck_shape = make_annular_cylinder(111.5, street["floor_radius_m"], b_y0, b_y1, k0_axis, 270.0)
    girders_shape = build_notched_cellar_girders(k0_axis)

    register_part(doc, g_shell, "k0_G3_Hull_Cutaway", hull_shape, g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", dens["steel_s355"], C_STRUCT)
    register_part(doc, g_shell, "k0_StreetDeck_Cutaway", deck_shape, street["evidence_status"], street["source_ref"], "composite_deck", dens["composite_deck"], C_DECK, 35)
    register_part(doc, g_shell, "k0_CellarRingGirders_Notched", girders_shape, street["evidence_status"], "L646 / 0042:23 (20 notched cellar ring girders)", "steel_s355", dens["steel_s355"], C_GIRDER)

    # Group 02
    ducts_shape, fans_shape = build_cooling_plenum_and_fans(k0_axis)
    trunks_shape = build_utility_trunks_and_risers(k0_axis)
    bays_shape = build_9mw_isolation_bays(k0_axis)

    register_part(doc, g_plenum, "k0_L646_CoolingPlenumDucts_12x", ducts_shape, "SETTLED_CANON", "L646 / 0042:23 (12 axial cellar cooling plenum ducts)", "aluminium_truss", dens["aluminium_truss"], C_COOL)
    register_part(doc, g_plenum, "k0_L646_CirculationFans_24x", fans_shape, "SETTLED_CANON", "L646 / 0042:23 (24 cellar circulation fan blower housings)", "steel_s355", dens["steel_s355"], C_FAN)
    register_part(doc, g_plenum, "k0_UtilityTrunkMains_8x", trunks_shape, "SETTLED_CANON", "L647 / 0042:24 (4 water/greywater + 4 HV mains + 5 risers)", "copper_alloy", dens["copper_alloy"], C_TRUNK)
    register_part(doc, g_plenum, "k0_Independent9MW_LifeSupportBays_5x", bays_shape, "SETTLED_CANON", "L649 / 0042:27 (5 modular 9 MW independent life-support bays)", "steel_s355", dens["steel_s355"], C_BAY9MW)

    # Group 03
    lamp_shape, rail_shape = build_axial_lamp_spine_and_rail(k0_axis)
    shafts_shape, cabs_shape = build_lift_shafts_cabs_and_lobbies(k0_axis)
    doors_shape = build_hub_isolation_doors(k0_axis)
    recovery_shape = build_f26_to_harbour_air_recovery(manifest)

    register_part(doc, g_spine, "k0_AxialLampLine_Spine", lamp_shape, street["evidence_status"], "L211 / k0 2 km axial lamp spine truss", "aluminium_truss", dens["aluminium_truss"], C_LAMP)
    register_part(doc, g_spine, "k0_ZeroG_TransitRail", rail_shape, street["evidence_status"], "L211 / zero-G central transit rail cutaway", "aluminium_truss", dens["aluminium_truss"], C_RAIL, 25)
    register_part(doc, g_spine, "k0_LiftShafts_8x_NearFar", shafts_shape, halls["evidence_status"], halls["source_ref"], "steel_s355", dens["steel_s355"], C_SHAFT)
    register_part(doc, g_spine, "k0_LiftCabs_And_Lobbies", cabs_shape, halls["evidence_status"], halls["source_ref"], "aluminium_truss", dens["aluminium_truss"], C_CAB)
    register_part(doc, g_spine, "k0_HubIsolationDoors_NearFar", doors_shape, "SETTLED_CANON", "L649 / 0042:27 (near & far hub isolation bulkhead gates)", "steel_s355", dens["steel_s355"], C_DOOR)
    register_part(doc, g_spine, "F26_To_Harbour_AirRecoveryManifold_Y320", recovery_shape, tanks_meta["evidence_status"], "L650 / 0042:28 (F26-to-Harbour air recovery ducts & Z=-175 valve vault)", "steel_s355", dens["steel_s355"], C_RECOVERY)

    doc.recompute()
    fcstd_path = out_dir / "bagong-k0-cellar-and-isolation-2026-12-16.FCStd"
    step_path = out_dir / "bagong-k0-cellar-and-isolation-2026-12-16.step"
    doc.saveAs(str(fcstd_path))
    Part.export([o for o in doc.Objects if o.isDerivedFrom("Part::Feature")], str(step_path))
    return doc
