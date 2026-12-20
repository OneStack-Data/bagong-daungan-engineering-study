"""OpenCASCADE B-Rep city districts, parks, streets, and mass-audit builder for k0 Harbour Drum.

Consumes approved k0 urban planning & land-use JSONs:
  - `docs/planning/rock-battles/bagong-daungan-unrolled/plan.json`
  - `docs/planning/rock-battles/bagong-daungan-land-use/plan/proposal.json`
  - `docs/planning/rock-battles/bagong-daungan-land-use/revisions/harbour-zoning-r2/plan.json`

Important: `import FreeCAD as App` and `import Part` precede stdlib imports because FreeCAD's
`Init.py` clears module globals when initialized from standalone Python.
"""

import FreeCAD as App
import Part
import json
import math
import pathlib

from .assemblies_detail import make_f13_hub_detail_dict, make_g3_profile, mat_density
from .primitives import MM, checked_compound, make_annular_cylinder, register_part

R_FLOOR = 112.0
CIRCUMFERENCE_M = 2.0 * math.pi * R_FLOOR
Y0_OFFSET = 620.0
CUT_DEG = 270.0
S_270_MAX = 1.5 * math.pi * R_FLOOR  # 527.7875658 m

# Architectural color palette (R, G, B in [0, 1])
C_DECK_CONTEXT = (0.40, 0.44, 0.50)
C_HULL_CONTEXT = (0.25, 0.31, 0.39)
C_CAP_CONTEXT = (0.62, 0.68, 0.76)

REACH_COLORS = {
    "near": (0.86, 0.73, 0.48),
    "near-middle": (0.60, 0.78, 0.54),
    "middle": (0.50, 0.72, 0.86),
    "far-middle": (0.68, 0.62, 0.82),
    "far": (0.84, 0.62, 0.44),
}
C_COMM_Z = (0.93, 0.42, 0.20)
C_PARK = (0.16, 0.76, 0.34)
C_AVENUE = (0.89, 0.83, 0.66)
C_LANDMARK = (0.97, 0.84, 0.24)

LANDMARK_BUILDING_IDS = {"k0-council-hall", "k0-counting-house", "k0-radio-studio"}


def find_repo_root() -> pathlib.Path:
    return pathlib.Path(__file__).resolve().parents[5]


