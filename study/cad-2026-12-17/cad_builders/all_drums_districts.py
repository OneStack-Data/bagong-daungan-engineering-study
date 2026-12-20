"""OpenCASCADE B-Rep Tier-9 All-8-Drums (k0-k7) Master Districts & Mirrored 4-Tier Farm Builder.

Implements the product lead's locked Decisions 0042:80-86:
  - Counter-rotation balance:
      (k0 +2.00, k1 -2.00) 0.50 g Harbour + Old Yard
      (k2 +2.00, k6 -2.00) 0.50-0.37 g Mirrored 4-Tier Farms
      (k3 +2.93, k5 -2.93) 1.00-1.08 g Family Pair (Traders' + Church-and-Mosque, <=3 storeys)
      (k4 -2.00, k7 +2.00) 0.50 g Crews' + New Yard
  - Consistent 270 deg cutaway opening in (dX > 0, dZ > 0) across all 8 drums + Harbour context,
    with solid 360 deg end-terrace bays on k5 (x = 0..84 m & 1916..2000 m) supporting both
    daungan.py end-wall Drum Mosques (s = 557.1 & 615.8 m) alongside the Nazarene Basilica (439.8 m).

Important: `import FreeCAD as App` and `import Part` precede stdlib imports because FreeCAD's
`Init.py` clears module globals when initialized from standalone Python.
"""

import FreeCAD as App
import Part
import math
import pathlib

from .assemblies_detail import make_f13_hub_detail_dict, make_g3_profile, mat_density
from .city_districts import (
    CIRCUMFERENCE_M,
    C_AVENUE,
    C_CAP_CONTEXT,
    C_COMM_Z,
    C_DECK_CONTEXT,
    C_HULL_CONTEXT,
    C_LANDMARK,
    C_PARK,
    REACH_COLORS,
    R_FLOOR,
    S_270_MAX,
    Y0_OFFSET,
    load_k0_urban_data,
    make_drum_box,
)
from .primitives import MM, checked_compound, make_annular_cylinder, register_part

CUT_DEG = 270.0
HULL_CUT_DEG = 240.0

# Palette extensions for Tier-9 All-8-Drums differentiation
C_HARB_LINER = (0.28, 0.48, 0.70)
C_FAMILY_HULL = (0.16, 0.58, 0.78)
C_FAMILY_CAP = (0.36, 0.78, 0.94)
C_PRECINCT = (0.78, 0.62, 0.44)
C_WORKSHOP = (0.76, 0.48, 0.28)
C_HOSPITAL = (0.90, 0.36, 0.34)
C_SANCTUARY = (0.95, 0.80, 0.22)
C_FARM_DECK = (0.24, 0.62, 0.34)
C_FARM_COHORT_A = (0.42, 0.82, 0.32)
C_FARM_COHORT_B = (0.20, 0.66, 0.44)
C_FARM_POND = (0.12, 0.66, 0.76)
C_FARM_TRUSS = (0.78, 0.82, 0.88)
C_FARM_COOL = (0.18, 0.55, 0.88)

REACH_ORDER = ("near", "near-middle", "middle", "far-middle", "far")

# Authoritative 5-reach axial partitions (m) from proposal.json (k0) & k1-k7-district-masterplan-proposals.md
DRUM_REACH_BOUNDS = {
    "k0": [(0.0, 439.0), (439.0, 823.0), (823.0, 1207.0), (1207.0, 1591.0), (1591.0, 2000.0)],
    "k1": [(0.0, 420.0), (420.0, 840.0), (840.0, 1240.0), (1240.0, 1620.0), (1620.0, 2000.0)],
    "k3": [(0.0, 420.0), (420.0, 860.0), (860.0, 1240.0), (1240.0, 1620.0), (1620.0, 2000.0)],
    "k4": [(0.0, 420.0), (420.0, 840.0), (840.0, 1240.0), (1240.0, 1620.0), (1620.0, 2000.0)],
    "k5": [(0.0, 440.0), (440.0, 840.0), (840.0, 1240.0), (1240.0, 1600.0), (1600.0, 2000.0)],
    "k7": [(0.0, 420.0), (420.0, 860.0), (860.0, 1220.0), (1220.0, 1620.0), (1620.0, 2000.0)],
}

# Canon & master-plan drum metrics for blueprint & BOM report
DRUM_PLAN_METRICS = {
    "k0": {
        "role": "Port governance, Council Hall, Soko Kuu, Grand Park",
        "wave": "Wave 1 (~2380)",
        "baseline_plots": 7345,
        "retained_plots": 6589,
        "gross_floor_km2": 1.407,
        "urban_gfa_km2": 1.741,
        "decision_ref": "Approved baseline",
    },
    "k1": {
        "role": "Old Yard: Guildhall, 4 shared work-courts, Shipyard Commons",
        "wave": "Wave 1 (~2380)",
        "baseline_plots": 7152,
        "retained_plots": 6520,
        "gross_floor_km2": 1.407,
        "urban_gfa_km2": 1.436,
        "decision_ref": "0042:81 (1A/2A)",
    },
    "k2": {
        "role": "Farm North: 4-tier crops (R=112..82 m), 2x700 MW cooling",
        "wave": "Wave 2 (~2440)",
        "baseline_plots": 0,
        "retained_plots": 0,
        "gross_floor_km2": 4.876,
        "urban_gfa_km2": 3.750,
        "decision_ref": "0042:86 (7A)",
    },
    "k3": {
        "role": "Traders' (1g Family A): Twin Market Arcades, Lantern Park, <=3 st",
        "wave": "Wave 3 (~2500)",
        "baseline_plots": 7597,
        "retained_plots": 6790,
        "gross_floor_km2": 1.407,
        "urban_gfa_km2": 1.536,
        "decision_ref": "0042:80, 82 (1A/3A)",
    },
    "k4": {
        "role": "Crews': Muster Plaza, Hiring Halls, Rehab Clinic, Shore-Leave Green",
        "wave": "Wave 4 (~2560)",
        "baseline_plots": 7710,
        "retained_plots": 6980,
        "gross_floor_km2": 1.407,
        "urban_gfa_km2": 1.553,
        "decision_ref": "0042:83 (4A)",
    },
    "k5": {
        "role": "Church-and-Mosque (1g Family B): Basilica, dual end mosques, <=3 st",
        "wave": "Wave 2/3 (~2440/2500)",
        "baseline_plots": 7578,
        "retained_plots": 6760,
        "gross_floor_km2": 1.407,
        "urban_gfa_km2": 1.533,
        "decision_ref": "0042:80, 84 (1A/5A)",
    },
    "k6": {
        "role": "Farm South: Mirrored 4-tier crops/capiz, 2x700 MW cooling",
        "wave": "Wave 2 (~2440)",
        "baseline_plots": 0,
        "retained_plots": 0,
        "gross_floor_km2": 4.876,
        "urban_gfa_km2": 3.750,
        "decision_ref": "0042:86 (7A)",
    },
    "k7": {
        "role": "New Yard: 6 planned work blocks, Bazaar Green, 3-5 st fitters",
        "wave": "Wave 3 (~2500)",
        "baseline_plots": 7711,
        "retained_plots": 7010,
        "gross_floor_km2": 1.407,
        "urban_gfa_km2": 1.555,
        "decision_ref": "0042:85 (6A)",
    },
}


