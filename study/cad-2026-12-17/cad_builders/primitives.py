"""OpenCASCADE B-Rep primitive and structural subassembly constructors for Bagong Daungan.

Important: `import FreeCAD as App` and `import Part` precede stdlib imports because FreeCAD's
`Init.py` clears module globals when initialized from standalone Python.
"""

import FreeCAD as App
import Part
import json
import math
import pathlib

HERE = pathlib.Path(__file__).resolve().parent.parent
MM = 1000.0


def load_manifest() -> dict:
    return json.loads((HERE / "bagong_cad_manifest.json").read_text(encoding="utf-8"))


def register_part(
    doc,
    group,
    name: str,
    shape,
    status: str,
    source_ref: str,
    material: str = "steel_s355",
    density_kg_m3: float = 7850.0,
    rgb=None,
    transparency: int = 0,
):
    """Attach solid to FreeCAD doc/group with full provenance & computed physical properties."""
    assert shape.isValid(), f"Invalid B-Rep solid generated for {name}"
    assert shape.Volume > 0.0, f"Zero/negative volume solid for {name}: {shape.Volume}"
    vol_m3 = float(shape.Volume) / 1.0e9
    mass_t = vol_m3 * float(density_kg_m3) / 1000.0

    obj = doc.addObject("Part::Feature", name)
    obj.Shape = shape
    obj.addProperty("App::PropertyString", "EvidenceStatus", "Provenance")
    obj.EvidenceStatus = status
    obj.addProperty("App::PropertyString", "SourceRef", "Provenance")
    obj.SourceRef = source_ref
    obj.addProperty("App::PropertyString", "Material", "Engineering")
    obj.Material = material
    obj.addProperty("App::PropertyFloat", "Density_kg_m3", "Engineering")
    obj.Density_kg_m3 = float(density_kg_m3)
    obj.addProperty("App::PropertyFloat", "Volume_m3", "Engineering")
    obj.Volume_m3 = vol_m3
    obj.addProperty("App::PropertyFloat", "Mass_t", "Engineering")
    obj.Mass_t = mass_t

    if App.GuiUp and getattr(obj, "ViewObject", None) is not None:
        if rgb is not None:
            obj.ViewObject.ShapeColor = rgb
        obj.ViewObject.Transparency = transparency
    group.addObject(obj)
    return obj


def checked_compound(solids, name: str):
    for idx, s in enumerate(solids):
        assert s.isValid(), f"Invalid sub-solid {idx} in {name}"
        assert s.Volume > 0.0, f"Zero-volume sub-solid {idx} in {name}: {s.Volume}"
    return Part.makeCompound(solids)


def make_annular_cylinder(
    r_in_m: float,
    r_out_m: float,
    y0_m: float,
    y1_m: float,
    axis_xz=(0.0, 0.0),
    angle_deg: float = 360.0,
):
    ax_x, ax_z = axis_xz
    length = y1_m - y0_m
    base = App.Vector(ax_x * MM, y0_m * MM, ax_z * MM)
    dir_y = App.Vector(0, 1, 0)
    if angle_deg >= 359.99:
        outer = Part.makeCylinder(r_out_m * MM, length * MM, base, dir_y)
        inner = Part.makeCylinder(r_in_m * MM, length * MM, base, dir_y)
        return outer.cut(inner)
    p1 = App.Vector((ax_x + r_in_m) * MM, y0_m * MM, ax_z * MM)
    p2 = App.Vector((ax_x + r_out_m) * MM, y0_m * MM, ax_z * MM)
    p3 = App.Vector((ax_x + r_out_m) * MM, y1_m * MM, ax_z * MM)
    p4 = App.Vector((ax_x + r_in_m) * MM, y1_m * MM, ax_z * MM)
    face = Part.Face(Part.makePolygon([p1, p2, p3, p4, p1]))
    return face.revolve(App.Vector(ax_x * MM, 0.0, ax_z * MM), dir_y, angle_deg)


def make_revolved_profile_solid(rz_loop_m, axis_xz=(0.0, 0.0), angle_deg: float = 360.0):
    """Revolve any closed (r, y) cross-section polygon about axis (ax_x, Y, ax_z)."""
    ax_x, ax_z = axis_xz
    vecs = [App.Vector((ax_x + r) * MM, y * MM, ax_z * MM) for r, y in rz_loop_m]
    if (vecs[0] - vecs[-1]).Length > 1e-3:
        vecs.append(vecs[0])
    face = Part.Face(Part.makePolygon(vecs))
    return face.revolve(App.Vector(ax_x * MM, 0.0, ax_z * MM), App.Vector(0, 1, 0), angle_deg)


