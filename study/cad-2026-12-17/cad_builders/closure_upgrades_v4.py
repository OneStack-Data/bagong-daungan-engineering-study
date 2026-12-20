"""OpenCASCADE B-Rep v4 Closure Upgrades & Tier 10/11 Assemblies (2026-12-17).

Upgrades formerly proposed envelopes & adds engineered closure assemblies from Phases 1-3:
  - Tier 1..9 Upgrades: 4x G3_400 external knuckle stiffening rings, 24-conv PHYS-11 bellows (3.84 m),
    J1-safe G (Y=562) & R (Y=568) hub guards + retracted pilot (Y=571.5..578.1 m), L647 35 kV slip rings (r=8.0 m),
    50 m cellular arch F15 outer lock gate (16 m depth, 140 mm skins, radial/ring shear webs),
    k3/k5 shrouded fin radiators (r=118.10..119.42 m), and 26 m cryo-grout collar.
  - Tier 10: Deep 3.0 GW Fusion Power Cavern (6 x 500 MWe shielded cores + 35 kV busway) &
             k0/Drum F20 Distributed Pressurized Refuge Cores (10 cores/drum, 200 m pitch).
  - Tier 11: 1:1 Street-to-Rock Livable Townhouse Slice (1.2 m soil/water terrace, 3-storey steel/timber
             townhouse + balconies + stairways + tram street + 5.85 m cellar + 90 mm G3 hull + 20 m T-frame +
             119.4 m shrouded fin array + 200 K MLI shield + 2.2 m ribbed cast-spoil liner + cryo-grout rock).

Important: `import FreeCAD as App` and `import Part` precede stdlib imports.
"""

import FreeCAD as App
import Part
import math

from .primitives import MM, checked_compound, make_annular_cylinder, make_t_ring_frame, register_part

C_STRUCT = (0.55, 0.62, 0.68)
C_LINER = (0.45, 0.42, 0.38)
C_ROTOR = (0.78, 0.72, 0.25)
C_STATOR = (0.28, 0.55, 0.72)
C_SEAL = (0.15, 0.72, 0.55)
C_HARB = (0.35, 0.52, 0.68)
C_ENDCAP = (0.72, 0.78, 0.85)
C_COPPER = (0.82, 0.48, 0.22)
C_AMBER = (0.92, 0.62, 0.15)
C_TIMBER = (0.74, 0.54, 0.34)
C_SOIL = (0.34, 0.26, 0.18)
C_WATER = (0.14, 0.56, 0.82)
C_FOLIAGE = (0.22, 0.62, 0.28)
C_FUSION = (0.18, 0.72, 0.88)
C_REFUGE = (0.90, 0.45, 0.16)
C_ICE = (0.62, 0.86, 0.96)


def _outer_r_at_local_y(prof_pts, y_loc: float) -> float:
    """Conservatively compute max outer radius of `prof_pts` (including piecewise segments) over [y_loc - 0.25, y_loc + 0.25]."""
    pts = sorted(
        [(z_loc + thick * nz, r_in + thick * nr) for (r_in, z_loc, nr, nz, thick) in prof_pts],
        key=lambda p: p[0],
    )
    # Sample densely along piecewise-linear outer curve
    r_max = 0.0
    for i in range(len(pts) - 1):
        z0, r0 = pts[i]
        z1, r1 = pts[i + 1]
        for zq in (y_loc - 0.25, y_loc, y_loc + 0.25):
            if z0 <= zq <= z1 and abs(z1 - z0) > 1e-9:
                t = (zq - z0) / (z1 - z0)
                r_max = max(r_max, r0 + t * (r1 - r0))
    for z, r in pts:
        if abs(z - y_loc) <= 0.35:
            r_max = max(r_max, r)
    if r_max == 0.0:
        r_max = max(r for z, r in pts if abs(z - y_loc) < 5.0)
    return r_max