def make_hollow_hemisphere_cutaway(
    r_in_m: float,
    r_out_m: float,
    centre_y_m: float,
    axis_xz=(0.0, 0.0),
    angle_deg: float = CUT_DEG,
    n_pts: int = 24,
):
    """Build a revolved hollow hemisphere cutaway (angle_deg around +Y from +X)."""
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
    return face.revolve(App.Vector(ax_x * MM, 0.0, ax_z * MM), App.Vector(0, 1, 0), angle_deg)


def make_safe_ribbon(
    x0_m: float,
    s0_m: float,
    x1_m: float,
    s1_m: float,
    r_in_m: float,
    r_out_m: float,
    axis_xz: tuple[float, float],
    allow_full_360: bool = False,
):
    """Build an annular arc patch clamped strictly inside Y in [622, 2618] and r <= 111.40 m."""
    assert r_out_m <= 111.40 + 1e-6, f"Ribbon r_out {r_out_m} exceeds 111.40 m limit"
    x0_c = max(2.0, x0_m)
    x1_c = min(1998.0, x1_m)
    s0_c = max(1.0, s0_m)
    s_max = CIRCUMFERENCE_M - 1.0 if allow_full_360 else S_270_MAX - 1.0
    s1_c = min(s_max, s1_m)
    if x1_c <= x0_c + 0.1 or s1_c <= s0_c + 0.1:
        return None
    ang0_deg = math.degrees(s0_c / R_FLOOR)
    ang1_deg = math.degrees(s1_c / R_FLOOR)
    span_deg = ang1_deg - ang0_deg
    if span_deg <= 0.02:
        return None
    rib = make_annular_cylinder(r_in_m, r_out_m, Y0_OFFSET + x0_c, Y0_OFFSET + x1_c, (0.0, 0.0), angle_deg=span_deg)
    rib.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang0_deg)
    rib.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
    return rib


def make_safe_box(
    x0_m: float,
    s0_m: float,
    x1_m: float,
    s1_m: float,
    height_m: float,
    axis_xz: tuple[float, float],
    r_surface_m: float = 110.95,
    clearance_m: float = 0.05,
    allow_full_360: bool = False,
):
    """Create a sagitta-safe rigid box strictly inside Y in [622, 2618], r <= 111.40, and 270 deg sector."""
    x0_c = max(2.0, x0_m)
    x1_c = min(1998.0, x1_m)
    w_arc = s1_m - s0_m
    assert x1_c > x0_c + 0.1 and w_arc > 0.1 and height_m > 0.1
    s_mid = 0.5 * (s0_m + s1_m)
    theta_deg = math.degrees(s_mid / R_FLOOR)
    r_base = math.sqrt(max(1.0, r_surface_m ** 2 - (0.5 * w_arc) ** 2)) - clearance_m
    x_in = r_base - height_m
    assert x_in > 25.0, f"Box too tall ({height_m} m) or wide ({w_arc} m)"
    half_ang_deg = math.degrees(math.atan2(0.5 * w_arc, x_in))
    if not allow_full_360:
        assert theta_deg - half_ang_deg >= 0.4, f"Box crosses 0 deg seam: s=[{s0_m},{s1_m}]"
        assert theta_deg + half_ang_deg <= 269.6, f"Box crosses 270 deg cutaway: s=[{s0_m},{s1_m}]"

    box, _ = make_drum_box(
        x0_c,
        s0_m,
        x1_c,
        s1_m,
        height_m,
        axis_xz,
        r_surface_m=r_surface_m,
        clearance_m=clearance_m,
    )
    return box


def _check_non_overlapping_solids(solids: list, label: str):
    """Fast BBox + OCCT check ensuring solids in the same district group have 0 self-overlap."""
    for i in range(len(solids)):
        bi = solids[i].BoundBox
        for j in range(i + 1, len(solids)):
            if not bi.intersect(solids[j].BoundBox):
                continue
            ov = solids[i].common(solids[j]).Volume / 1.0e9
            assert ov <= 1e-3, f"Internal overlap in {label} between solids {i} and {j}: {ov:.4f} m^3"


def _add_precinct_blocks(
    solids: list,
    axis_xz: tuple[float, float],
    block_specs: list,
    r_surface_m: float = 110.95,
):
    """Append sagitta-safe boxes from `(x0, s0, x1, s1, h)` tuples."""
    for spec in block_specs:
        x0, s0, x1, s1, h = spec[:5]
        allow_360 = spec[5] if len(spec) > 5 else False
        solids.append(make_safe_box(x0, s0, x1, s1, h, axis_xz, r_surface_m=r_surface_m, clearance_m=0.05, allow_full_360=allow_360))


def _make_tiered_mosque(
    x_center_m: float,
    s_center_m: float,
    tiers: int,
    axis_xz: tuple[float, float],
    r_surface_m: float = 110.95,
):
    """Build a canonical 3-tier or 5-tier Javanese/okir Drum Mosque as a single fused stepped solid."""
    S = 24.0
    if tiers == 3:
        widths = (S, S * 0.72, S * 0.46)
        rises = (4.5, 3.6, 3.2)
    else:
        widths = (S, S * 0.82, S * 0.64, S * 0.46, S * 0.30)
        rises = (4.0, 3.1, 2.7, 2.4, 2.2)

    base_h = 4.0
    r_base = math.sqrt(max(1.0, r_surface_m ** 2 - (0.5 * S) ** 2)) - 0.05
    theta_deg = math.degrees(s_center_m / R_FLOOR)
    y_cen = Y0_OFFSET + x_center_m

    parts = [
        Part.makeBox(
            base_h * MM,
            S * MM,
            S * MM,
            App.Vector((r_base - base_h) * MM, (y_cen - 0.5 * S) * MM, -0.5 * S * MM),
        )
    ]
    z_acc = base_h
    for w, r_h in zip(widths, rises):
        # Slight 0.1 m overlap into previous tier ensures clean single-solid OCCT fuse
        b = Part.makeBox(
            (r_h + 0.1) * MM,
            w * MM,
            w * MM,
            App.Vector((r_base - z_acc - r_h) * MM, (y_cen - 0.5 * w) * MM, -0.5 * w * MM),
        )
        parts.append(b)
        z_acc += r_h

    fused = parts[0]
    for p in parts[1:]:
        fused = fused.fuse(p)
    fused.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), theta_deg)
    fused.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
    return fused