def make_t_ring_frame(
    r_base_m: float,
    y_center_m: float,
    web_w_m: float = 0.50,
    total_h_m: float = 0.80,
    flange_w_m: float = 1.00,
    flange_t_m: float = 0.15,
    axis_xz=(0.0, 0.0),
    angle_deg: float = 360.0,
):
    """Build a monolithic external T-section stiffener ring via a single revolved polygon."""
    hw = 0.5 * web_w_m
    hf = 0.5 * flange_w_m
    r_neck = r_base_m + (total_h_m - flange_t_m)
    r_top = r_base_m + total_h_m
    pts = [
        (r_base_m, y_center_m - hw),
        (r_base_m, y_center_m + hw),
        (r_neck, y_center_m + hw),
        (r_neck, y_center_m + hf),
        (r_top, y_center_m + hf),
        (r_top, y_center_m - hf),
        (r_neck, y_center_m - hf),
        (r_neck, y_center_m - hw),
    ]
    return make_revolved_profile_solid(pts, axis_xz=axis_xz, angle_deg=angle_deg)


def make_bellows_sleeve(
    r_in_m: float,
    wall_t_m: float,
    convolution_amp_m: float,
    n_conv: int,
    y0_m: float,
    y1_m: float,
    axis_xz=(0.0, 0.0),
    angle_deg: float = 360.0,
):
    """Revolve an axial N-convolution corrugated bellows carrier sleeve."""
    length = y1_m - y0_m
    n_seg = 4 * n_conv
    inner_pts = []
    outer_pts = []
    for k in range(n_seg + 1):
        frac = k / float(n_seg)
        y = y0_m + frac * length
        # Smooth triangular/sinusoidal corrugation wave
        wave = 0.5 * (1.0 - math.cos(2.0 * math.pi * n_conv * frac))
        r_i = r_in_m + convolution_amp_m * wave
        r_o = r_i + wall_t_m
        inner_pts.append((r_i, y))
        outer_pts.append((r_o, y))
    loop = inner_pts + list(reversed(outer_pts))
    return make_revolved_profile_solid(loop, axis_xz=axis_xz, angle_deg=angle_deg)


def make_hollow_hemisphere(r_in_m: float, r_out_m: float, centre_y_m: float, axis_xz=(0.0, 0.0), n_pts: int = 24):
    ax_x, ax_z = axis_xz
    inner_pts = []
    outer_pts = []
    for k in range(n_pts + 1):
        ang = 0.5 * math.pi * k / float(n_pts)
        r_i = 0.0 if k == n_pts else r_in_m * math.cos(ang)
        y_i = centre_y_m + r_in_m * math.sin(ang)
        r_o = 0.0 if k == n_pts else r_out_m * math.cos(ang)
        y_o = centre_y_m + r_out_m * math.sin(ang)
        inner_pts.append(App.Vector((ax_x + r_i) * MM, y_i * MM, ax_z * MM))
        outer_pts.append(App.Vector((ax_x + r_o) * MM, y_o * MM, ax_z * MM))
    loop = inner_pts + list(reversed(outer_pts)) + [inner_pts[0]]
    face = Part.Face(Part.makePolygon(loop))
    return face.revolve(App.Vector(ax_x * MM, 0.0, ax_z * MM), App.Vector(0, 1, 0), 360)


def make_tube_polyline(pts_m, radius_m: float, fuse_elbows: bool = True):
    pieces = []
    for k in range(len(pts_m) - 1):
        v0 = App.Vector(*(c * MM for c in pts_m[k]))
        v1 = App.Vector(*(c * MM for c in pts_m[k + 1]))
        vec = v1 - v0
        seg_len = vec.Length
        assert seg_len > 1e-3, f"Degenerate tube segment {k}"
        d = App.Vector(vec)
        d.normalize()
        pieces.append(Part.makeCylinder(radius_m * MM, seg_len, v0, d))
    shape = pieces[0]
    if fuse_elbows and len(pts_m) >= 3:
        for k in range(1, len(pts_m) - 1):
            vi = App.Vector(*(c * MM for c in pts_m[k]))
            shape = shape.fuse(Part.makeSphere(radius_m * MM, vi))
    for p in pieces[1:]:
        shape = shape.fuse(p)
    return shape


def smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def torispherical_profile(
    rise_m: float,
    r_barrel: float,
    r_knuckle: float,
    r_neck: float,
    r_fillet: float,
    t_barrel: float,
    t_knuckle: float,
    t_crown: float,
    t_neck: float,
):
    rc = (rise_m * rise_m + (r_barrel - r_knuckle) ** 2 - r_knuckle * r_knuckle) / (2.0 * (rise_m - r_knuckle))
    zc = rise_m - rc
    phi_t = math.asin(-zc / (rc - r_knuckle))
    theta_t = 0.5 * math.pi - phi_t
    r_fc = r_neck + r_fillet
    z_fc = zc + math.sqrt((rc + r_fillet) ** 2 - r_fc * r_fc)
    r_fn = r_fc * rc / (rc + r_fillet)
    theta_fn = math.asin(r_fn / rc)

    def thickness_at_s(s_arc: float) -> float:
        t = t_barrel
        t += (t_knuckle - t_barrel) * smoothstep(-4.0, 2.0, s_arc)
        t += (t_crown - t_knuckle) * smoothstep(20.0, 34.0, s_arc)
        t += (t_neck - t_crown) * smoothstep(106.0, 117.0, s_arc)
        return t

    pts = []
    for k in range(21):
        phi = phi_t * k / 20.0
        r_in = (r_barrel - r_knuckle) + r_knuckle * math.cos(phi)
        z_in = r_knuckle * math.sin(phi)
        s_arc = r_knuckle * phi
        pts.append((r_in, z_in, math.cos(phi), math.sin(phi), thickness_at_s(s_arc)))

    for k in range(1, 31):
        frac = k / 30.0
        th = theta_t * (1.0 - frac) + theta_fn * frac
        r_in = rc * math.sin(th)
        z_in = zc + rc * math.cos(th)
        s_arc = r_knuckle * phi_t + rc * (theta_t - th)
        pts.append((r_in, z_in, math.sin(th), math.cos(th), thickness_at_s(s_arc)))

    alpha0 = 0.5 * math.pi - theta_fn
    for k in range(1, 11):
        frac = k / 10.0
        alpha = alpha0 * (1.0 - frac)
        r_in = r_fc - r_fillet * math.cos(alpha)
        z_in = z_fc - r_fillet * math.sin(alpha)
        s_arc = 114.17 + r_fillet * (alpha0 - alpha)
        pts.append((r_in, z_in, math.cos(alpha), math.sin(alpha), thickness_at_s(s_arc)))

    return pts


def revolve_endcap_solid(prof_pts, axis_xz, y_tangent_m: float, outward_sign_y: float, angle_deg: float = 360.0):
    ax_x, ax_z = axis_xz
    inner_vecs = []
    outer_vecs = []
    for r_in, z_loc, nr, nz, thick in prof_pts:
        y_in = y_tangent_m + outward_sign_y * z_loc
        r_out = r_in + thick * nr
        y_out = y_in + outward_sign_y * (thick * nz)
        inner_vecs.append(App.Vector((ax_x + r_in) * MM, y_in * MM, ax_z * MM))
        outer_vecs.append(App.Vector((ax_x + r_out) * MM, y_out * MM, ax_z * MM))
    loop = inner_vecs + list(reversed(outer_vecs)) + [inner_vecs[0]]
    face = Part.Face(Part.makePolygon(loop))
    return face.revolve(App.Vector(ax_x * MM, 0.0, ax_z * MM), App.Vector(0, 1, 0), angle_deg)