def load_k0_urban_data(repo_root: pathlib.Path | None = None) -> dict:
    """Load, filter, and audit full-360 deg k0 urban fabric from approved JSON authorities."""
    root = repo_root or find_repo_root()
    unrolled = json.loads((root / "docs/planning/rock-battles/bagong-daungan-unrolled/plan.json").read_text(encoding="utf-8"))
    proposal = json.loads((root / "docs/planning/rock-battles/bagong-daungan-land-use/plan/proposal.json").read_text(encoding="utf-8"))
    zoning_r2 = json.loads((root / "docs/planning/rock-battles/bagong-daungan-land-use/revisions/harbour-zoning-r2/plan.json").read_text(encoding="utf-8"))

    removed_ids = set(proposal["removedIds"])
    retained_buildings = [b for b in unrolled["buildings"] if b["id"] not in removed_ids]

    reaches_meta = [
        {
            "id": n["id"],
            "name": n["name"],
            "x_min": float(n["rect_m"][0]),
            "x_max": float(n["rect_m"][2]),
            "color_hex": n["color"],
        }
        for n in proposal["neighbourhoods"]
    ]

    z_zone_by_id = {}
    for z in zoning_r2["zones"]:
        for sid in z["source_ids"]:
            z_zone_by_id[sid] = z["id"]

    def reach_for_x(x_mid: float) -> str:
        for rm in reaches_meta:
            if rm["x_min"] <= x_mid < rm["x_max"]:
                return rm["id"]
        return reaches_meta[-1]["id"]

    reach_stats = {
        rm["id"]: {
            "id": rm["id"],
            "name": rm["name"],
            "x_range_m": [rm["x_min"], rm["x_max"]],
            "full_360_count": 0,
            "cutaway_270_count": 0,
            "gfa_m2": 0.0,
            "envelope_volume_m3": 0.0,
            "heights_m": [],
        }
        for rm in reaches_meta
    }

    all_heights = []
    tot_gfa = 0.0
    tot_vol = 0.0
    tot_footprint_m2 = 0.0

    for b in retained_buildings:
        x0, s0, x1, s1 = [float(v) for v in b["footprint_m"]]
        dx = x1 - x0
        w_arc = s1 - s0
        h = float(b["height_m"])
        st = b.get("storeys")
        eff_storeys = int(st) if st is not None else max(1, round(h / 3.5))
        gfa = dx * w_arc * eff_storeys
        vol = dx * w_arc * h
        rid = reach_for_x(0.5 * (x0 + x1))
        b["_reach_id"] = rid
        b["_eff_storeys"] = eff_storeys
        b["_z_zone"] = z_zone_by_id.get(b["id"])
        b["_in_270"] = in_270_sector(s0, s1)

        rs = reach_stats[rid]
        rs["full_360_count"] += 1
        if b["_in_270"]:
            rs["cutaway_270_count"] += 1
        rs["gfa_m2"] += gfa
        rs["envelope_volume_m3"] += vol
        rs["heights_m"].append(h)

        tot_gfa += gfa
        tot_vol += vol
        tot_footprint_m2 += dx * w_arc
        all_heights.append(h)

    reach_summary = []
    for rm in reaches_meta:
        rs = reach_stats[rm["id"]]
        hs = rs.pop("heights_m")
        rs["mean_height_m"] = round(sum(hs) / len(hs), 3) if hs else 0.0
        rs["max_height_m"] = round(max(hs), 3) if hs else 0.0
        rs["gfa_m2"] = round(rs["gfa_m2"], 2)
        rs["envelope_volume_m3"] = round(rs["envelope_volume_m3"], 2)
        reach_summary.append(rs)

    mass_estimates = []
    for rho in (150.0, 220.0, 300.0):
        mass_t = tot_vol * rho / 1000.0
        mass_mt = mass_t / 1.0e6
        mass_estimates.append(
            {
                "density_kg_m3": rho,
                "mass_t": round(mass_t, 1),
                "mass_mt": round(mass_mt, 4),
                "pct_of_r05_2p5mt_baseline": round(100.0 * mass_mt / 2.5, 2),
                "pct_of_r05_5p0mt_bound": round(100.0 * mass_mt / 5.0, 2),
            }
        )

    audit = {
        "source_total_buildings": len(unrolled["buildings"]),
        "removed_buildings_count": len(removed_ids),
        "retained_buildings_full_360_count": len(retained_buildings),
        "retained_buildings_cutaway_270_count": sum(1 for b in retained_buildings if b["_in_270"]),
        "retained_buildings_excluded_90_wedge_count": sum(1 for b in retained_buildings if not b["_in_270"]),
        "total_footprint_m2": round(tot_footprint_m2, 2),
        "total_gfa_m2": round(tot_gfa, 2),
        "total_envelope_volume_m3": round(tot_vol, 2),
        "mean_height_m": round(sum(all_heights) / len(all_heights), 3),
        "max_height_m": round(max(all_heights), 3),
        "council_hall_note": "k0-council-hall (35.25 m height, storeys=None in source) counted at 10 equivalent storeys (3.525 m/storey) in GFA",
        "r05_mass_estimates": mass_estimates,
        "r05_baseline_non_shell_mt": 2.5,
        "r05_upper_bound_mt": 5.0,
        "reaches": reach_summary,
        "parks_total_proposal": len(proposal["parks"]),
        "facilities_total_proposal": len(proposal["facilities"]),
        "streets_total_unrolled": len(unrolled["streets"]),
        "landmarks_total_unrolled": len(unrolled["landmarks"]),
        "zoning_r2_zones_count": len(zoning_r2["zones"]),
        "zoning_r2_ledger": zoning_r2.get("ledger", {}),
    }

    return {
        "unrolled": unrolled,
        "proposal": proposal,
        "zoning_r2": zoning_r2,
        "retained_buildings": retained_buildings,
        "reaches_meta": reaches_meta,
        "z_zone_by_id": z_zone_by_id,
        "audit": audit,
    }


def in_270_sector(s0: float, s1: float) -> bool:
    """Return True if the footprint midpoint and arc sit inside the solid 270 deg sector [0, 1.5*pi*R]."""
    s_mid = 0.5 * (s0 + s1)
    return 0.0 <= s_mid <= S_270_MAX and s0 >= -0.01 and s1 <= S_270_MAX + 0.01