def _make_safe_garden_walk(route_dict: dict, axis_xz: tuple[float, float], n_seg: int = 20) -> list:
    """Discretize k0 diagonal civic-garden-walk strictly inside r <= 111.10 m (clear of 111.12+ parks & 111.20+ bands)."""
    pts = route_dict["points_m"]
    width = float(route_dict.get("width_m", 14.0))
    (x_a, s_a), (x_b, s_b) = pts[0], pts[1]
    length = math.hypot(x_b - x_a, s_b - s_a)
    seg_len = (length / n_seg) * 0.94
    ang_yaw = math.atan2(s_b - s_a, x_b - x_a)
    h_thick = 0.05
    r_surf = 111.09
    solids = []
    for i in range(n_seg):
        frac = (i + 0.5) / n_seg
        xm = x_a + frac * (x_b - x_a)
        sm = s_a + frac * (s_b - s_a)
        w_eff = abs(width * math.cos(ang_yaw)) + abs(seg_len * math.sin(ang_yaw))
        r_base = math.sqrt(max(1.0, r_surf ** 2 - (0.5 * w_eff) ** 2)) - 0.02
        x_in = r_base - h_thick
        box = Part.makeBox(
            h_thick * MM,
            seg_len * MM,
            width * MM,
            App.Vector(x_in * MM, -0.5 * seg_len * MM, -0.5 * width * MM),
        )
        box.rotate(App.Vector(0, 0, 0), App.Vector(1, 0, 0), math.degrees(ang_yaw))
        box.translate(App.Vector(0.0, (Y0_OFFSET + xm) * MM, 0.0))
        box.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), math.degrees(sm / R_FLOOR))
        box.translate(App.Vector(axis_xz[0] * MM, 0.0, axis_xz[1] * MM))
        solids.append(box)
    return solids


def _build_k0_landmarks_and_precincts(axis_xz: tuple[float, float], k0_data: dict) -> list:
    """Approved k0 Harbour landmarks, Civic Plaza, Council Hall, Grand Park, Garden Walk & precinct blocks."""
    solids = []
    # Civic Plaza + Grand Park at r = 111.12..111.17 (clear of 111.20 bands and <= 111.10 walk)
    plaza = next(lm for lm in k0_data["unrolled"]["landmarks"] if lm["id"] == "k0-plaza")
    px0, ps0, px1, ps1 = [float(v) for v in plaza["footprint_m"]]
    solids.append(make_safe_ribbon(px0, ps0, px1, ps1, 111.12, 111.17, axis_xz))

    gp = next(pk for pk in k0_data["proposal"]["parks"] if pk["id"] == "grand-park")
    gx0, gs0, gx1, gs1 = [float(v) for v in gp["rect_m"]]
    solids.append(make_safe_ribbon(gx0, gs0, gx1, gs1, 111.12, 111.17, axis_xz))

    # Diagonal 14 m Civic-Garden Walk (r <= 111.10)
    walk = next(r for r in k0_data["proposal"]["routes"] if r["id"] == "civic-garden-walk")
    solids.extend(_make_safe_garden_walk(walk, axis_xz, n_seg=20))

    # Council Hall (35.25 m tall), Old Office, Porch, Fountain, Counting House, Radio Studio
    hall_b = next(b for b in k0_data["retained_buildings"] if b["id"] == "k0-council-hall")
    hx0, hs0, hx1, hs1 = [float(v) for v in hall_b["footprint_m"]]
    solids.append(make_safe_box(hx0, hs0, hx1, hs1, float(hall_b["height_m"]), axis_xz, r_surface_m=110.95))

    for bid in ("k0-counting-house", "k0-radio-studio"):
        lb = next(b for b in k0_data["retained_buildings"] if b["id"] == bid)
        lx0, ls0, lx1, ls1 = [float(v) for v in lb["footprint_m"]]
        solids.append(make_safe_box(lx0, ls0, lx1, ls1, float(lb["height_m"]), axis_xz, r_surface_m=110.95))

    # Representative Near/Market/Middle/Workshop/Far court precinct massing (outside plaza/park/walk)
    precinct_blocks = [
        (80, 45, 160, 88, 12.0), (185, 45, 265, 88, 14.0), (100, 260, 190, 310, 13.0), (220, 380, 320, 440, 12.5),
        (465, 40, 560, 92, 13.5), (585, 40, 680, 92, 15.0), (465, 395, 575, 455, 14.0), (610, 395, 725, 455, 13.0),
        (850, 45, 960, 105, 12.5), (990, 45, 1110, 105, 14.0), (860, 145, 975, 200, 13.0), (1020, 480, 1140, 515, 11.5),
        (1240, 45, 1345, 100, 13.5), (1375, 45, 1490, 100, 12.0), (1250, 260, 1365, 325, 14.0), (1405, 390, 1530, 455, 13.0),
        (1630, 45, 1750, 105, 14.5), (1785, 45, 1905, 105, 13.0), (1650, 240, 1775, 305, 15.0), (1800, 360, 1920, 430, 12.5),
    ]
    _add_precinct_blocks(solids, axis_xz, precinct_blocks)
    return solids