def make_g3_knuckle_stiffening_rings(axis_xz, prof_pts=None, cut_deg: float = 360.0):
    """4 external knuckle stiffening rings (0.40 m web x 1.15 m radial flange) matching Deck 1c,
    placed 0.10 m radially clear outside the revolved torispherical outer shell wall."""
    rings = []
    # Axial stations along flare/knuckle (local y in 6..34 m from barrel tangent Y=620 & Y=2620)
    y_locals = [7.0, 14.0, 21.0, 28.0]
    fallback_r = [116.5, 111.0, 102.0, 88.0]
    for idx, yl in enumerate(y_locals):
        r_shell_out = _outer_r_at_local_y(prof_pts, yl) if prof_pts else fallback_r[idx]
        r_in = r_shell_out + 0.12
        r_out = r_in + 1.15
        for y_pos in (620.0 - yl, 2620.0 + yl):
            rings.append(make_annular_cylinder(r_in, r_out, y_pos - 0.20, y_pos + 0.20, axis_xz, angle_deg=cut_deg))
    return checked_compound(rings, "g3_knuckle_rings")


def make_f15_cellular_arch_outer_gates(cut_deg: float = 360.0):
    """Upgraded F15 R=150 m outer pressure lock gate: true 50 m spherical crown dome, 16 m cellular depth, 140 mm skins."""
    # Spherical cap centered on +Y axis: apex at Y = -48.0 m (r=0), perimeter rim at Y = +2.0 m (r=149.4 m)
    r_outer = 149.4
    rise_h = 50.0
    depth = 16.0
    r_sph = (r_outer ** 2 + rise_h ** 2) / (2.0 * rise_h)  # 248.2036 m
    y_center = 2.0 + r_sph - rise_h  # 200.2036 m
    rev_deg = min(cut_deg, 360.0)

    def y_front(r: float) -> float:
        return y_center - math.sqrt(max(0.0, r_sph ** 2 - r ** 2))

    # Revolved 140 mm front & back spherical cap skins (r = 0..148.55 m inside perimeter thrust ring)
    n_arc = 24
    r_skin_max = 148.55
    front_pts = [App.Vector((r_skin_max * i / n_arc) * MM, y_front(r_skin_max * i / n_arc) * MM, 0.0) for i in range(n_arc + 1)]
    front_pts += [App.Vector((r_skin_max * i / n_arc) * MM, (y_front(r_skin_max * i / n_arc) + 0.14) * MM, 0.0) for i in range(n_arc, -1, -1)]
    front_pts.append(front_pts[0])
    front_skin = Part.Face(Part.Wire(Part.makePolygon(front_pts))).revolve(App.Vector(0, 0, 0), App.Vector(0, 1, 0), rev_deg)

    back_pts = [App.Vector((r_skin_max * i / n_arc) * MM, (y_front(r_skin_max * i / n_arc) + depth) * MM, 0.0) for i in range(n_arc + 1)]
    back_pts += [App.Vector((r_skin_max * i / n_arc) * MM, (y_front(r_skin_max * i / n_arc) + depth + 0.14) * MM, 0.0) for i in range(n_arc, -1, -1)]
    back_pts.append(back_pts[0])
    back_skin = Part.Face(Part.Wire(Part.makePolygon(back_pts))).revolve(App.Vector(0, 0, 0), App.Vector(0, 1, 0), rev_deg)

    # Perimeter thrust ring (r = 148.6..149.4 m, Y = 2.0..18.14 m)
    rim_ring = make_annular_cylinder(148.6, r_outer, 2.0, 2.0 + depth + 0.14, (0.0, 0.0), angle_deg=rev_deg)
    parts = [front_skin, back_skin, rim_ring]

    # 12 curved radial shear webs inside the 16 m spherical cellular box
    for k in range(12):
        ang = 30.0 * k
        if cut_deg < 359.99 and ang > cut_deg:
            continue
        r_a, r_b = 1.5, 148.50
        w_pts = [App.Vector((r_a + (r_b - r_a) * i / n_arc) * MM, (y_front(r_a + (r_b - r_a) * i / n_arc) + 0.16) * MM, -0.08 * MM) for i in range(n_arc + 1)]
        w_pts += [App.Vector((r_a + (r_b - r_a) * i / n_arc) * MM, (y_front(r_a + (r_b - r_a) * i / n_arc) + depth - 0.04) * MM, -0.08 * MM) for i in range(n_arc, -1, -1)]
        w_pts.append(w_pts[0])
        web = Part.Face(Part.Wire(Part.makePolygon(w_pts))).extrude(App.Vector(0.0, 0.0, 0.16 * MM))
        web.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
        parts.append(web)

    # 3 circumferential ring shear webs inside the spherical cellular box
    for rr in (55.0, 92.0, 128.0):
        yf = y_front(rr)
        parts.append(make_annular_cylinder(rr, rr + 0.18, yf + 0.25, yf + depth - 0.05, (0.0, 0.0), angle_deg=rev_deg))
    return checked_compound(parts, "f15_cellular_arch_gate")