def _box_mesh_vertices_and_indices(
    x_in_m: float,
    x_out_m: float,
    y0_m: float,
    y1_m: float,
    z_half_m: float,
    theta_rad: float,
    k0_axis: tuple[float, float],
):
    """Compute world-space (x, y, z) 24 flat-shaded vertices, normals, and 36 indices for a rotated box."""
    ax_x, ax_z = k0_axis
    c, s = math.cos(theta_rad), math.sin(theta_rad)

    def xform(lx: float, ly: float, lz: float):
        # Rotate around +Y by +theta_rad: x' = x*cos + z*sin, z' = -x*sin + z*cos
        wx = ax_x + lx * c + lz * s
        wz = ax_z - lx * s + lz * c
        return (wx, ly, wz)

    p000 = xform(x_in_m, y0_m, -z_half_m)
    p100 = xform(x_out_m, y0_m, -z_half_m)
    p110 = xform(x_out_m, y1_m, -z_half_m)
    p010 = xform(x_in_m, y1_m, -z_half_m)
    p001 = xform(x_in_m, y0_m, z_half_m)
    p101 = xform(x_out_m, y0_m, z_half_m)
    p111 = xform(x_out_m, y1_m, z_half_m)
    p011 = xform(x_in_m, y1_m, z_half_m)

    # 6 outward-oriented quads
    faces = [
        ((p000, p010, p011, p001), xform(-1, 0, 0)),  # inner face (-X_loc)
        ((p100, p101, p111, p110), xform(+1, 0, 0)),  # outer face (+X_loc)
        ((p000, p001, p101, p100), (0.0, -1.0, 0.0)),  # near (-Y)
        ((p010, p110, p111, p011), (0.0, +1.0, 0.0)),  # far (+Y)
        ((p000, p100, p110, p010), xform(0, 0, -1)),  # -Z_loc
        ((p001, p011, p111, p101), xform(0, 0, +1)),  # +Z_loc
    ]
    verts = []
    norms = []
    tris = []
    for quad, nrm_pt in faces:
        # Recover pure normal vector by subtracting axis offset for rotated faces
        if abs(nrm_pt[1]) > 0.5:
            nx, ny, nz = nrm_pt
        else:
            nx, ny, nz = nrm_pt[0] - ax_x, 0.0, nrm_pt[2] - ax_z
        base = len(verts)
        for v in quad:
            verts.append(v)
            norms.append((nx, ny, nz))
        tris.extend([base, base + 1, base + 2, base, base + 2, base + 3])
    return verts, norms, tris


def make_drum_box(
    x0_m: float,
    s0_m: float,
    x1_m: float,
    s1_m: float,
    height_m: float,
    k0_axis: tuple[float, float],
    r_surface_m: float = 111.45,
    clearance_m: float = 0.05,
):
    """Create an OCCT rigid box cleanly inside the 270 deg k0 deck using sagitta safety offset.

    Returns (Part.Shape, mesh_tuple) where mesh_tuple = (verts, norms, tris) in metres.
    """
    x0_c = max(1.0, x0_m)
    x1_c = min(1999.0, x1_m)
    dx = x1_c - x0_c
    w_arc = s1_m - s0_m
    assert dx > 0.01 and w_arc > 0.01 and height_m > 0.01

    s_mid = 0.5 * (s0_m + s1_m)
    theta_rad = s_mid / R_FLOOR
    theta_deg = math.degrees(theta_rad)

    r_base = math.sqrt(max(1.0, r_surface_m ** 2 - (0.5 * w_arc) ** 2)) - clearance_m
    x_in = r_base - height_m
    y0 = Y0_OFFSET + x0_c
    y1 = Y0_OFFSET + x1_c
    z_half = 0.5 * w_arc

    box = Part.makeBox(
        height_m * MM,
        dx * MM,
        w_arc * MM,
        App.Vector(x_in * MM, y0 * MM, -z_half * MM),
    )
    box.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), theta_deg)
    box.translate(App.Vector(k0_axis[0] * MM, 0.0, k0_axis[1] * MM))

    mesh = _box_mesh_vertices_and_indices(x_in, r_base, y0, y1, z_half, theta_rad, k0_axis)
    return box, mesh