def _build_k1_landmarks_and_precincts(axis_xz: tuple[float, float]) -> list:
    """k1 Old Yard: Guildhall + Plaza, 4 shared work-courts, Central Shipyard Commons (~3.8 ha), Salvage Courts A & B."""
    solids = []
    # Guildhall Plaza + Central Shipyard Commons (~3.8 ha: 280 x 136 m) + Timber/Rigging & Salvage Courts
    ribbons = [
        (220, 145, 285, 215, 111.02, 111.08),   # Guildhall Plaza
        (900, 230, 1180, 366, 111.02, 111.08),  # Central Shipyard Commons Park (~3.8 ha)
        (460, 120, 620, 190, 111.02, 111.07),   # Timber / Jig Work Court
        (650, 300, 810, 370, 111.02, 111.07),   # Plate / Rigging Work Court
        (1300, 95, 1440, 155, 111.02, 111.07),  # Salvage Court A
        (1420, 415, 1560, 475, 111.02, 111.07), # Salvage Court B (inside 270 deg)
    ]
    for x0, s0, x1, s1, r0, r1 in ribbons:
        solids.append(make_safe_ribbon(x0, s0, x1, s1, r0, r1, axis_xz))

    blocks = [
        # Reach 1: Old Yard Guildhall (22 m), Founding Memorial, Tool-Crib Commons
        (235, 152, 275, 202, 22.0), (110, 70, 190, 125, 13.0), (310, 280, 390, 345, 12.0),
        # Reach 2: Timber/Jig & Plate/Rigging workshop sheds + upper family flats
        (450, 40, 560, 95, 11.5), (600, 40, 710, 95, 12.0), (470, 230, 595, 285, 11.0), (650, 405, 790, 465, 13.5),
        # Reach 3: Yard Primary Clinic & Technical Apprentice School flanking Shipyard Commons
        (885, 145, 975, 205, 14.0), (1040, 145, 1150, 205, 13.5), (920, 400, 1040, 460, 12.5),
        # Reach 4: Outfitting & valve workshops around Salvage Courts
        (1280, 210, 1390, 270, 13.0), (1440, 210, 1565, 270, 12.5), (1290, 320, 1400, 380, 13.5),
        # Reach 5: Far-yard freight buffer, plate-stock halls & family residential courts
        (1660, 55, 1785, 120, 12.5), (1815, 55, 1940, 120, 11.5), (1680, 230, 1810, 305, 14.0), (1740, 375, 1885, 445, 13.0),
    ]
    _add_precinct_blocks(solids, axis_xz, blocks)
    return solids


def _build_k3_landmarks_and_precincts(axis_xz: tuple[float, float]) -> list:
    """k3 Traders' (1 g Family A): Traders' Hall & Soko Kuu, Twin Covered-Market Arcades, Lantern Park (~4.2 ha), <=3-storey hostels."""
    solids = []
    ribbons = [
        (140, 145, 280, 220, 111.02, 111.08),   # Traders' Exchange Plaza
        (910, 235, 1190, 385, 111.02, 111.08),  # Central Lantern Park & Reflecting Basin (~4.2 ha)
    ]
    for x0, s0, x1, s1, r0, r1 in ribbons:
        solids.append(make_safe_ribbon(x0, s0, x1, s1, r0, r1, axis_xz))

    # Strict <= 3-storey 1.00 g height cap (<= 9.5 m for all residential/hostels/schools; <= 11.5 m civic hall)
    blocks = [
        # Reach 1: Traders' Hall & Weights Registry + Soko Kuu Clearing Office + Customhouse Vaults
        (220, 155, 270, 210, 11.5), (110, 65, 195, 120, 9.2), (305, 275, 395, 345, 9.0),
        # Reach 2: Twin Avenue A & Avenue B Covered-Market Arcades (180 m x 48 m each, x = 420-860)
        (480, 24, 660, 72, 9.5),    # Ave A Covered-Market Arcade (180 x 48 m)
        (650, 328, 830, 376, 9.5),  # Ave B Covered-Market Arcade (180 x 48 m)
        (480, 160, 610, 225, 9.0), (670, 160, 810, 225, 9.0),
        # Reach 3: Clan Association Halls, Maternity & Pediatric Clinic, Twin Family Schools
        (890, 140, 990, 205, 9.5), (1035, 140, 1155, 205, 9.5), (920, 415, 1050, 475, 9.2), (1085, 415, 1195, 475, 9.2),
        # Reach 4: Bonded Dry-Food Godowns (1,800 t 90-day reserve) & 3-storey housing
        (1265, 45, 1400, 115, 9.5), (1435, 45, 1575, 115, 9.5), (1285, 240, 1415, 310, 9.0), (1450, 360, 1580, 435, 9.0),
        # Reach 5: Surge-Convertible Merchant Hostels (<= 3 storeys, 9.5 m max!) + 2nd school
        (1655, 50, 1785, 125, 9.5), (1815, 50, 1945, 125, 9.5), (1665, 235, 1805, 315, 9.5), (1825, 355, 1955, 430, 9.2),
    ]
    _add_precinct_blocks(solids, axis_xz, blocks)
    return solids


def _build_k4_landmarks_and_precincts(axis_xz: tuple[float, float]) -> list:
    """k4 Crews': Reach 1 Muster Plaza, Hiring Halls & Rehab Clinic, Boarding/Cookhouses, Shore-Leave Green, Convalescent Annex."""
    solids = []
    ribbons = [
        (110, 140, 290, 225, 111.02, 111.08),   # Reach 1 Muster Plaza
        (910, 236, 1160, 380, 111.02, 111.08),  # Central Shore-Leave Green & Ball-Courts (~3.6 ha)
    ]
    for x0, s0, x1, s1, r0, r1 in ribbons:
        solids.append(make_safe_ribbon(x0, s0, x1, s1, r0, r1, axis_xz))

    blocks = [
        # Reach 1: Hiring Halls, Share-Reckoning Counters & Mariners' Gravity-Rehab Clinic
        (240, 148, 285, 218, 16.5), (115, 65, 210, 120, 14.0), (315, 260, 400, 330, 15.0),
        # Reach 2: Mess, Cookhouses & 4-5 storey Crew Boarding Houses (0.5 g permits 15-17.5 m)
        (455, 40, 580, 105, 16.5), (615, 40, 755, 105, 17.5), (470, 220, 610, 290, 15.5), (645, 340, 795, 415, 16.5),
        # Reach 3: Seamanship & Zero-G Safety Training Hall, Decompression Gym, Union Reading Rooms
        (890, 135, 1005, 200, 15.0), (1035, 135, 1165, 200, 13.5), (925, 410, 1065, 470, 14.5),
        # Reach 4: Crew-Kit Outfitters, Sea-Locker Vaults & Resident Instructor Flats
        (1265, 50, 1395, 120, 13.5), (1435, 50, 1570, 120, 14.5), (1295, 250, 1425, 320, 15.0), (1450, 370, 1580, 445, 14.0),
        # Reach 5: Convalescent Annex, Quiet-Berth Boarding Courts & Secondary Clinic
        (1655, 60, 1795, 135, 13.0), (1825, 170, 1950, 245, 12.5), (1680, 295, 1815, 370, 14.0),
    ]
    _add_precinct_blocks(solids, axis_xz, blocks)
    return solids