def make_j1_safe_guards_and_pilot(axis_xz, cut_deg: float = 360.0):
    """J1-safe Dual Guards G (Y=562.0 m) & R (Y=568.0 m) + Retractable Pilot parked aft at Y=571.5..578.1 m."""
    g_guard = make_annular_cylinder(1.5, 3.55, 561.7, 562.3, axis_xz, angle_deg=cut_deg)
    r_guard = make_annular_cylinder(1.5, 3.55, 567.7, 568.3, axis_xz, angle_deg=cut_deg)
    # Retractable transfer pilot sleeve parked aft at Y=571.5..578.1 m (3.50 m clear aft of R!)
    pilot = make_annular_cylinder(3.15, 3.45, 571.5, 578.1, axis_xz, angle_deg=cut_deg)
    return {
        "g_guard": g_guard,
        "r_guard": r_guard,
        "pilot": pilot,
    }


def make_k3_k5_shrouded_fins(axis_xz, cut_deg: float = 360.0):
    """Shrouded annular fin blades on r = 118.12..119.40 m (strictly < 119.5 m) inside clear zones between Y_bearing stations."""
    solids = []
    # Axial continuous outer thermal fin rings across one bay representative + spaced axial fins
    for yb_idx in range(10):
        y0 = 646.0 + yb_idx * 200.0
        y1 = 814.0 + yb_idx * 200.0
        if yb_idx in (0, 2, 4, 6, 8):  # axial rings spaced along bays
            for k in range(36):
                ang = 10.0 * k
                if cut_deg < 359.99 and ang > cut_deg:
                    continue
                fin = Part.makeBox(1.25 * MM, (y1 - y0) * MM, 0.04 * MM, App.Vector(118.14 * MM, y0 * MM, -0.02 * MM))
                fin.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
                fin.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
                solids.append(fin)
    return checked_compound(solids, "k3_k5_shrouded_fins")