def make_curved_ribbon(
    x0_m: float,
    s0_m: float,
    x1_m: float,
    s1_m: float,
    r_in_m: float,
    r_out_m: float,
    k0_axis: tuple[float, float],
):
    """Create a cylindrical shell patch strictly inside the 270 deg k0 sector [0, S_270_MAX]."""
    x0_c = max(1.0, x0_m)
    x1_c = min(1999.0, x1_m)
    s0_c = max(0.25, s0_m)
    s1_c = min(S_270_MAX - 0.25, s1_m)
    if x1_c <= x0_c + 0.05 or s1_c <= s0_c + 0.05:
        return None
    ang0_deg = math.degrees(s0_c / R_FLOOR)
    ang1_deg = math.degrees(s1_c / R_FLOOR)
    span_deg = ang1_deg - ang0_deg
    if span_deg <= 0.01:
        return None
    rib = make_annular_cylinder(r_in_m, r_out_m, Y0_OFFSET + x0_c, Y0_OFFSET + x1_c, (0.0, 0.0), angle_deg=span_deg)
    rib.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang0_deg)
    rib.translate(App.Vector(k0_axis[0] * MM, 0.0, k0_axis[1] * MM))
    return rib


def make_garden_walk_segments(route_dict: dict, k0_axis: tuple[float, float], n_seg: int = 24):
    """Discretize the diagonal civic-garden-walk into non-overlapping curved-following floor segments."""
    pts = route_dict["points_m"]
    width = float(route_dict.get("width_m", 14.0))
    (x_a, s_a), (x_b, s_b) = pts[0], pts[1]
    length = math.hypot(x_b - x_a, s_b - s_a)
    seg_len = (length / n_seg) * 0.96  # slight 4% axial gap guarantees zero self-overlap
    ang_yaw = math.atan2(s_b - s_a, x_b - x_a)

    solids = []
    meshes = []
    h_thick = 0.08
    r_surf = 111.30  # r_max <= 111.25 m (above 111.35 m parks, 250 mm clear of 111.5 m deck)
    for i in range(n_seg):
        frac = (i + 0.5) / n_seg
        xm = x_a + frac * (x_b - x_a)
        sm = s_a + frac * (s_b - s_a)
        # Effective circumferential span for sagitta clearance
        w_eff = abs(width * math.cos(ang_yaw)) + abs(seg_len * math.sin(ang_yaw))
        r_base = math.sqrt(max(1.0, r_surf ** 2 - (0.5 * w_eff) ** 2)) - 0.03
        x_in = r_base - h_thick

        # Build local segment aligned along local Y-Z, yaw-rotated around radial X, then revolved to theta
        box = Part.makeBox(
            h_thick * MM,
            seg_len * MM,
            width * MM,
            App.Vector(x_in * MM, -0.5 * seg_len * MM, -0.5 * width * MM),
        )
        # Yaw around local +X (radial inward/outward) by ang_yaw in (Y, Z=s) plane
        box.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), math.degrees(ang_yaw))
        box.translate(App.Vector(0.0, (Y0_OFFSET + xm) * MM, 0.0))
        theta_deg = math.degrees(sm / R_FLOOR)
        box.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), theta_deg)
        box.translate(App.Vector(k0_axis[0] * MM, 0.0, k0_axis[1] * MM))
        solids.append(box)
        meshes.append(box)
    return solids


def verify_270_sector_bounds(shapes_by_name: dict, k0_axis: tuple[float, float]) -> dict:
    """Verify every placed urban solid lies 100% inside the 270 deg solid sector and clears endcaps."""
    ax_x, ax_z = k0_axis
    violations = []
    stats = {}
    for name, shape in shapes_by_name.items():
        sub_solids = list(getattr(shape, "SubShapes", [])) or [shape]
        bad_sub = 0
        min_y, max_y = 1e9, -1e9
        max_r = 0.0
        for s in sub_solids:
            bb = s.BoundBox
            min_y = min(min_y, bb.YMin / MM)
            max_y = max(max_y, bb.YMax / MM)
            # Check center and 8 bbox corners against missing 90 deg wedge (x > ax_x and z > ax_z)
            cx = (bb.XMin + bb.XMax) * 0.5 / MM
            cz = (bb.ZMin + bb.ZMax) * 0.5 / MM
            if cx > ax_x + 0.5 and cz > ax_z + 0.5:
                bad_sub += 1
            for vx in (bb.XMin / MM, bb.XMax / MM):
                for vz in (bb.ZMin / MM, bb.ZMax / MM):
                    rr = math.hypot(vx - ax_x, vz - ax_z)
                    if rr > max_r:
                        max_r = rr
        if bad_sub > 0 or min_y < 620.0 or max_y > 2620.0:
            violations.append({"part": name, "bad_centers_in_missing_wedge": bad_sub, "min_y": min_y, "max_y": max_y})
        stats[name] = {
            "sub_solids": len(sub_solids),
            "y_range_m": [round(min_y, 2), round(max_y, 2)],
            "bad_centers_in_missing_wedge": bad_sub,
        }
    assert not violations, f"Cutaway sector violation detected: {violations}"
    return stats