def _build_k5_landmarks_and_precincts(axis_xz: tuple[float, float]) -> list:
    """k5 Church-and-Mosque (1 g Family B): daungan.py Basilica (439.8 m) + dual end-wall Mosques (557.1, 615.8 m) + Cloister Park."""
    solids = []
    R = R_FLOOR
    s_ch = math.radians(225.0) * R    # 439.823 m
    s_m3 = math.radians(285.0) * R    # 557.109 m
    s_m5 = math.radians(315.0) * R    # 615.752 m

    # Plazas & Central Contemplative Cloister Park (~4.0 ha: 280 x 143 m)
    ribbons = [
        (102, s_ch - 24, 182, s_ch + 24, 111.02, 111.08),  # Basilica Processional Plaza
        (900, 230, 1180, 373, 111.02, 111.08),             # Central Contemplative Cloister Park (~4.0 ha)
    ]
    for x0, s0, x1, s1, r0, r1 in ribbons:
        solids.append(make_safe_ribbon(x0, s0, x1, s1, r0, r1, axis_xz))

    # 1. Exact daungan.py Harbour-End Nazarene's Basilica (s = 439.8 m, x = 40..98 m, inside 270 deg)
    solids.append(make_safe_box(40.0, s_ch - 11.0, 98.0, s_ch + 11.0, 13.0, axis_xz, r_surface_m=110.95))   # Nave
    solids.append(make_safe_box(98.5, s_ch - 14.0, 101.5, s_ch + 14.0, 16.0, axis_xz, r_surface_m=110.95))  # Facade pediment
    solids.append(make_safe_box(89.0, s_ch - 21.0, 96.0, s_ch - 14.5, 21.0, axis_xz, r_surface_m=110.95))   # Bell tower

    # 2. Exact daungan.py Dual End-Wall 3-Tier & 5-Tier Drum Mosques + Bedug Tower (s = 557.1 & 615.8 m)
    # Placed on k5's solid 360 deg end-terrace bays (x = 0..84 & 1916..2000 m) -> ZERO floating solids!
    for x_mosque in (50.0, 1950.0):
        solids.append(_make_tiered_mosque(x_mosque, s_m3, 3, axis_xz, r_surface_m=110.95))
        solids.append(_make_tiered_mosque(x_mosque, s_m5, 5, axis_xz, r_surface_m=110.95))
        # Bedug tower beside 5-tier mosque
        x_b0 = x_mosque - 11.0 if x_mosque < 500.0 else x_mosque + 6.0
        solids.append(make_safe_box(x_b0, s_m5 + 14.5, x_b0 + 5.0, s_m5 + 19.5, 18.0, axis_xz, r_surface_m=110.95, allow_full_360=True))

    # 3. Parish Council Hall, Madrasas/Schools, Maternity Hospital, Almanac College & <=3-storey Surge Hostels
    blocks = [
        # Reach 1: Parish Council Hall & Processional Courts
        (220, 150, 295, 210, 9.5), (120, 60, 210, 120, 9.2), (240, 320, 345, 385, 9.2),
        # Reach 2: Parish Schools, Madrasas & 3-storey family blocks (<= 9.5 m!)
        (465, 45, 595, 115, 9.5), (630, 45, 765, 115, 9.5), (485, 230, 620, 300, 9.2), (655, 350, 795, 420, 9.2),
        # Reach 3: Daungan Family & Maternity Hospital + Community Kitchens
        (895, 135, 1020, 205, 9.5), (1055, 135, 1185, 205, 9.5), (925, 405, 1065, 470, 9.2),
        # Reach 4: Almanac College Drum Branch + 3-storey residential courts
        (1265, 55, 1395, 125, 9.5), (1430, 55, 1565, 125, 9.2), (1290, 255, 1425, 325, 9.0), (1450, 365, 1575, 435, 9.2),
        # Reach 5: Pilgrim & Surge-Reserve Hostels (<= 3 storeys, 9.5 m max!)
        (1635, 50, 1775, 120, 9.5), (1805, 50, 1910, 120, 9.5), (1650, 230, 1790, 305, 9.5), (1780, 365, 1900, 435, 9.2),
    ]
    _add_precinct_blocks(solids, axis_xz, blocks)
    return solids


def _build_k7_landmarks_and_precincts(axis_xz: tuple[float, float]) -> list:
    """k7 New Yard: Fitters' Hall, 6 planned multi-plot modular work blocks (x=420-860), Bazaar Green (~2.8 ha), dense 15-18 m shophouses, hardened shelter."""
    solids = []
    ribbons = [
        (135, 145, 275, 215, 111.02, 111.08),   # West-Bay Fitters' Staging Plaza
        (900, 250, 1150, 362, 111.02, 111.08),  # Bazaar Green & Tea-Stall Plaza (~2.8 ha)
    ]
    for x0, s0, x1, s1, r0, r1 in ribbons:
        solids.append(make_safe_ribbon(x0, s0, x1, s1, r0, r1, axis_xz))

    blocks = [
        # Reach 1: New Yard Fitters' Hall & Dispatch Office + Crane-Crew Staging
        (215, 152, 268, 208, 18.0), (110, 55, 200, 115, 14.5), (305, 265, 395, 340, 15.0),
        # Reach 2: 6 Planned Multi-Plot Modular Work Blocks (x = 420-860 m)
        (445, 42, 560, 110, 12.5), (585, 42, 700, 110, 12.5), (725, 42, 840, 110, 12.5),
        (445, 355, 560, 425, 12.5), (585, 355, 700, 425, 12.5), (725, 355, 840, 425, 12.5),
        # Reach 3: Fitters' Primary Clinic, Worker Night-School & Childcare + Bazaar arcades
        (890, 140, 1005, 210, 15.5), (1040, 140, 1165, 210, 16.0), (925, 395, 1060, 465, 15.0),
        # Reach 4: Dense Do-Chala / Kerawang Shophouse Rows (15-18 m, 0.50 g)
        (1250, 40, 1385, 115, 17.5), (1415, 40, 1565, 115, 18.0),
        (1265, 165, 1405, 240, 16.5), (1435, 165, 1580, 240, 17.5),
        (1265, 315, 1410, 395, 18.0), (1440, 315, 1585, 395, 16.5),
        # Reach 5: Hardened Emergency Shelter Halls, Spares Stores & Far Clinic
        (1655, 50, 1795, 130, 14.5), (1825, 50, 1955, 130, 15.5), (1670, 235, 1810, 315, 15.0), (1825, 355, 1955, 435, 14.0),
    ]
    _add_precinct_blocks(solids, axis_xz, blocks)
    return solids