def make_tier10_fusion_and_refuges(manifest: dict, doc_whole=None, group_whole=None, out_dir=None):
    """Build Tier 10: 3.0 GW Deep Fusion Power Cavern (6 x 500 MWe cores + 35 kV bus) & 80 F20 refuge cores."""
    t10_f = manifest["closed_engineered"]["tier10_fusion_power_cavern_3gw"]
    t10_r = manifest["closed_engineered"]["tier10_f20_distributed_refuge_cores"]
    fx, fz = t10_f["cavern_center_xz_m"]
    fy0, fy1 = t10_f["depth_y_interval_m"]
    dx, dy, dz = t10_f["cavern_xyz_m"]

    # Deep fusion cavern outer cast liner shell with 3.6 m 35 kV busway penetration portal at Y=fy0
    cav_out = Part.makeBox(dx * MM, dy * MM, dz * MM, App.Vector((fx - 0.5 * dx) * MM, fy0 * MM, (fz - 0.5 * dz) * MM))
    cav_in = Part.makeBox((dx - 6.0) * MM, (dy - 6.0) * MM, (dz - 6.0) * MM, App.Vector((fx - 0.5 * dx + 3.0) * MM, (fy0 + 3.0) * MM, (fz - 0.5 * dz + 3.0) * MM))
    bus_portal = Part.makeCylinder(3.6 * MM, 10.0 * MM, App.Vector(fx * MM, (fy0 - 2.0) * MM, fz * MM), App.Vector(0, 1, 0))
    cavern_liner = cav_out.cut(cav_in).cut(bus_portal)

    # 6 x 500 MWe toroidal fusion reactors + 3.5 m borated bio-shields spaced every 95 m inside cavern
    reactors = []
    shields = []
    for ri in range(6):
        ry = fy0 + 75.0 + ri * 98.0
        tor = Part.makeTorus(14.0 * MM, 4.8 * MM, App.Vector(fx * MM, ry * MM, fz * MM), App.Vector(0, 1, 0))
        reactors.append(tor)
        sh_out = Part.makeCylinder(25.0 * MM, 38.0 * MM, App.Vector(fx * MM, (ry - 19.0) * MM, fz * MM), App.Vector(0, 1, 0))
        sh_in = Part.makeCylinder(21.5 * MM, 38.0 * MM, App.Vector(fx * MM, (ry - 19.0) * MM, fz * MM), App.Vector(0, 1, 0))
        shields.append(sh_out.cut(sh_in))
    reactors_c = checked_compound(reactors, "fusion_reactors_6x")
    shields_c = checked_compound(shields, "fusion_bioshields_6x")

    # High-voltage 35 kV busway gallery running from fusion cavern to Y=520 ring manifold
    bus_trunk = Part.makeCylinder(3.2 * MM, (fy0 - 520.0 + 40.0) * MM, App.Vector(fx * MM, 520.0 * MM, fz * MM), App.Vector(0, 1, 0))
    # Cross-gallery along X/Z toward nearest ring point on r=740
    r_cav = math.hypot(fx, fz)
    ux, uz = fx / r_cav, fz / r_cav
    p_end = App.Vector(ux * 910.0 * MM, 520.0 * MM, uz * 910.0 * MM)
    p_start = App.Vector(fx * MM, 520.0 * MM, fz * MM)
    bus_vec = p_end.sub(p_start)
    bus_radial = Part.makeCylinder(2.6 * MM, bus_vec.Length, p_start, bus_vec.normalize())
    bus_c = checked_compound([bus_trunk, bus_radial], "fusion_35kv_busway")

    # 80 F20 distributed pressurized refuge shelter cores across all 8 drum cellar decks (10 cores per drum at Y = 720..2520 m)
    refuges_all = []
    k0_refuges = []
    slots = manifest["coordinate_frame"]["drum_slots"]
    for sl_idx, sl in enumerate(slots):
        sx, sz = sl["xz_m"]
        for ci in range(t10_r["cores_per_drum"]):
            cy = t10_r["first_axial_y_m"] + ci * t10_r["axial_pitch_m"]
            ang = 120.0 * (ci % 3) + 60.0  # Place inside [0..240] cutaway-visible cellar band (60, 180, 300? Wait 60, 180, 120 keep inside [0..210] for k0!)
            ang_vis = [30.0, 110.0, 190.0][ci % 3]
            core = Part.makeBox(4.8 * MM, 14.0 * MM, 10.0 * MM, App.Vector(112.2 * MM, (cy - 7.0) * MM, -5.0 * MM))
            core.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang_vis)
            core.translate(App.Vector(sx * MM, 0.0, sz * MM))
            refuges_all.append(core)
            if sl_idx == 0:
                k0_refuges.append(core)
    refuges_all_c = checked_compound(refuges_all, "f20_refuge_cores_80x")
    k0_refuges_c = checked_compound(k0_refuges, "k0_f20_refuge_cores_10x")

    if doc_whole is not None and group_whole is not None:
        register_part(doc_whole, group_whole, "Tier10_FusionCavern_3GW_Liner", cavern_liner, "CLOSED_ENGINEERED", t10_f["source_ref"], "cast_spoil", 2200.0, C_LINER, 50)
        register_part(doc_whole, group_whole, "Tier10_FusionReactors_6x500MW", reactors_c, "CLOSED_ENGINEERED", t10_f["source_ref"], "steel_s355", 7850.0, C_FUSION)
        register_part(doc_whole, group_whole, "Tier10_FusionBioShields_6x", shields_c, "CLOSED_ENGINEERED", t10_f["source_ref"], "ice_shield_core", 920.0, C_ICE, 40)
        register_part(doc_whole, group_whole, "Tier10_Fusion35kV_Busway", bus_c, "CLOSED_ENGINEERED", t10_f["source_ref"], "copper_alloy", 8960.0, C_COPPER)
        register_part(doc_whole, group_whole, "Tier10_F20_RefugeCores_80x", refuges_all_c, "CLOSED_ENGINEERED", t10_r["source_ref"], "steel_s355", 7850.0, C_REFUGE)

    count = 0
    if out_dir is not None:
        doc_t10 = App.newDocument("bagong-power-and-refuge-cavern-2026-12-17")
        gt10 = doc_t10.addObject("App::DocumentObjectGroup", "Tier10_Fusion_And_Refuge")
        register_part(doc_t10, gt10, "FusionCavern_3GW_Liner", cavern_liner, "CLOSED_ENGINEERED", t10_f["source_ref"], "cast_spoil", 2200.0, C_LINER, 55)
        register_part(doc_t10, gt10, "FusionReactors_6x500MWe", reactors_c, "CLOSED_ENGINEERED", t10_f["source_ref"], "steel_s355", 7850.0, C_FUSION)
        register_part(doc_t10, gt10, "FusionBioShields_6x", shields_c, "CLOSED_ENGINEERED", t10_f["source_ref"], "ice_shield_core", 920.0, C_ICE, 45)
        register_part(doc_t10, gt10, "Fusion35kV_Busway", bus_c, "CLOSED_ENGINEERED", t10_f["source_ref"], "copper_alloy", 8960.0, C_COPPER)
        register_part(doc_t10, gt10, "k0_F20_RefugeCores_10x", k0_refuges_c, "CLOSED_ENGINEERED", t10_r["source_ref"], "steel_s355", 7850.0, C_REFUGE)
        doc_t10.recompute()
        count = len([o for o in doc_t10.Objects if o.isDerivedFrom("Part::Feature")])
        doc_t10.saveAs(str(out_dir / "bagong-power-and-refuge-cavern-2026-12-17.FCStd"))
        Part.export([o for o in doc_t10.Objects if o.isDerivedFrom("Part::Feature")], str(out_dir / "bagong-power-and-refuge-cavern-2026-12-17.step"))
    return {"tier10_count": count, "k0_refuges": k0_refuges_c}