def make_ribbed_box_bridge(
    r_in_m: float,
    r_out_m: float,
    y0_m: float,
    y1_m: float,
    skin_t_m: float = 0.12,
    n_webs: int = 24,
    axis_xz=(0.0, 0.0),
    angle_deg: float = 360.0,
):
    """Build hollow box-girder R84 offset bearing bridge (skins, flanges + 24 radial shear webs)."""
    inner_skin = make_annular_cylinder(r_in_m, r_in_m + skin_t_m, y0_m, y1_m, axis_xz, angle_deg)
    outer_skin = make_annular_cylinder(r_out_m - skin_t_m, r_out_m, y0_m, y1_m, axis_xz, angle_deg)
    f_near = make_annular_cylinder(r_in_m + skin_t_m, r_out_m - skin_t_m, y0_m, y0_m + skin_t_m, axis_xz, angle_deg)
    f_far = make_annular_cylinder(r_in_m + skin_t_m, r_out_m - skin_t_m, y1_m - skin_t_m, y1_m, axis_xz, angle_deg)
    solids = [inner_skin, outer_skin, f_near, f_far]

    rad_span = (r_out_m - skin_t_m) - (r_in_m + skin_t_m) - 0.01
    ax_span = (y1_m - skin_t_m) - (y0_m + skin_t_m) - 0.01
    web_t = 0.08
    for i in range(n_webs):
        ang = (360.0 / n_webs) * i
        if angle_deg < 359.99 and ang > angle_deg:
            continue
        wb = Part.makeBox(
            rad_span * MM,
            ax_span * MM,
            web_t * MM,
            App.Vector((r_in_m + skin_t_m + 0.005) * MM, (y0_m + skin_t_m + 0.005) * MM, -0.5 * web_t * MM),
        )
        wb.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
        wb.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
        solids.append(wb)
    return checked_compound(solids, "ribbed_box_bridge")


def make_twin_vault_yard_detailed(
    bx_m: float,
    bz_m: float,
    y0_m: float,
    y1_m: float,
    r_arch_m: float = 110.0,
    t_wall_m: float = 3.0,
    with_ship_skeleton: bool = False,
):
    """Build L625 hollow twin-vault shipyard with 8 m tie wall, arch ribs, cranes, and keel blocks."""
    length_m = y1_m - y0_m
    half_sep = r_arch_m
    c_left = Part.makeCylinder(r_arch_m * MM, length_m * MM, App.Vector((bx_m - half_sep) * MM, y0_m * MM, bz_m * MM), App.Vector(0, 1, 0))
    c_right = Part.makeCylinder(r_arch_m * MM, length_m * MM, App.Vector((bx_m + half_sep) * MM, y0_m * MM, bz_m * MM), App.Vector(0, 1, 0))
    out_left = Part.makeCylinder((r_arch_m + t_wall_m) * MM, length_m * MM, App.Vector((bx_m - half_sep) * MM, y0_m * MM, bz_m * MM), App.Vector(0, 1, 0))
    out_right = Part.makeCylinder((r_arch_m + t_wall_m) * MM, length_m * MM, App.Vector((bx_m + half_sep) * MM, y0_m * MM, bz_m * MM), App.Vector(0, 1, 0))
    shell = out_left.fuse(out_right).cut(c_left.fuse(c_right))

    tie_w = 8.0
    tie_h = 2.0 * r_arch_m
    tie_wall = Part.makeBox(
        tie_w * MM,
        length_m * MM,
        tie_h * MM,
        App.Vector((bx_m - 0.5 * tie_w) * MM, y0_m * MM, (bz_m - 0.5 * tie_h) * MM),
    )

    parts = [shell, tie_wall]
    # Overhead bridge crane girders & drydock keel pedestals inside both vaults (strictly inside r < 105 m)
    for k in range(8):
        yg = y0_m + 100.0 + k * 110.0
        for side in (-1.0, 1.0):
            # Crane girder below arch crown
            parts.append(Part.makeBox(90.0 * MM, 4.0 * MM, 8.0 * MM, App.Vector((bx_m + side * 110.0 - 45.0) * MM, yg * MM, (bz_m + 48.0) * MM)))
            # Keel block plinth near vault invert
            parts.append(Part.makeBox(24.0 * MM, 18.0 * MM, 10.0 * MM, App.Vector((bx_m + side * 110.0 - 12.0) * MM, yg * MM, (bz_m - 92.0) * MM)))

    if with_ship_skeleton:
        # Merchant freighter modular ring-frame skeleton under assembly in right vault
        ship_x = bx_m + 110.0
        ship_z = bz_m - 35.0
        for sf in range(14):
            ys = y0_m + 160.0 + sf * 48.0
            parts.append(make_annular_cylinder(22.0, 24.0, ys, ys + 2.5, (ship_x, ship_z)))
        for lon_ang in (0.0, 90.0, 180.0, 270.0):
            th = math.radians(lon_ang)
            lx = ship_x + 23.0 * math.cos(th)
            lz = ship_z + 23.0 * math.sin(th)
            parts.append(Part.makeCylinder(1.2 * MM, 640.0 * MM, App.Vector(lx * MM, (y0_m + 160.0) * MM, lz * MM), App.Vector(0, 1, 0)))

    return checked_compound(parts, "twin_vault_yard")