def _build_farm_crop_and_pond_bays(axis_xz: tuple[float, float], manifest: dict) -> dict:
    """Build Cohort A & B 4-tier crop rack bays + Tier-1 aquaculture pond bays cleanly between spider trusses."""
    ax_x, ax_z = axis_xz
    street = manifest["settled_canon"]["drum_interior_street"]
    radii = street["farm_tier_radii_m"]  # [112.0, 102.0, 92.0, 82.0]
    truss_ys = list(range(640, 2601, 200))

    cohort_a_solids = []
    cohort_b_solids = []
    pond_solids = []

    # Axially span cleanly between spider trusses (truss half-width 0.45 m -> >= 1.55 m axial gap!)
    for idx in range(len(truss_ys) - 1):
        y0 = truss_ys[idx] + 2.0
        y1 = truss_ys[idx + 1] - 2.0
        for tier_idx, rf in enumerate(radii):
            r_top = rf - 0.50  # 50 mm inward clear of deck inner wall (rf - 0.45)
            r_bot = r_top - 2.20
            # Cohort A sector: 10..110 deg (two arc sub-bays avoiding clutter)
            seg_a = make_annular_cylinder(r_bot, r_top, y0, y1, (0.0, 0.0), angle_deg=95.0)
            seg_a.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), 12.0)
            seg_a.translate(App.Vector(ax_x * MM, 0.0, ax_z * MM))
            cohort_a_solids.append(seg_a)

            # Cohort B sector: 160..255 deg
            seg_b = make_annular_cylinder(r_bot, r_top, y0, y1, (0.0, 0.0), angle_deg=95.0)
            seg_b.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), 160.0)
            seg_b.translate(App.Vector(ax_x * MM, 0.0, ax_z * MM))
            cohort_b_solids.append(seg_b)

            # Tier 1 (R=112 m) & Tier 4 (R=82 m) central aquaculture/nursery pond bays (114..153 deg)
            if tier_idx in (0, 3):
                r_p_top = rf - 0.50
                r_p_bot = r_p_top - (1.40 if tier_idx == 0 else 1.60)
                pond = make_annular_cylinder(r_p_bot, r_p_top, y0, y1, (0.0, 0.0), angle_deg=39.0)
                pond.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), 114.0)
                pond.translate(App.Vector(ax_x * MM, 0.0, ax_z * MM))
                pond_solids.append(pond)

    return {
        "cohort_a": checked_compound(cohort_a_solids, "farm_cohort_a"),
        "cohort_b": checked_compound(cohort_b_solids, "farm_cohort_b"),
        "ponds": checked_compound(pond_solids, "farm_aquaculture_ponds"),
        "counts": {
            "cohort_a": len(cohort_a_solids),
            "cohort_b": len(cohort_b_solids),
            "ponds": len(pond_solids),
        },
    }


def _build_farm_internals_270(axis_xz: tuple[float, float], manifest: dict) -> dict:
    """Build 270 deg 4-tier crop decks, 12 segmented spider trusses, and dual 700 MW cooling mains."""
    ax_x, ax_z = axis_xz
    street = manifest["settled_canon"]["drum_interior_street"]
    barrel = manifest["backed_fea"]["barrel"]
    b_y0, b_y1 = barrel["depth_interval_m"]
    radii = street["farm_tier_radii_m"]  # [112, 102, 92, 82]

    tier_solids = [make_annular_cylinder(rf - 0.45, rf, b_y0, b_y1, axis_xz, angle_deg=CUT_DEG) for rf in radii]

    truss_solids = []
    n_sp = street["farm_spider_truss_count"]
    r_bands = [(24.0, 81.45), (82.05, 91.50), (92.05, 101.50), (102.05, 111.50)]
    for y_tr in range(640, 2601, 200):
        for ks in range(n_sp):
            ang = (360.0 / n_sp) * ks
            if ang > CUT_DEG + 0.01:
                continue
            for ra, rb in r_bands:
                sp = Part.makeBox((rb - ra) * MM, 0.90 * MM, 0.60 * MM, App.Vector(ra * MM, (y_tr - 0.45) * MM, -0.30 * MM))
                sp.rotate(App.Vector(0, 0, 0), App.Vector(0, 1, 0), ang)
                sp.translate(App.Vector(ax_x * MM, 0.0, ax_z * MM))
                truss_solids.append(sp)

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
        "truss_count": len(truss_solids),
    }


def verify_all_drums_sector_bounds(drum_shapes: dict, slots: list) -> dict:
    """Verify every city/farm interior solid lies inside its solid sector, r <= 111.40, and Y in [622, 2618]."""
    slot_by_id = {s["id_evidence"]: s for s in slots}
    stats = {}
    violations = []

    for kid, parts_dict in drum_shapes.items():
        ax_x, ax_z = slot_by_id[kid]["xz_m"]
        drum_stat = {}
        for pname, shape in parts_dict.items():
            sub_solids = list(getattr(shape, "SubShapes", [])) or [shape]
            bad_wedge = 0
            min_y, max_y = 1e9, -1e9
            for s in sub_solids:
                bb = s.BoundBox
                ym0, ym1 = bb.YMin / MM, bb.YMax / MM
                min_y = min(min_y, ym0)
                max_y = max(max_y, ym1)
                cx = 0.5 * (bb.XMin + bb.XMax) / MM
                cz = 0.5 * (bb.ZMin + bb.ZMax) / MM
                # Allow ONLY k5's canonical end-wall Drum Mosques & Bedug towers inside the solid 360 deg end-terrace bays
                is_k5_end_bay = kid == "k5" and (ym1 <= 704.0 or ym0 >= 2536.0)
                if not is_k5_end_bay and cx > ax_x + 0.5 and cz > ax_z + 0.5:
                    bad_wedge += 1
            if bad_wedge > 0 or min_y < 621.5 or max_y > 2618.5:
                violations.append({"drum": kid, "part": pname, "bad_wedge": bad_wedge, "min_y": min_y, "max_y": max_y})
            drum_stat[pname] = {
                "sub_solids": len(sub_solids),
                "y_range_m": [round(min_y, 2), round(max_y, 2)],
                "bad_centers_in_missing_wedge": bad_wedge,
            }
        stats[kid] = drum_stat

    assert not violations, f"Cutaway sector violation detected: {violations}"
    return stats