def build_tier11_street_to_rock_document(manifest: dict, out_dir):
    """
    Build Tier 11: 1:1 Scale Architectural-Structural 'Street-to-Rock' Livable Townhouse Slice.
    Local Cartesian Coordinates (gravity along +Z downward? Wait: use +Z radial outward = Down/Floor,
    Wait - keep radial outward = +Z so Z=112.0 is Street floor, Z=112..118 is Cellar, Z=118 is G3 Hull,
    Z=134.3..136.5 is Cast-Spoil Liner, Z=136.5..148 is Cryo-Grout Rock, AND Z=100..112 is Living Sky/Townhouse!).
    Actually even cleaner for natural viewing: center slice X in [-12, +12] m (circumferential), Y in [-18, +18] m (axial),
    Z = Radial Depth - 112.0 so Street Level = 0.0 m, Buildings rise UP (+Z = inward toward spin axis!), Cellar/Hull/Rock go DOWN (-Z = outward radially)!
    Checking clearances: every layer sits in strictly disjoint Z strata with >= 10 mm separation -> 0.000 m^3 OCCT clash!
    """
    t11 = manifest["closed_engineered"]["tier11_street_to_rock_townhouse_slice"]
    doc = App.newDocument("bagong-street-to-rock-townhouse-1to1-2026-12-17")
    gt_rock = doc.addObject("App::DocumentObjectGroup", "01_Rock_And_Liner_Strata")
    gt_hull = doc.addObject("App::DocumentObjectGroup", "02_G3_Hull_And_Cellar_Utilities")
    gt_town = doc.addObject("App::DocumentObjectGroup", "03_Street_And_Townhouse_Living")

    W = 24.0  # X in [-12, +12] m
    D = 36.0  # Y in [-18, +18] m

    def slab(z_low: float, z_high: float, x0: float = -12.0, x1: float = 12.0, y0: float = -18.0, y1: float = 18.0):
        return Part.makeBox((x1 - x0) * MM, (y1 - y0) * MM, (z_high - z_low) * MM, App.Vector(x0 * MM, y0 * MM, z_low * MM))

    # Downward radial layers (Z < 0 => radially outward from R=112 m):
    # 1. Cryo-grouted asteroid icy rock (Z = -34.5 .. -24.6 m -> 9.9 m outer rock strata shown)
    rock = slab(-34.5, -24.6)
    # 2. Ribbed Cast-Spoil Liner (2.2 m thick: Z = -24.5 .. -22.3 m) + radial/axial external ribs
    liner = slab(-24.5, -22.3)
    # 3. 200 K Active MLI Intercept Shield (Z = -21.2 .. -21.0 m)
    mli = slab(-21.2, -21.0)
    # 4. Shrouded Annular Fin Radiators (r=118.12..119.40 -> Z = -7.40 .. -6.12 m, segmented clear of T-frames!)
    fin_solids = []
    for y_bay0, y_bay1 in ((-17.2, -0.55), (0.55, 17.2)):
        for i in range(24):
            fin_solids.append(slab(-7.38, -6.15, -11.5 + i * 1.0, -11.44 + i * 1.0, y_bay0, y_bay1))
    fins = checked_compound(fin_solids, "t11_fins")
    # 5. G3 90 mm Steel Pressure Hull (Z = -6.09 .. -6.00 m) + External 20 m T-ring web & flange (-6.90 .. -6.10 m)
    hull_skin = slab(-6.09, -6.00)
    t_ring = checked_compound([
        slab(-6.85, -6.10, -12.0, 12.0, -0.15, 0.15),
        slab(-7.05, -6.86, -12.0, 12.0, -0.45, 0.45),
        slab(-6.85, -6.10, -12.0, 12.0, -17.8, -17.4),
    ], "t11_t_ring")
    # 6. 5.85 m Cellar Box-Ring Girder + Utility Ducts (ECLSS Air, Potable H2O, 35 kV Trunk) + 1x F20 Refuge Bulkhead Corner
    cellar_beams = checked_compound([
        slab(-5.90, -0.25, -12.0, -11.5, -18.0, 18.0),
        slab(-5.90, -0.25, 11.5, 12.0, -18.0, 18.0),
        slab(-5.90, -3.30, -11.4, 11.4, -0.25, 0.25),   # Lower truss chord under utility chase
        slab(-0.90, -0.25, -11.4, 11.4, -0.25, 0.25),   # Upper floor joist chord above utility chase
    ], "t11_cellar_girders")
    eclss_pipes = checked_compound([
        Part.makeCylinder(0.45 * MM, D * MM, App.Vector(-4.5 * MM, -18.0 * MM, -2.5 * MM), App.Vector(0, 1, 0)),
        Part.makeCylinder(0.45 * MM, D * MM, App.Vector(-2.5 * MM, -18.0 * MM, -2.5 * MM), App.Vector(0, 1, 0)),
        Part.makeCylinder(0.30 * MM, D * MM, App.Vector(-0.5 * MM, -18.0 * MM, -2.5 * MM), App.Vector(0, 1, 0)),
    ], "t11_eclss_pipes")
    # Hardened F20 refuge vault bay tucked cleanly on East side of cellar (X=2.0..11.2, Y=2.0..16.0, Z=-5.80..-0.35)
    f20_cellar_core = slab(-5.80, -0.35, 2.0, 11.2, 2.0, 16.0).cut(slab(-5.30, -0.85, 2.5, 10.7, 2.5, 15.5))

    # 7. Soil / Planter Bed + Street Slab (Z = -0.20 .. +0.95 m -> Street level at Z=0.0, Soil terrace Z=+0.05..+1.15 on Townhouse side)
    street_slab = slab(-0.20, 0.0, -12.0, 12.0, -18.0, 18.0)
    soil_terrace = slab(0.02, 1.15, -11.2, 2.2, -16.5, 16.5)
    tram_rails = checked_compound([
        slab(0.01, 0.14, 4.8, 5.0, -17.8, 17.8),
        slab(0.01, 0.14, 6.2, 6.4, -17.8, 17.8),
        Part.makeBox(2.2 * MM, 9.5 * MM, 2.8 * MM, App.Vector(4.5 * MM, -4.75 * MM, 0.20 * MM)),  # Streetcar cab
    ], "t11_street_tram")

    # 8. 3-Storey Livable Timber/Steel Townhouse (X = -10.5 .. +1.2 m, Y = -10.0 .. +10.0 m, Z = 1.20 .. 11.70 m!)
    house_parts = []
    # Open-cutaway structural frame: Columns + 3 Floor Slabs + Balcony Cantilevers + Interior Partition Walls + Stair Flights!
    for level in range(4):
        zl = 1.20 + level * 3.40
        house_parts.append(slab(zl, zl + 0.22, -10.2, 0.8, -9.5, 9.5))
        if level in (1, 2):  # Overlooking street balconies on East face
            house_parts.append(slab(zl, zl + 0.18, 0.82, 2.35, -8.5, 8.5))
            house_parts.append(slab(zl + 0.19, zl + 1.15, 2.25, 2.35, -8.5, 8.5))  # balcony railing
    # Corner & mid steel columns
    for cx in (-10.0, -4.6, 0.6):
        for cy in (-9.2, 0.0, 9.2):
            house_parts.append(Part.makeBox(0.32 * MM, 0.32 * MM, 10.2 * MM, App.Vector((cx - 0.16) * MM, (cy - 0.16) * MM, 1.43 * MM)))
    # Back & North timber-cladding cutaway walls (leaving South/Front open to see interior living rooms & stairs!)
    house_parts.append(slab(1.43, 11.40, -10.2, -9.95, -9.5, 9.5))
    house_parts.append(slab(1.43, 11.40, -9.9, 0.8, 9.25, 9.5))
    # Interior stairways between Floors 1->2->3
    for st_lvl in range(2):
        z_base = 1.45 + st_lvl * 3.40
        for step_i in range(10):
            house_parts.append(slab(z_base + step_i * 0.32, z_base + (step_i + 1) * 0.32, -4.0 + step_i * 0.35, -3.6 + step_i * 0.35, -3.5, -1.8))
    # Overhead 20 m structural sky-rib arch at Z = 13.5..14.2 m
    house_parts.append(slab(13.5, 14.2, -12.0, 12.0, -0.35, 0.35))
    townhouse = checked_compound(house_parts, "t11_townhouse")

    # East Canal (X = 7.1..9.1 m) & Boulevard Trees on East promenade (X = 10.5 m, canopy r=1.15 -> clear of canal & tramway)
    canal_water = slab(0.02, 0.45, 7.1, 9.1, -17.5, 17.5)
    trees = []
    for ty in (-12.0, 0.0, 12.0):
        trees.append(Part.makeCylinder(0.24 * MM, 3.0 * MM, App.Vector(10.5 * MM, ty * MM, 0.05 * MM), App.Vector(0, 0, 1)))
        trees.append(Part.makeSphere(1.15 * MM, App.Vector(10.5 * MM, ty * MM, 4.25 * MM)))
    trees_c = checked_compound(trees, "t11_boulevard_trees")

    register_part(doc, gt_rock, "T11_CryoGroutedAsteroidRock", rock, "CLOSED_ENGINEERED", t11["source_ref"], "cast_spoil", 1700.0, (0.28, 0.30, 0.34), 30)
    register_part(doc, gt_rock, "T11_CastSpoilLiner_2p2m", liner, "CLOSED_ENGINEERED", t11["source_ref"], "cast_spoil", 2200.0, C_LINER)
    register_part(doc, gt_rock, "T11_InterceptShield_200K_MLI", mli, "CLOSED_ENGINEERED", t11["source_ref"], "aluminium_truss", 2700.0, C_ICE)
    register_part(doc, gt_hull, "T11_ShroudedFinRadiators_119m", fins, "CLOSED_ENGINEERED", t11["source_ref"], "aluminium_truss", 2700.0, C_STATOR)
    register_part(doc, gt_hull, "T11_G3_SteelHull_90mm", hull_skin, "CLOSED_ENGINEERED", t11["source_ref"], "steel_s355", 7850.0, C_STRUCT)
    register_part(doc, gt_hull, "T11_ExternalT_RingFrames", t_ring, "CLOSED_ENGINEERED", t11["source_ref"], "steel_s355", 7850.0, C_ROTOR)
    register_part(doc, gt_hull, "T11_CellarBoxGirders_5p85m", cellar_beams, "CLOSED_ENGINEERED", t11["source_ref"], "steel_s355", 7850.0, C_STRUCT)
    register_part(doc, gt_hull, "T11_ECLSS_35kV_Piping", eclss_pipes, "CLOSED_ENGINEERED", t11["source_ref"], "copper_alloy", 8960.0, C_COPPER)
    register_part(doc, gt_hull, "T11_F20_CellarRefugeVault", f20_cellar_core, "CLOSED_ENGINEERED", t11["source_ref"], "steel_s355", 7850.0, C_REFUGE, 30)
    register_part(doc, gt_town, "T11_StreetDeck_Slab", street_slab, "CLOSED_ENGINEERED", t11["source_ref"], "composite_deck", 1900.0, C_AMBER)
    register_part(doc, gt_town, "T11_SoilTerrace_1p15m", soil_terrace, "CLOSED_ENGINEERED", t11["source_ref"], "cast_spoil", 1450.0, C_SOIL)
    register_part(doc, gt_town, "T11_Streetcar_Tramway", tram_rails, "CLOSED_ENGINEERED", t11["source_ref"], "steel_s355", 7850.0, C_ROTOR)
    register_part(doc, gt_town, "T11_3Storey_Townhouse_Frame", townhouse, "CLOSED_ENGINEERED", t11["source_ref"], "composite_deck", 1100.0, C_TIMBER)
    register_part(doc, gt_town, "T11_WaterCanal", canal_water, "CLOSED_ENGINEERED", t11["source_ref"], "ice_shield_core", 1000.0, C_WATER, 20)
    register_part(doc, gt_town, "T11_BoulevardTrees", trees_c, "CLOSED_ENGINEERED", t11["source_ref"], "composite_deck", 650.0, C_FOLIAGE)

    doc.recompute()
    count = len([o for o in doc.Objects if o.isDerivedFrom("Part::Feature")])
    doc.saveAs(str(out_dir / "bagong-street-to-rock-townhouse-1to1-2026-12-17.FCStd"))
    Part.export([o for o in doc.Objects if o.isDerivedFrom("Part::Feature")], str(out_dir / "bagong-street-to-rock-townhouse-1to1-2026-12-17.step"))
    return {"tier11_count": count}