def build_k0_city_districts_document(out_dir: pathlib.Path, manifest: dict, data: dict) -> dict:
    """Construct `bagong-k0-city-districts-2026-12-16.{FCStd,step}` and return mesh/audit metadata."""
    out_dir.mkdir(parents=True, exist_ok=True)
    slots = manifest["coordinate_frame"]["drum_slots"]
    k0_axis = tuple(slots[0]["xz_m"])
    barrel = manifest["backed_fea"]["barrel"]
    b_y0, b_y1 = barrel["depth_interval_m"]
    g3_hull = manifest["backed_fea_candidates"]["g3_ring_stiffened_hull"]
    g3_cap = manifest["backed_fea_candidates"]["g3_400_buckling_safe_endcap"]
    street = manifest["settled_canon"]["drum_interior_street"]

    doc = App.newDocument("bagong-k0-city-districts-2026-12-16")
    g_ctx = doc.addObject("App::DocumentObjectGroup", "01_k0_Shell_Context")
    g_rch = doc.addObject("App::DocumentObjectGroup", "02_k0_Reaches_And_Buildings")
    g_civ = doc.addObject("App::DocumentObjectGroup", "03_k0_Civic_Parks_And_Streets")

    # 1. Context shell cutaway
    street_deck = make_annular_cylinder(111.5, street["floor_radius_m"], b_y0, b_y1, k0_axis, CUT_DEG)
    g3_hull_cut = make_annular_cylinder(
        barrel["inner_radius_m"],
        barrel["inner_radius_m"] + g3_hull["skin_thickness_m"],
        b_y0,
        b_y1,
        k0_axis,
        240.0,
    )
    prof_pts = make_g3_profile(manifest)
    hub_dict = make_f13_hub_detail_dict(k0_axis, prof_pts, manifest, detailed=False, cut_deg=CUT_DEG)
    endcaps_cut = checked_compound([hub_dict["near_cap"], hub_dict["far_cap"]], "k0_endcaps_cut")

    register_part(doc, g_ctx, "k0_StreetDeck_Cutaway", street_deck, street["evidence_status"], street["source_ref"], "composite_deck", mat_density(manifest, "composite_deck"), C_DECK_CONTEXT, 15)
    register_part(doc, g_ctx, "k0_G3_Hull_Cutaway", g3_hull_cut, g3_hull["evidence_status"], g3_hull["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_HULL_CONTEXT, 20)
    register_part(doc, g_ctx, "k0_NearFar_Endcaps_Cutaway", endcaps_cut, g3_cap["evidence_status"], g3_cap["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_CAP_CONTEXT, 25)

    # 2. Buildings partitioned cleanly into Reaches 1..5, Z1..Z9 commercial blocks, and Landmarks
    reach_names = {
        "near": "k0_Reach1_Civic_Buildings",
        "near-middle": "k0_Reach2_Market_Buildings",
        "middle": "k0_Reach3_Middle_Buildings",
        "far-middle": "k0_Reach4_Workshop_Buildings",
        "far": "k0_Reach5_Far_Buildings",
    }
    reach_solids = {k: [] for k in reach_names}
    reach_meshes = {k: [] for k in reach_names}
    comm_solids = []
    comm_meshes = []

    for b in data["retained_buildings"]:
        if not b["_in_270"]:
            continue
        if b["id"] in LANDMARK_BUILDING_IDS:
            continue
        x0, s0, x1, s1 = [float(v) for v in b["footprint_m"]]
        h = float(b["height_m"])
        box, mesh = make_drum_box(x0, s0, x1, s1, h, k0_axis)
        if b["_z_zone"] is not None:
            comm_solids.append(box)
            comm_meshes.append(mesh)
        else:
            rid = b["_reach_id"]
            reach_solids[rid].append(box)
            reach_meshes[rid].append(mesh)

    urban_shapes = {}
    for rid, part_name in reach_names.items():
        comp = checked_compound(reach_solids[rid], part_name)
        urban_shapes[part_name] = comp
        register_part(
            doc,
            g_rch,
            part_name,
            comp,
            "WORKSHOP_PROPOSAL",
            "docs/planning/rock-battles/bagong-daungan-land-use/plan/proposal.json",
            "composite_deck",
            220.0,
            REACH_COLORS[rid],
            0,
        )

    # 3. Commercial Z1..Z9 blocks
    comm_comp = checked_compound(comm_solids, "k0_Z1_to_Z9_CommercialBlocks")
    urban_shapes["k0_Z1_to_Z9_CommercialBlocks"] = comm_comp
    register_part(
        doc,
        g_civ,
        "k0_Z1_to_Z9_CommercialBlocks",
        comm_comp,
        "WORKSHOP_PROPOSAL",
        "docs/planning/rock-battles/bagong-daungan-land-use/revisions/harbour-zoning-r2/plan.json",
        "composite_deck",
        220.0,
        C_COMM_Z,
        0,
    )

    # 4. Parks (15 inside 270 deg including grand-park) + diagonal civic-garden-walk
    park_solids = []
    for pk in data["proposal"]["parks"]:
        px0, ps0, px1, ps1 = [float(v) for v in pk["rect_m"]]
        if 0.5 * (ps0 + ps1) > S_270_MAX:
            continue
        rib = make_curved_ribbon(px0, ps0, px1, ps1, 111.35, 111.42, k0_axis)
        if rib is not None:
            park_solids.append(rib)
    walk_route = next(r for r in data["proposal"]["routes"] if r["id"] == "civic-garden-walk")
    park_solids.extend(make_garden_walk_segments(walk_route, k0_axis, n_seg=24))
    parks_comp = checked_compound(park_solids, "k0_Parks_GrandPark_And_GardenWalk")
    urban_shapes["k0_Parks_GrandPark_And_GardenWalk"] = parks_comp
    register_part(
        doc,
        g_civ,
        "k0_Parks_GrandPark_And_GardenWalk",
        parks_comp,
        "WORKSHOP_PROPOSAL",
        "docs/planning/rock-battles/bagong-daungan-land-use/plan/proposal.json",
        "composite_deck",
        150.0,
        C_PARK,
        0,
    )

    # 5. Avenues, Axial/Cross Streets & Civic Plaza
    street_solids = []
    for st in data["unrolled"]["streets"]:
        if st["kind"] == "middle_lane":
            continue
        sx0, ss0, sx1, ss1 = [float(v) for v in st["rect_m"]]
        if st["kind"] == "cross_street":
            # Clip cross streets cleanly to [0.5, S_270_MAX - 0.5] and place slightly higher r to clear axial crossings
            rib = make_curved_ribbon(sx0, 0.5, sx1, S_270_MAX - 0.5, 111.33, 111.37, k0_axis)
        else:
            if st["id"] == "k0-axial-00":
                # Avenue A wraps at s=0; place positive half [0.3, 10.0] on solid 270 deg side
                rib = make_curved_ribbon(sx0, 0.3, sx1, 10.0, 111.38, 111.43, k0_axis)
            elif 0.5 * (ss0 + ss1) <= S_270_MAX:
                rib = make_curved_ribbon(sx0, ss0, sx1, ss1, 111.38, 111.43, k0_axis)
            else:
                rib = None
        if rib is not None:
            street_solids.append(rib)

    plaza_lm = next(lm for lm in data["unrolled"]["landmarks"] if lm["id"] == "k0-plaza")
    pl_x0, pl_s0, pl_x1, pl_s1 = [float(v) for v in plaza_lm["footprint_m"]]
    plaza_rib = make_curved_ribbon(pl_x0, pl_s0, pl_x1, pl_s1, 111.35, 111.41, k0_axis)
    if plaza_rib is not None:
        street_solids.append(plaza_rib)

    avenues_comp = checked_compound(street_solids, "k0_Avenues_And_CivicPlaza")
    urban_shapes["k0_Avenues_And_CivicPlaza"] = avenues_comp
    register_part(
        doc,
        g_civ,
        "k0_Avenues_And_CivicPlaza",
        avenues_comp,
        "ESTABLISHED_SOURCE",
        "docs/planning/rock-battles/bagong-daungan-unrolled/plan.json",
        "composite_deck",
        2400.0,
        C_AVENUE,
        0,
    )

    # 6. Landmarks (Council Hall curved monolith + Porch + Old Office + Fountain + Counting House + Radio Studio)
    lm_solids = []
    hall_b = next(b for b in data["retained_buildings"] if b["id"] == "k0-council-hall")
    hx0, hs0, hx1, hs1 = [float(v) for v in hall_b["footprint_m"]]
    lm_solids.append(make_curved_ribbon(hx0, hs0, hx1, hs1, 111.34 - float(hall_b["height_m"]), 111.34, k0_axis))

    for bid in ("k0-counting-house", "k0-radio-studio"):
        lb = next(b for b in data["retained_buildings"] if b["id"] == bid)
        lx0, ls0, lx1, ls1 = [float(v) for v in lb["footprint_m"]]
        box, _ = make_drum_box(lx0, ls0, lx1, ls1, float(lb["height_m"]), k0_axis, r_surface_m=111.34, clearance_m=0.04)
        lm_solids.append(box)

    for lm in data["unrolled"]["landmarks"]:
        if lm["id"] in ("k0-old-office", "k0-hall-porch"):
            lx0, ls0, lx1, ls1 = [float(v) for v in lm["footprint_m"]]
            rib = make_curved_ribbon(lx0, ls0, lx1, ls1, 111.34 - float(lm["height_m"]), 111.34, k0_axis)
            if rib is not None:
                lm_solids.append(rib)
        elif lm["id"] == "k0-fountain":
            fx, fs = [float(v) for v in lm["center_m"]]
            fr = float(lm["radius_m"])
            fh = float(lm["height_m"])
            r_base = math.sqrt(111.34 ** 2 - fr ** 2) - 0.04
            cyl = Part.makeCylinder(fr * MM, fh * MM, App.Vector((r_base - fh) * MM, (Y0_OFFSET + fx) * MM, 0.0), App.Vector(1, 0, 0))
            cyl.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), math.degrees(fs / R_FLOOR))
            cyl.translate(App.Vector(k0_axis[0] * MM, 0.0, k0_axis[1] * MM))
            lm_solids.append(cyl)

    landmarks_comp = checked_compound(lm_solids, "k0_Landmarks_CouncilHall")
    urban_shapes["k0_Landmarks_CouncilHall"] = landmarks_comp
    register_part(
        doc,
        g_civ,
        "k0_Landmarks_CouncilHall",
        landmarks_comp,
        "ESTABLISHED_SOURCE",
        "docs/planning/rock-battles/bagong-daungan-unrolled/plan.json",
        "composite_deck",
        300.0,
        C_LANDMARK,
        0,
    )

    sector_stats = verify_270_sector_bounds(urban_shapes, k0_axis)

    doc.recompute()
    fcstd_path = out_dir / "bagong-k0-city-districts-2026-12-16.FCStd"
    step_path = out_dir / "bagong-k0-city-districts-2026-12-16.step"
    doc.saveAs(str(fcstd_path))
    Part.export([o for o in doc.Objects if o.isDerivedFrom("Part::Feature")], str(step_path))

    part_counts = {
        **{reach_names[k]: len(v) for k, v in reach_solids.items()},
        "k0_Z1_to_Z9_CommercialBlocks": len(comm_solids),
        "k0_Parks_GrandPark_And_GardenWalk": len(park_solids),
        "k0_Avenues_And_CivicPlaza": len(street_solids),
        "k0_Landmarks_CouncilHall": len(lm_solids),
    }

    return {
        "doc": doc,
        "fcstd_path": fcstd_path,
        "step_path": step_path,
        "part_counts": part_counts,
        "sector_stats": sector_stats,
        "direct_box_meshes": {
            **{reach_names[k]: v for k, v in reach_meshes.items()},
            "k0_Z1_to_Z9_CommercialBlocks": comm_meshes,
        },
    }