def build_all_drums_districts_document(out_dir: pathlib.Path, manifest: dict) -> dict:
    """Construct `bagong-all-drums-districts-2026-12-16.{FCStd,step}` and return full metadata & color table."""
    out_dir.mkdir(parents=True, exist_ok=True)
    slots = manifest["coordinate_frame"]["drum_slots"]
    barrel = manifest["backed_fea"]["barrel"]
    b_y0, b_y1 = barrel["depth_interval_m"]
    g3_hull = manifest["backed_fea_candidates"]["g3_ring_stiffened_hull"]
    g3_cap = manifest["backed_fea_candidates"]["g3_400_buckling_safe_endcap"]
    street = manifest["settled_canon"]["drum_interior_street"]
    harb = manifest["backed_fea"]["harbour_membrane"]

    k0_data = load_k0_urban_data()
    prof_pts = make_g3_profile(manifest)

    doc = App.newDocument("bagong-all-drums-districts-2026-12-16")
    part_colors = {}
    part_counts = {}
    sector_check_shapes = {}

    # 1. Harbour_Context_Cutaway (R = 150 m Vectran liner + 150 m dome cutaway, Y = 0..2500 m)
    g_harb = doc.addObject("App::DocumentObjectGroup", "01_Harbour_Context")
    harb_cyl = make_annular_cylinder(
        harb["inner_radius_m"],
        harb["cast_wall_outer_radius_m"],
        0.0,
        harb["cylinder_length_m"],
        (0.0, 0.0),
        angle_deg=CUT_DEG,
    )
    harb_dome = make_hollow_hemisphere_cutaway(
        harb["inner_radius_m"],
        harb["cast_wall_outer_radius_m"],
        harb["hemisphere_dome_centre_y_m"],
        (0.0, 0.0),
        angle_deg=CUT_DEG,
    )
    harb_ctx = harb_cyl.fuse(harb_dome)
    register_part(
        doc,
        g_harb,
        "Harbour_Context_Cutaway",
        harb_ctx,
        harb["evidence_status"],
        harb["source_ref"],
        "cast_spoil",
        mat_density(manifest, "cast_spoil"),
        C_HARB_LINER,
        35,
    )
    part_colors["Harbour_Context_Cutaway"] = C_HARB_LINER
    part_counts["Harbour_Context_Cutaway"] = 1

    # 2. All 8 populated cutaway drums (k0-k7)
    for sl in slots:
        slot_idx = int(sl["slot"])
        kid = sl["id_evidence"]
        dname = sl["name"]
        kind = sl["kind"]
        axis_xz = tuple(float(v) for v in sl["xz_m"])
        is_fam = bool(sl["family_pair"])

        grp_tag = f"{slot_idx + 2:02d}_{kid}_{dname}"
        if is_fam:
            grp_tag += "_1gFamily"
        elif kind == "farm":
            grp_tag += "_4TierFarm"
        else:
            grp_tag += "_City"
        grp = doc.addObject("App::DocumentObjectGroup", grp_tag)

        # G3 Hull (240 deg) + G3_400 Endcaps (270 deg)
        g3_cut = make_annular_cylinder(
            barrel["inner_radius_m"],
            barrel["inner_radius_m"] + g3_hull["skin_thickness_m"],
            b_y0,
            b_y1,
            axis_xz,
            HULL_CUT_DEG,
        )
        hub_dict = make_f13_hub_detail_dict(axis_xz, prof_pts, manifest, detailed=False, cut_deg=CUT_DEG)
        caps_cut = checked_compound([hub_dict["near_cap"], hub_dict["far_cap"]], f"{kid}_endcaps")

        hull_col = C_FAMILY_HULL if is_fam else C_HULL_CONTEXT
        cap_col = C_FAMILY_CAP if is_fam else C_CAP_CONTEXT
        hull_name = f"{kid}_G3_Hull_Cutaway"
        caps_name = f"{kid}_Endcaps_G3_400"
        register_part(
            doc,
            grp,
            hull_name,
            g3_cut,
            g3_hull["evidence_status"],
            g3_hull["source_ref"],
            "steel_s355",
            mat_density(manifest, "steel_s355"),
            hull_col,
            25,
        )
        register_part(
            doc,
            grp,
            caps_name,
            caps_cut,
            g3_cap["evidence_status"],
            g3_cap["source_ref"],
            "steel_s355",
            mat_density(manifest, "steel_s355"),
            cap_col,
            25,
        )
        part_colors[hull_name] = hull_col
        part_colors[caps_name] = cap_col
        part_counts[hull_name] = 1
        part_counts[caps_name] = 2

        if kind == "city":
            # StreetDeck (270 deg; k5 has solid 360 deg end-terrace bays at x=0..84 and 1916..2000 for end-wall mosques)
            if kid == "k5":
                d_near = make_annular_cylinder(111.5, street["floor_radius_m"], b_y0, 704.0, axis_xz, 360.0)
                d_mid = make_annular_cylinder(111.5, street["floor_radius_m"], 704.0, 2536.0, axis_xz, CUT_DEG)
                d_far = make_annular_cylinder(111.5, street["floor_radius_m"], 2536.0, b_y1, axis_xz, 360.0)
                deck_shape = d_near.fuse(d_mid).fuse(d_far)
            else:
                deck_shape = make_annular_cylinder(111.5, street["floor_radius_m"], b_y0, b_y1, axis_xz, CUT_DEG)

            deck_name = f"{kid}_StreetDeck_Cutaway"
            register_part(
                doc,
                grp,
                deck_name,
                deck_shape,
                street["evidence_status"],
                street["source_ref"],
                "composite_deck",
                mat_density(manifest, "composite_deck"),
                C_DECK_CONTEXT,
                15,
            )
            part_colors[deck_name] = C_DECK_CONTEXT
            part_counts[deck_name] = 1

            # 5 Color-Coded Cylindrical Reach Deck Zone Bands (r = 111.20..111.40 m, s in [1, 526.7 m])
            sector_check_shapes[kid] = {}
            reach_bounds = DRUM_REACH_BOUNDS[kid]
            for r_idx, ((rx0, rx1), rid) in enumerate(zip(reach_bounds, REACH_ORDER), start=1):
                band = make_safe_ribbon(rx0 + 1.0, 1.0, rx1 - 1.0, S_270_MAX - 1.0, 111.20, 111.40, axis_xz)
                b_name = f"{kid}_Reach{r_idx}_ZoneBand"
                r_col = REACH_COLORS[rid]
                register_part(
                    doc,
                    grp,
                    b_name,
                    band,
                    "WORKSHOP_PROPOSAL" if kid == "k0" else "SETTLED_MASTERPLAN",
                    "docs/planning/rock-battles/bagong-daungan-land-use/k1-k7-district-masterplan-proposals.md",
                    "composite_deck",
                    mat_density(manifest, "composite_deck"),
                    r_col,
                    0,
                )
                part_colors[b_name] = r_col
                part_counts[b_name] = 1
                sector_check_shapes[kid][b_name] = band

            # Distinct District Landmarks & Precinct Massing
            if kid == "k0":
                lm_solids = _build_k0_landmarks_and_precincts(axis_xz, k0_data)
                lm_col = C_LANDMARK
            elif kid == "k1":
                lm_solids = _build_k1_landmarks_and_precincts(axis_xz)
                lm_col = C_WORKSHOP
            elif kid == "k3":
                lm_solids = _build_k3_landmarks_and_precincts(axis_xz)
                lm_col = C_COMM_Z
            elif kid == "k4":
                lm_solids = _build_k4_landmarks_and_precincts(axis_xz)
                lm_col = C_PRECINCT
            elif kid == "k5":
                lm_solids = _build_k5_landmarks_and_precincts(axis_xz)
                lm_col = C_SANCTUARY
            elif kid == "k7":
                lm_solids = _build_k7_landmarks_and_precincts(axis_xz)
                lm_col = C_HOSPITAL
            else:
                raise ValueError(f"Unexpected city drum {kid}")

            _check_non_overlapping_solids(lm_solids, f"{kid}_DistrictLandmarksAndNodes")
            lm_comp = checked_compound(lm_solids, f"{kid}_DistrictLandmarksAndNodes")
            lm_name = f"{kid}_DistrictLandmarksAndNodes"
            register_part(
                doc,
                grp,
                lm_name,
                lm_comp,
                "ESTABLISHED_SOURCE" if kid in ("k0", "k5") else "SETTLED_MASTERPLAN",
                "docs/planning/rock-battles/bagong-daungan-land-use/k1-k7-district-masterplan-proposals.md",
                "composite_deck",
                260.0,
                lm_col,
                0,
            )
            part_colors[lm_name] = lm_col
            part_counts[lm_name] = len(lm_solids)
            sector_check_shapes[kid][lm_name] = lm_comp

        else:
            # Farm drum (k2 FarmN / k6 FarmS): mirrored 4-tier decks, 12 spider trusses, dual 700 MW mains, Cohort A/B & ponds
            farm = _build_farm_internals_270(axis_xz, manifest)
            bays = _build_farm_crop_and_pond_bays(axis_xz, manifest)

            f_decks_name = f"{kid}_Farm_4TierDecks"
            f_truss_name = f"{kid}_Farm_SpiderTrusses"
            f_cool_name = f"{kid}_Farm_CoolingMains_2x700MW"
            f_ca_name = f"{kid}_Farm_CohortA_CropBays"
            f_cb_name = f"{kid}_Farm_CohortB_CropBays"
            f_pond_name = f"{kid}_Farm_AquaculturePondBays"

            register_part(doc, grp, f_decks_name, farm["decks"], street["evidence_status"], street["source_ref"], "composite_deck", mat_density(manifest, "composite_deck"), C_FARM_DECK, 20)
            register_part(doc, grp, f_truss_name, farm["trusses"], street["evidence_status"], street["source_ref"], "aluminium_truss", mat_density(manifest, "aluminium_truss"), C_FARM_TRUSS, 0)
            register_part(doc, grp, f_cool_name, farm["cooling_mains"], street["evidence_status"], street["source_ref"], "steel_s355", mat_density(manifest, "steel_s355"), C_FARM_COOL, 0)
            register_part(doc, grp, f_ca_name, bays["cohort_a"], "SETTLED_MASTERPLAN", "0042:34, 86", "composite_deck", 180.0, C_FARM_COHORT_A, 0)
            register_part(doc, grp, f_cb_name, bays["cohort_b"], "SETTLED_MASTERPLAN", "0042:34, 86", "composite_deck", 180.0, C_FARM_COHORT_B, 0)
            register_part(doc, grp, f_pond_name, bays["ponds"], "SETTLED_MASTERPLAN", "0042:37, 86", "composite_deck", 500.0, C_FARM_POND, 0)

            part_colors[f_decks_name] = C_FARM_DECK
            part_colors[f_truss_name] = C_FARM_TRUSS
            part_colors[f_cool_name] = C_FARM_COOL
            part_colors[f_ca_name] = C_FARM_COHORT_A
            part_colors[f_cb_name] = C_FARM_COHORT_B
            part_colors[f_pond_name] = C_FARM_POND

            part_counts[f_decks_name] = 4
            part_counts[f_truss_name] = farm["truss_count"]
            part_counts[f_cool_name] = 2
            part_counts[f_ca_name] = bays["counts"]["cohort_a"]
            part_counts[f_cb_name] = bays["counts"]["cohort_b"]
            part_counts[f_pond_name] = bays["counts"]["ponds"]

            sector_check_shapes[kid] = {
                f_ca_name: bays["cohort_a"],
                f_cb_name: bays["cohort_b"],
                f_pond_name: bays["ponds"],
            }

    sector_stats = verify_all_drums_sector_bounds(sector_check_shapes, slots)

    doc.recompute()
    fcstd_path = out_dir / "bagong-all-drums-districts-2026-12-16.FCStd"
    step_path = out_dir / "bagong-all-drums-districts-2026-12-16.step"
    doc.saveAs(str(fcstd_path))
    Part.export([o for o in doc.Objects if o.isDerivedFrom("Part::Feature")], str(step_path))

    return {
        "doc": doc,
        "fcstd_path": fcstd_path,
        "step_path": step_path,
        "part_colors": part_colors,
        "part_counts": part_counts,
        "sector_stats": sector_stats,
    }
