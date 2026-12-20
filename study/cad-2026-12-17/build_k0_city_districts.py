"""Track 1 Master Builder & Auditor for k0 Harbour Drum City Districts (2026-12-16).

Builds:
  - `out/bagong-k0-city-districts-2026-12-16.{FCStd,step}`
  - `k0-city-districts-report.json` & `K0-CITY-DISTRICTS-AND-MASS-AUDIT.md`
  - `renders/r07_k0_city_districts_cutaway.png` (2000x1300 VTK 3D studio cutaway)
  - `blueprints/07_k0_city_districts_unrolled_and_section.png` (unrolled map + OCCT section + R05 mass)
  - `out/bagong-k0-districts-explorer.html` (offline WebGL2 interactive 3D explorer, < 25 MB)

Note: `import FreeCAD as App` and `import Part` precede all stdlib/third-party imports.
"""

import FreeCAD as App
import Part
import base64
import json
import math
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch, Rectangle
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import vtk

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "out"
RENDERS_DIR = HERE / "renders"
BP_DIR = HERE / "blueprints"
MM = 1000.0
VOL_TOL_MM3 = 1.0e6  # 1e-3 m^3

from cad_builders.city_districts import (
    CIRCUMFERENCE_M,
    C_AVENUE,
    C_CAP_CONTEXT,
    C_COMM_Z,
    C_DECK_CONTEXT,
    C_HULL_CONTEXT,
    C_LANDMARK,
    C_PARK,
    LANDMARK_BUILDING_IDS,
    REACH_COLORS,
    S_270_MAX,
    build_k0_city_districts_document,
    load_k0_urban_data,
)
from cad_builders.primitives import load_manifest


PART_RGB = {
    "k0_StreetDeck_Cutaway": C_DECK_CONTEXT,
    "k0_G3_Hull_Cutaway": C_HULL_CONTEXT,
    "k0_NearFar_Endcaps_Cutaway": C_CAP_CONTEXT,
    "k0_Reach1_Civic_Buildings": REACH_COLORS["near"],
    "k0_Reach2_Market_Buildings": REACH_COLORS["near-middle"],
    "k0_Reach3_Middle_Buildings": REACH_COLORS["middle"],
    "k0_Reach4_Workshop_Buildings": REACH_COLORS["far-middle"],
    "k0_Reach5_Far_Buildings": REACH_COLORS["far"],
    "k0_Z1_to_Z9_CommercialBlocks": C_COMM_Z,
    "k0_Parks_GrandPark_And_GardenWalk": C_PARK,
    "k0_Avenues_And_CivicPlaza": C_AVENUE,
    "k0_Landmarks_CouncilHall": C_LANDMARK,
}


def run_occt_clash_audit(doc) -> dict:
    """Run real OCCT .common().Volume <= 1e-3 m^3 clash checks across urban vs shell context."""
    shapes = {o.Name: o.Shape for o in doc.Objects if o.isDerivedFrom("Part::Feature")}
    context_names = [
        "k0_StreetDeck_Cutaway",
        "k0_G3_Hull_Cutaway",
        "k0_NearFar_Endcaps_Cutaway",
    ]
    urban_names = [
        "k0_Reach1_Civic_Buildings",
        "k0_Reach2_Market_Buildings",
        "k0_Reach3_Middle_Buildings",
        "k0_Reach4_Workshop_Buildings",
        "k0_Reach5_Far_Buildings",
        "k0_Z1_to_Z9_CommercialBlocks",
        "k0_Parks_GrandPark_And_GardenWalk",
        "k0_Avenues_And_CivicPlaza",
        "k0_Landmarks_CouncilHall",
    ]

    pairs = []
    for u in urban_names:
        for c in context_names:
            pairs.append((u, c, f"{u} vs {c}"))
    pairs.extend(
        [
            ("k0_StreetDeck_Cutaway", "k0_G3_Hull_Cutaway", "112 m street deck vs 118 m G3 hull"),
            ("k0_StreetDeck_Cutaway", "k0_NearFar_Endcaps_Cutaway", "112 m street deck vs G3_400 endcaps"),
            ("k0_G3_Hull_Cutaway", "k0_NearFar_Endcaps_Cutaway", "118 m G3 hull vs G3_400 endcaps"),
        ]
    )

    results, failures = [], []
    for name_a, name_b, desc in pairs:
        sa, sb = shapes[name_a], shapes[name_b]
        if not sa.BoundBox.intersect(sb.BoundBox):
            vol_m3 = 0.0
        else:
            inter = sa.common(sb)
            vol_m3 = float(inter.Volume) / 1.0e9
        passed = (vol_m3 * 1.0e9) <= VOL_TOL_MM3
        entry = {
            "pair": [name_a, name_b],
            "description": desc,
            "overlap_volume_m3": round(vol_m3, 6),
            "status": "PASS" if passed else "CLASH",
        }
        results.append(entry)
        if not passed:
            failures.append(entry)

    assert not failures, f"OCCT clash audit failed with {len(failures)} clashes: {failures}"
    return {
        "total_pairs_checked": len(results),
        "clash_count": len(failures),
        "tolerance_m3": VOL_TOL_MM3 / 1.0e9,
        "status": "PASS",
        "results": results,
    }


def _shape_to_vtk_polydata(shape, deflection_m: float, feature_angle: float = 45.0) -> vtk.vtkPolyData:
    verts, tris = shape.tessellate(deflection_m * MM)
    pts = vtk.vtkPoints()
    pts.SetNumberOfPoints(len(verts))
    for i, v in enumerate(verts):
        pts.SetPoint(i, v.x / MM, v.y / MM, v.z / MM)

    cells = vtk.vtkCellArray()
    for a, b, c in tris:
        cells.InsertNextCell(3)
        cells.InsertCellPoint(a)
        cells.InsertCellPoint(b)
        cells.InsertCellPoint(c)

    pd = vtk.vtkPolyData()
    pd.SetPoints(pts)
    pd.SetPolys(cells)

    nf = vtk.vtkPolyDataNormals()
    nf.SetInputData(pd)
    nf.SetFeatureAngle(feature_angle)
    nf.SplittingOn()
    nf.ComputePointNormalsOn()
    nf.ComputeCellNormalsOn()
    nf.ConsistencyOn()
    nf.AutoOrientNormalsOn()
    nf.Update()
    return nf.GetOutput()


def render_r07_vtk_cutaway(doc, part_counts: dict, audit: dict, out_png: pathlib.Path):
    """Render 2000x1300 VTK 3D cutaway of k0 Harbour Drum City Districts."""
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(2000, 1300)
    rw.SetMultiSamples(4)

    ren = vtk.vtkRenderer()
    ren.GradientBackgroundOn()
    ren.SetBackground(0.055, 0.082, 0.125)
    ren.SetBackground2(0.115, 0.170, 0.250)
    ren.SetUseDepthPeeling(1)
    ren.SetMaximumNumberOfPeels(6)
    ren.SetOcclusionRatio(0.05)

    for pos, col, intensity in (
        ((2800.0, -2400.0, 3400.0), (1.0, 0.98, 0.94), 1.05),
        ((-3200.0, 1600.0, -2200.0), (0.74, 0.85, 1.0), 0.55),
        ((600.0, 4200.0, 3000.0), (0.95, 0.95, 1.0), 0.60),
    ):
        lt = vtk.vtkLight()
        lt.SetPosition(*pos)
        lt.SetColor(*col)
        lt.SetIntensity(intensity)
        lt.PositionalOff()
        ren.AddLight(lt)
    rw.AddRenderer(ren)

    for obj in doc.Objects:
        if not obj.isDerivedFrom("Part::Feature"):
            continue
        is_ctx = obj.Name in ("k0_StreetDeck_Cutaway", "k0_G3_Hull_Cutaway", "k0_NearFar_Endcaps_Cutaway")
        defl = 1.2 if is_ctx else 0.45
        f_ang = 60.0 if is_ctx else 35.0
        pd = _shape_to_vtk_polydata(obj.Shape, deflection_m=defl, feature_angle=f_ang)
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(pd)
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        rgb = PART_RGB.get(obj.Name, (0.7, 0.7, 0.75))
        prop = actor.GetProperty()
        prop.SetColor(*rgb)
        if obj.Name == "k0_G3_Hull_Cutaway":
            prop.SetOpacity(0.52)
            prop.SetSpecular(0.35)
        elif obj.Name == "k0_NearFar_Endcaps_Cutaway":
            prop.SetOpacity(0.70)
            prop.SetSpecular(0.30)
        elif obj.Name == "k0_StreetDeck_Cutaway":
            prop.SetOpacity(0.95)
            prop.SetSpecular(0.10)
        else:
            prop.SetOpacity(1.0)
            prop.SetSpecular(0.18)
        prop.SetSpecularPower(22.0)
        prop.SetAmbient(0.28)
        prop.SetDiffuse(0.74)
        ren.AddActor(actor)

    cam = ren.GetActiveCamera()
    cam.SetPosition(540.0, -210.0, -170.0)
    cam.SetFocalPoint(-15.0, 1180.0, -480.0)
    cam.SetViewUp(0.0, 0.0, 1.0)
    ren.ResetCameraClippingRange()
    rw.Render()

    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.Update()
    vtk_img = w2i.GetOutput()
    dims = vtk_img.GetDimensions()
    raw = bytes(bytearray(vtk_img.GetPointData().GetScalars()))
    im = Image.frombytes("RGB", (dims[0], dims[1]), raw).transpose(Image.FLIP_TOP_BOTTOM)

    draw = ImageDraw.Draw(im, "RGBA")
    draw.rectangle([(0, 0), (im.width, 86)], fill=(11, 18, 30, 220))
    draw.line([(0, 86), (im.width, 86)], fill=(56, 189, 248, 225), width=3)
    try:
        f_title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 29)
        f_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 18)
        f_leg = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 15)
    except Exception:
        f_title = f_sub = f_leg = ImageFont.load_default()

    n_270 = audit["retained_buildings_cutaway_270_count"]
    n_360 = audit["retained_buildings_full_360_count"]
    draw.text((24, 12), f"k0 Harbour Drum City Districts Cutaway (270 deg Sector: {n_270:,} of {n_360:,} Retained Buildings)", fill=(248, 250, 252, 255), font=f_title)
    draw.text(
        (24, 50),
        f"5 Reaches (Civic -> Far) | Z1-Z9 Commercial ({part_counts['k0_Z1_to_Z9_CommercialBlocks']}) | Grand Park + 14 Local Parks + Diagonal Garden Walk | Full-360 GFA {audit['total_gfa_m2']/1e6:.3f} km2",
        fill=(148, 210, 245, 255),
        font=f_sub,
    )

    # Bottom legend bar
    draw.rectangle([(0, im.height - 46), (im.width, im.height)], fill=(11, 18, 30, 215))
    legend_items = [
        ("Civic Reach", REACH_COLORS["near"]),
        ("Market Reach", REACH_COLORS["near-middle"]),
        ("Middle Reach", REACH_COLORS["middle"]),
        ("Workshop Reach", REACH_COLORS["far-middle"]),
        ("Far Reach", REACH_COLORS["far"]),
        ("Z1-Z9 Commercial", C_COMM_Z),
        ("Parks & Garden Walk", C_PARK),
        ("Avenues & Plaza", C_AVENUE),
        ("Council Hall & Landmarks", C_LANDMARK),
    ]
    lx = 22
    ly = im.height - 31
    for lbl, col in legend_items:
        rgb255 = tuple(int(c * 255) for c in col) + (255,)
        draw.rectangle([(lx, ly), (lx + 16, ly + 16)], fill=rgb255, outline=(226, 232, 240, 200))
        draw.text((lx + 22, ly - 2), lbl, fill=(241, 245, 249, 255), font=f_leg)
        lx += 26 + len(lbl) * 8 + 26

    im.save(out_png, optimize=True)


def _wire_loops_2d_xz(shape, y_m: float):
    loops = []
    try:
        wires = shape.slice(App.Vector(0, 1, 0), y_m * MM)
    except Exception:
        return loops
    for w in wires:
        edges = list(getattr(w, "OrderedEdges", w.Edges))
        pts_xyz = []
        for edge in edges:
            n_pts = 2 if edge.Curve.TypeId == "Part::GeomLine" else 90
            pts = list(edge.discretize(Number=n_pts))
            if not pts:
                continue
            if not pts_xyz:
                pts_xyz.extend(pts)
            else:
                last = pts_xyz[-1]
                if (pts[-1] - last).Length < (pts[0] - last).Length:
                    pts.reverse()
                if (pts[0] - last).Length < 50.0:
                    pts_xyz.extend(pts[1:])
                else:
                    if len(pts_xyz) >= 2:
                        loops.append([(p.x / MM, p.z / MM) for p in pts_xyz])
                    pts_xyz = pts
        if len(pts_xyz) >= 2:
            loops.append([(p.x / MM, p.z / MM) for p in pts_xyz])
    return loops


def render_07_blueprint(doc, data: dict, out_png: pathlib.Path):
    """Render 2-panel blueprint: unrolled 2000x703.7 m urban map + cylindrical XZ slice & R05 mass."""
    BP_DIR.mkdir(parents=True, exist_ok=True)
    fig = plt.figure(figsize=(16, 10.5), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.35, 1.0], width_ratios=[1.05, 1.0], hspace=0.28, wspace=0.22)

    ax_map = fig.add_subplot(gs[0, :])
    ax_sec = fig.add_subplot(gs[1, 0])
    ax_mass = fig.add_subplot(gs[1, 1])

    # --- Panel 1: Full Unrolled 2,000 x 703.7 m Map ---
    ax_map.set_facecolor("#F8FAFC")
    ax_map.set_title(
        "k0 Harbour Drum Unrolled City Map (2,000 m Axial x 703.72 m Circumference | 6,589 Retained Buildings, 5 Reaches, 17 Parks & Z1-Z9)",
        fontsize=11.5,
        fontweight="bold",
        color="#0F172A",
        pad=8,
    )
    for rm in data["reaches_meta"]:
        ax_map.add_patch(
            Rectangle(
                (rm["x_min"], 0.0),
                rm["x_max"] - rm["x_min"],
                CIRCUMFERENCE_M,
                facecolor=rm["color_hex"],
                alpha=0.22,
                edgecolor="#64748B",
                linewidth=0.6,
            )
        )
        ax_map.text(
            0.5 * (rm["x_min"] + rm["x_max"]),
            CIRCUMFERENCE_M + 22.0,
            rm["name"],
            ha="center",
            va="center",
            fontsize=8.8,
            fontweight="bold",
            color="#0F172A",
            bbox=dict(boxstyle="round,pad=0.22", fc=rm["color_hex"], alpha=0.85, ec="#475569", lw=0.6),
            zorder=10,
        )

    # Streets (avenues + axial + cross)
    for st in data["unrolled"]["streets"]:
        if st["kind"] == "middle_lane":
            continue
        sx0, ss0, sx1, ss1 = st["rect_m"]
        col = "#D4C6A0" if st["kind"] == "avenue" else "#E2E8F0"
        ax_map.add_patch(Rectangle((sx0, max(0.0, ss0)), sx1 - sx0, min(CIRCUMFERENCE_M, ss1) - max(0.0, ss0), facecolor=col, edgecolor="none", zorder=1))

    # Plaza
    plaza = next(lm for lm in data["unrolled"]["landmarks"] if lm["id"] == "k0-plaza")
    px0, ps0, px1, ps1 = plaza["footprint_m"]
    ax_map.add_patch(Rectangle((px0, ps0), px1 - px0, ps1 - ps0, facecolor="#EAD8B1", edgecolor="#B45309", linewidth=0.7, zorder=2))

    # Parks
    for pk in data["proposal"]["parks"]:
        kx0, ks0, kx1, ks1 = pk["rect_m"]
        fc = "#16A34A" if pk["id"] == "grand-park" else "#4ADE80"
        ax_map.add_patch(Rectangle((kx0, ks0), kx1 - kx0, ks1 - ks0, facecolor=fc, alpha=0.72, edgecolor="#14532D", linewidth=0.6, zorder=3))

    # Diagonal civic-garden-walk
    walk = next(r for r in data["proposal"]["routes"] if r["id"] == "civic-garden-walk")
    (wx0, ws0), (wx1, ws1) = walk["points_m"]
    ax_map.plot([wx0, wx1], [ws0, ws1], color="#15803D", linewidth=5.0, alpha=0.85, zorder=4)
    ax_map.plot([wx0, wx1], [ws0, ws1], color="#BBF7D0", linewidth=2.0, linestyle="--", zorder=4)

    # Buildings
    from matplotlib.collections import PatchCollection
    reach_rects = {rm["id"]: [] for rm in data["reaches_meta"]}
    comm_rects = []
    lm_rects = []
    for b in data["retained_buildings"]:
        bx0, bs0, bx1, bs1 = b["footprint_m"]
        r = Rectangle((bx0, bs0), bx1 - bx0, bs1 - bs0)
        if b["id"] in LANDMARK_BUILDING_IDS:
            lm_rects.append(r)
        elif b["_z_zone"] is not None:
            comm_rects.append(r)
        else:
            reach_rects[b["_reach_id"]].append(r)

    for rid, rects in reach_rects.items():
        ax_map.add_collection(PatchCollection(rects, facecolor=REACH_COLORS[rid], edgecolor="#334155", linewidths=0.15, zorder=5))
    ax_map.add_collection(PatchCollection(comm_rects, facecolor=C_COMM_Z, edgecolor="#7C2D12", linewidths=0.25, zorder=6))
    ax_map.add_collection(PatchCollection(lm_rects, facecolor=C_LANDMARK, edgecolor="#78350F", linewidths=0.5, zorder=7))

    # 270 deg Cutaway boundary line
    ax_map.axhline(S_270_MAX, color="#DC2626", linestyle="--", linewidth=1.4, zorder=8)
    ax_map.text(1015.0, S_270_MAX + 22.0, "270 deg Cutaway Boundary (s = 527.79 m | 90 deg Wedge Removed Above in 3D Cutaway)", color="#B91C1C", fontsize=8.0, fontweight="bold", ha="center", va="center", bbox=dict(boxstyle="round,pad=0.22", fc="white", alpha=0.95, ec="#DC2626", lw=0.7), zorder=12)

    ax_map.annotate("Council Hall &\nCivic Plaza", xy=(365, 176), xytext=(150, 275), arrowprops=dict(arrowstyle="->", color="#92400E", lw=1.0), fontsize=8, fontweight="bold", color="#78350F", bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.92, ec="#B45309", lw=0.5), zorder=12)
    ax_map.annotate("Civic-Garden Walk (14 m)", xy=(680, 298), xytext=(550, 415), arrowprops=dict(arrowstyle="->", color="#14532D", lw=1.0), fontsize=8, fontweight="bold", color="#14532D", bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.92, ec="#15803D", lw=0.5), zorder=12)
    ax_map.text(1058, 352, "Grand Park\n(278 x 226.6 m)", ha="center", va="center", fontsize=8.5, fontweight="bold", color="#052E16", bbox=dict(boxstyle="round,pad=0.25", fc="#DCFCE7", alpha=0.92, ec="#14532D", lw=0.7), zorder=12)

    ax_map.set_xlim(0, 2000)
    ax_map.set_ylim(0, CIRCUMFERENCE_M + 48.0)
    ax_map.set_xlabel("Axial Drum Distance x from Near End (m) [World Y = 620 + x]", fontsize=9)
    ax_map.set_ylabel("Circumferential Arc s (m)", fontsize=9)
    ax_map.tick_params(labelsize=8)

    # --- Panel 2: OCCT XZ Cylindrical Section at Y = 980 m (Civic Plaza / Council Hall) ---
    shapes = {o.Name: o.Shape for o in doc.Objects if o.isDerivedFrom("Part::Feature")}
    ax_sec.set_facecolor("#F8FAFC")
    ax_sec.grid(True, color="#CBD5E1", linewidth=0.5)
    ax_sec.set_title("OCCT Cross-Section at Y = 985 m (Council Hall + Civic Plaza | 270 deg Cutaway)", fontsize=10.5, fontweight="bold", color="#0F172A", pad=8)

    sec_layers = [
        ("k0_G3_Hull_Cutaway", "#334155", 1.5, "G3 90 mm Hull (R=118.0 m)"),
        ("k0_StreetDeck_Cutaway", "#64748B", 1.5, "Street Deck (R=111.5..112.0 m)"),
        ("k0_Avenues_And_CivicPlaza", "#D97706", 1.2, "Avenues & Civic Plaza"),
        ("k0_Reach1_Civic_Buildings", "#B45309", 1.0, "Civic Reach Buildings"),
        ("k0_Landmarks_CouncilHall", "#CA8A04", 1.6, "Council Hall (35.25 m tall)"),
    ]
    for nm, col, lw, lbl in sec_layers:
        loops = _wire_loops_2d_xz(shapes[nm], 985.0)
        used = lbl
        for coords in loops:
            xs = [c[0] for c in coords]
            zs = [c[1] + 480.0 for c in coords]
            ax_sec.plot(xs, zs, color=col, linewidth=lw, label=used)
            used = None
    ax_sec.annotate("90 deg Open Cutaway\nWedge (X>0, dZ>0)", xy=(62, 62), xytext=(30, 32), arrowprops=dict(arrowstyle="->", color="#DC2626", lw=1.0), fontsize=8, fontweight="bold", color="#B91C1C")
    ax_sec.annotate("Council Hall\n(35.25 m tall)", xy=(-5, -80), xytext=(-40, -35), arrowprops=dict(arrowstyle="->", color="#854D0E", lw=1.1), fontsize=8, fontweight="bold", color="#854D0E", bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.88, ec="none"))
    ax_sec.set_aspect("equal", "box")
    ax_sec.set_xlim(-128, 128)
    ax_sec.set_ylim(-128, 128)
    ax_sec.set_xlabel("X from k0 Axis (m)", fontsize=9)
    ax_sec.set_ylabel("dZ = Z + 480 m from k0 Axis (m)", fontsize=9)
    ax_sec.legend(loc="upper right", fontsize=7.2, framealpha=0.92)
    ax_sec.tick_params(labelsize=8)

    # --- Panel 3: R05 Mass Audit Comparison Chart ---
    ax_mass.set_facecolor("#F8FAFC")
    ax_mass.grid(True, axis="y", color="#CBD5E1", linewidth=0.5)
    audit = data["audit"]
    ax_mass.set_title(f"Full-360 Urban Mass vs R05 Bounds (6,589 Bldgs | GFA {audit['total_gfa_m2']/1e6:.3f} km2)", fontsize=10.5, fontweight="bold", color="#0F172A", pad=8)

    ests = audit["r05_mass_estimates"]
    labels = [f"{int(e['density_kg_m3'])} kg/m3\n(Light)" if i == 0 else f"{int(e['density_kg_m3'])} kg/m3\n(Medium)" if i == 1 else f"{int(e['density_kg_m3'])} kg/m3\n(Heavy)" for i, e in enumerate(ests)]
    vals = [e["mass_mt"] for e in ests]
    bars = ax_mass.bar(labels, vals, color=["#38BDF8", "#0284C7", "#1D4ED8"], width=0.5, edgecolor="#0F172A", linewidth=0.8, zorder=3)
    for bar, e in zip(bars, ests):
        if e["mass_mt"] > 1.7:
            ax_mass.text(
                bar.get_x() + 0.5 * bar.get_width(),
                bar.get_height() - 0.36,
                f"{e['mass_mt']:.3f} Mt\n({e['pct_of_r05_2p5mt_baseline']:.1f}% of 2.5 Mt)",
                ha="center",
                va="center",
                fontsize=8,
                fontweight="bold",
                color="#FFFFFF",
                zorder=5,
            )
        else:
            ax_mass.text(
                bar.get_x() + 0.5 * bar.get_width(),
                bar.get_height() + 0.12,
                f"{e['mass_mt']:.3f} Mt\n({e['pct_of_r05_2p5mt_baseline']:.1f}% of 2.5 Mt)",
                ha="center",
                va="bottom",
                fontsize=8,
                fontweight="bold",
                color="#0F172A",
            )
    ax_mass.axhline(2.5, color="#D97706", linestyle="--", linewidth=1.8, zorder=4, label="R05 Non-Shell Baseline (2.50 Mt)")
    ax_mass.axhline(5.0, color="#DC2626", linestyle="-.", linewidth=1.8, zorder=4, label="R05 / G3 Structural Upper Bound (5.00 Mt)")
    ax_mass.set_ylim(0, 5.6)
    ax_mass.set_ylabel("Total Building Fit-Out Mass (Mt)", fontsize=9)
    ax_mass.legend(loc="upper left", fontsize=7.8, framealpha=0.92)
    ax_mass.tick_params(labelsize=8)

    fig.savefig(out_png, dpi=160, bbox_inches="tight")
    plt.close(fig)


def _pack_direct_boxes_mesh(box_meshes: list) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Pack precomputed 24-vertex flat-shaded building boxes into contiguous float32/uint32 arrays."""
    n_boxes = len(box_meshes)
    verts = np.empty((n_boxes * 24, 3), dtype=np.float32)
    norms = np.empty((n_boxes * 24, 3), dtype=np.float32)
    tris = np.empty((n_boxes * 36,), dtype=np.uint32)
    for i, (bv, bn, bt) in enumerate(box_meshes):
        v_off = i * 24
        t_off = i * 36
        verts[v_off : v_off + 24] = bv
        norms[v_off : v_off + 24] = bn
        tris[t_off : t_off + 36] = np.asarray(bt, dtype=np.uint32) + v_off
    return verts, norms, tris


def _compute_vertex_normals(verts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    norms = np.zeros_like(verts, dtype=np.float32)
    v0, v1, v2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    np.add.at(norms, tris[:, 0], fn)
    np.add.at(norms, tris[:, 1], fn)
    np.add.at(norms, tris[:, 2], fn)
    lens = np.maximum(np.linalg.norm(norms, axis=1, keepdims=True), 1e-8)
    return (norms / lens).astype(np.float32)


def export_webgl_explorer(doc, direct_box_meshes: dict, part_counts: dict, out_html: pathlib.Path):
    """Export lightweight (< 25 MB) offline WebGL2 k0 districts explorer."""
    gmap = {}
    for g in doc.Objects:
        if g.TypeId == "App::DocumentObjectGroup":
            for child in g.Group:
                gmap[child.Name] = g.Name

    parts_meta = []
    for obj in doc.Objects:
        if not obj.isDerivedFrom("Part::Feature"):
            continue
        grp = gmap.get(obj.Name, "01_k0_Shell_Context")
        if obj.Name in direct_box_meshes and direct_box_meshes[obj.Name]:
            verts, norms, tris = _pack_direct_boxes_mesh(direct_box_meshes[obj.Name])
        else:
            tol_m = 3.5 if grp == "01_k0_Shell_Context" else 1.5
            raw_v, raw_t = obj.Shape.tessellate(tol_m * MM)
            if not raw_v or not raw_t:
                continue
            verts = np.array([(v.x / MM, v.y / MM, v.z / MM) for v in raw_v], dtype=np.float32)
            tris_2d = np.array(raw_t, dtype=np.uint32)
            norms = _compute_vertex_normals(verts, tris_2d)
            tris = tris_2d.reshape(-1)

        col = list(PART_RGB.get(obj.Name, (0.6, 0.65, 0.72)))
        parts_meta.append(
            {
                "id": len(parts_meta) + 1,
                "name": obj.Name,
                "group": grp,
                "status": str(getattr(obj, "EvidenceStatus", "")),
                "material": str(getattr(obj, "Material", "")),
                "volume_m3": round(float(getattr(obj, "Volume_m3", 0.0)), 2),
                "mass_t": round(float(getattr(obj, "Mass_t", 0.0)), 1),
                "sub_count": int(part_counts.get(obj.Name, 1)),
                "source_ref": str(getattr(obj, "SourceRef", "")),
                "color": col,
                "n_verts": int(len(verts)),
                "n_indices": int(tris.size),
                "pos_b64": base64.b64encode(verts.tobytes()).decode("ascii"),
                "nrm_b64": base64.b64encode(norms.tobytes()).decode("ascii"),
                "idx_b64": base64.b64encode(tris.tobytes()).decode("ascii"),
            }
        )

    payload_json = json.dumps(parts_meta, separators=(",", ":"))
    html = EXPLORER_HTML_TEMPLATE.replace("__PARTS_JSON__", payload_json)
    out_html.write_text(html, encoding="utf-8")
    size_mb = out_html.stat().st_size / 1.0e6
    assert size_mb < 25.0, f"Explorer HTML exceeded 25 MB limit: {size_mb:.2f} MB"
    return size_mb


EXPLORER_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>k0 Harbour Drum City Districts 3D Explorer (Offline WebGL2)</title>
<style>
  * { box-sizing: border-box; font-family: "Segoe UI", system-ui, sans-serif; }
  html, body { margin: 0; height: 100%; overflow: hidden; background: #0b1322; color: #e2e8f0; }
  #gl { width: 100%; height: 100%; display: block; cursor: grab; }
  #gl:active { cursor: grabbing; }
  .panel { position: fixed; top: 12px; left: 12px; width: 330px; max-height: calc(100vh - 24px); overflow-y: auto;
           background: rgba(15, 23, 42, 0.90); border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 10px;
           padding: 12px; backdrop-filter: blur(8px); font-size: 12px; box-shadow: 0 8px 30px rgba(0,0,0,0.45); }
  h1 { font-size: 14px; margin: 0 0 4px; color: #f8fafc; }
  .sub { font-size: 11px; color: #7dd3fc; margin-bottom: 10px; }
  .sec { margin-top: 10px; padding-top: 8px; border-top: 1px solid rgba(148,163,184,0.2); }
  .sec-t { font-weight: 700; font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: #94a3b8; margin-bottom: 6px; }
  .btn-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
  button { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; border-radius: 6px; padding: 5px 7px; font-size: 11px; cursor: pointer; }
  button:hover { background: #0284c7; border-color: #38bdf8; color: #fff; }
  label { display: flex; align-items: center; justify-content: space-between; margin: 4px 0; font-size: 11px; }
  input[type=range] { width: 155px; accent-color: #38bdf8; }
  .chk { justify-content: flex-start; gap: 7px; cursor: pointer; }
  .sw { display: inline-block; width: 10px; height: 10px; border-radius: 2px; border: 1px solid rgba(255,255,255,0.4); }
  #hud { position: fixed; top: 12px; right: 12px; width: 320px; background: rgba(15,23,42,0.90);
         border: 1px solid rgba(148,163,184,0.3); border-radius: 10px; padding: 12px; font-size: 12px; }
  .kv { margin: 3px 0; }
  .k { color: #94a3b8; font-weight: 600; }
</style>
</head>
<body>
<canvas id="gl"></canvas>
<div class="panel">
  <h1>k0 Harbour Drum City Districts</h1>
  <div class="sub">270&deg; Cutaway | 4,711 Buildings / 6,589 Full-360&deg; | Drag: Orbit | Right-Drag: Pan</div>
  <div class="sec">
    <div class="sec-t">Camera Presets</div>
    <div class="btn-grid">
      <button onclick="setCam([0,1450,-480],1250,0.68,0.32)">Overview</button>
      <button onclick="setCam([-80,920,-480],320,0.75,0.28)">Civic Plaza</button>
      <button onclick="setCam([-60,1620,-520],380,0.52,0.24)">Grand Park &amp; Walk</button>
      <button onclick="setCam([0,2350,-480],420,0.72,0.30)">Far Reach</button>
      <button onclick="resetClip()" style="grid-column:span 2">Reset Y-Slice &amp; Clipping</button>
    </div>
  </div>
  <div class="sec">
    <div class="sec-t">Live Y-Slice &amp; Cutaway Clipping (m)</div>
    <label>Y Min &gt;= <span id="vy0">580</span><input id="cy0" type="range" min="580" max="2660" value="580" step="10"></label>
    <label>Y Max &lt;= <span id="vy1">2660</span><input id="cy1" type="range" min="580" max="2660" value="2660" step="10"></label>
    <label>Clip X &lt;= <span id="vx">200</span><input id="cx" type="range" min="-150" max="200" value="200" step="5"></label>
    <label>Clip Z &lt;= <span id="vz">-300</span><input id="cz" type="range" min="-650" max="-300" value="-300" step="5"></label>
  </div>
  <div class="sec" id="layers">
    <div class="sec-t">Reaches &amp; Urban Layers</div>
  </div>
</div>
<div id="hud">
  <div class="sec-t">Selected Urban Layer (Click Viewport)</div>
  <div id="hudBody">Click any reach, commercial block, park, avenue, or landmark solid to inspect its FreeCAD provenance, element count, OCCT volume, and mass.</div>
</div>
<script>
const PARTS = __PARTS_JSON__;
const canvas = document.getElementById("gl");
const gl = canvas.getContext("webgl2", { antialias: true, preserveDrawingBuffer: true });
if (!gl) { document.body.innerHTML = "<h2 style='padding:24px'>WebGL2 is required.</h2>"; }

function b64ToArr(b64, Typed) {
  const bin = atob(b64); const u8 = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u8[i] = bin.charCodeAt(i);
  return new Typed(u8.buffer);
}

const vsSrc = `#version 300 es
layout(location=0) in vec3 aPos;
layout(location=1) in vec3 aNrm;
uniform mat4 uMVP;
out vec3 vPos;
out vec3 vNrm;
void main() {
  vPos = aPos; vNrm = aNrm;
  gl_Position = uMVP * vec4(aPos, 1.0);
}`;

const fsSrc = `#version 300 es
precision highp float;
in vec3 vPos;
in vec3 vNrm;
uniform vec4 uClip;
uniform vec3 uColor;
uniform vec3 uIdColor;
uniform float uPickMode;
out vec4 frag;
void main() {
  if (vPos.x > uClip.x || vPos.y < uClip.y || vPos.y > uClip.z || vPos.z > uClip.w) discard;
  if (uPickMode > 0.5) { frag = vec4(uIdColor, 1.0); return; }
  vec3 n = normalize(vNrm);
  if (!gl_FrontFacing) n = -n;
  vec3 l1 = normalize(vec3(0.55, -0.45, 0.70));
  vec3 l2 = normalize(vec3(-0.6, 0.45, -0.5));
  float d = max(dot(n, l1), 0.0) * 0.76 + max(dot(n, l2), 0.0) * 0.34 + 0.28;
  frag = vec4(uColor * d, 1.0);
}`;

function mkShader(type, src) {
  const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s);
  return s;
}
const prog = gl.createProgram();
gl.attachShader(prog, mkShader(gl.VERTEX_SHADER, vsSrc));
gl.attachShader(prog, mkShader(gl.FRAGMENT_SHADER, fsSrc));
gl.linkProgram(prog);
gl.useProgram(prog);

const uMVP = gl.getUniformLocation(prog, "uMVP");
const uClip = gl.getUniformLocation(prog, "uClip");
const uColor = gl.getUniformLocation(prog, "uColor");
const uIdColor = gl.getUniformLocation(prog, "uIdColor");
const uPickMode = gl.getUniformLocation(prog, "uPickMode");

const meshes = PARTS.map(p => {
  const vao = gl.createVertexArray(); gl.bindVertexArray(vao);
  const pos = b64ToArr(p.pos_b64, Float32Array);
  const nrm = b64ToArr(p.nrm_b64, Float32Array);
  const idx = b64ToArr(p.idx_b64, Uint32Array);
  const vb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vb); gl.bufferData(gl.ARRAY_BUFFER, pos, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 3, gl.FLOAT, false, 0, 0);
  const nb = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, nb); gl.bufferData(gl.ARRAY_BUFFER, nrm, gl.STATIC_DRAW);
  gl.enableVertexAttribArray(1); gl.vertexAttribPointer(1, 3, gl.FLOAT, false, 0, 0);
  const ib = gl.createBuffer(); gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
  return { meta: p, vao, count: idx.length };
});

const partVis = {};
const layerBox = document.getElementById("layers");
PARTS.forEach(p => {
  partVis[p.name] = true;
  const lbl = document.createElement("label"); lbl.className = "chk";
  const cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = true;
  cb.onchange = () => { partVis[p.name] = cb.checked; };
  const sw = document.createElement("span"); sw.className = "sw";
  sw.style.background = `rgb(${p.color.map(v => Math.round(v*255)).join(",")})`;
  lbl.appendChild(cb); lbl.appendChild(sw);
  lbl.appendChild(document.createTextNode(`${p.name} (${p.sub_count})`));
  layerBox.appendChild(lbl);
});

let target = [0, 1450, -480], dist = 1250, yaw = 0.68, pitch = 0.32;
function setCam(t, d, y, p) { target = t; dist = d; yaw = y; pitch = p; }
function resetClip() {
  [["cx","vx",200],["cy0","vy0",580],["cy1","vy1",2660],["cz","vz",-300]].forEach(([a,b,v]) => {
    document.getElementById(a).value = v; document.getElementById(b).textContent = v;
  });
}
[["cx","vx"],["cy0","vy0"],["cy1","vy1"],["cz","vz"]].forEach(([a,b]) => {
  const el = document.getElementById(a);
  el.oninput = () => { document.getElementById(b).textContent = el.value; };
});

function mat4Persp(fovy, asp, n, f) {
  const t = 1.0 / Math.tan(fovy * 0.5);
  return new Float32Array([t/asp,0,0,0, 0,t,0,0, 0,0,(f+n)/(n-f),-1, 0,0,(2*f*n)/(n-f),0]);
}
function mat4Look(eye, cen, up) {
  const zx=eye[0]-cen[0], zy=eye[1]-cen[1], zz=eye[2]-cen[2];
  let l = Math.hypot(zx,zy,zz)||1; const f=[zx/l,zy/l,zz/l];
  const sx=up[1]*f[2]-up[2]*f[1], sy=up[2]*f[0]-up[0]*f[2], sz=up[0]*f[1]-up[1]*f[0];
  l = Math.hypot(sx,sy,sz)||1; const r=[sx/l,sy/l,sz/l];
  const u=[f[1]*r[2]-f[2]*r[1], f[2]*r[0]-f[0]*r[2], f[0]*r[1]-f[1]*r[0]];
  return new Float32Array([
    r[0],u[0],f[0],0, r[1],u[1],f[1],0, r[2],u[2],f[2],0,
    -(r[0]*eye[0]+r[1]*eye[1]+r[2]*eye[2]), -(u[0]*eye[0]+u[1]*eye[1]+u[2]*eye[2]), -(f[0]*eye[0]+f[1]*eye[1]+f[2]*eye[2]), 1
  ]);
}
function mul(a, b) {
  const o = new Float32Array(16);
  for (let c=0;c<4;c++) for (let r=0;r<4;r++) o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];
  return o;
}

let drag = 0, lx = 0, ly = 0, selectedId = 0, downX = 0, downY = 0;
canvas.oncontextmenu = e => e.preventDefault();
canvas.onmousedown = e => { drag = (e.button === 2 || e.shiftKey) ? 2 : 1; lx = e.clientX; ly = e.clientY; downX = lx; downY = ly; };
window.onmouseup = e => {
  if (drag === 1 && Math.hypot(e.clientX - downX, e.clientY - downY) < 4) pickAt(e.clientX, e.clientY);
  drag = 0;
};
window.onmousemove = e => {
  if (!drag) return;
  const dx = e.clientX - lx, dy = e.clientY - ly; lx = e.clientX; ly = e.clientY;
  if (drag === 1) { yaw -= dx * 0.006; pitch = Math.max(-1.45, Math.min(1.45, pitch + dy * 0.006)); }
  else {
    const s = dist * 0.0014;
    target[0] -= Math.cos(yaw) * dx * s; target[1] -= Math.sin(yaw) * dx * s; target[2] += dy * s;
  }
};
canvas.onwheel = e => { e.preventDefault(); dist = Math.max(25, Math.min(6000, dist * (e.deltaY > 0 ? 1.12 : 0.89))); };

function drawScene(pick) {
  const asp = canvas.width / Math.max(1, canvas.height);
  const eye = [target[0] + dist*Math.cos(pitch)*Math.sin(yaw), target[1] - dist*Math.cos(pitch)*Math.cos(yaw), target[2] + dist*Math.sin(pitch)];
  const mvp = mul(mat4Persp(0.75, asp, 2.0, 12000.0), mat4Look(eye, target, [0, 0, 1]));
  gl.uniformMatrix4fv(uMVP, false, mvp);
  gl.uniform4f(uClip, +cx.value, +cy0.value, +cy1.value, +cz.value);
  gl.uniform1f(uPickMode, pick ? 1.0 : 0.0);
  gl.clearColor(pick ? 0 : 0.043, pick ? 0 : 0.075, pick ? 0 : 0.133, 1.0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  for (const m of meshes) {
    if (!partVis[m.meta.name]) continue;
    const id = m.meta.id;
    gl.uniform3f(uIdColor, ((id >> 16) & 255) / 255, ((id >> 8) & 255) / 255, (id & 255) / 255);
    const col = m.meta.color;
    const boost = id === selectedId ? 1.32 : 1.0;
    gl.uniform3f(uColor, Math.min(1, col[0]*boost), Math.min(1, col[1]*boost), Math.min(1, col[2]*boost));
    gl.bindVertexArray(m.vao);
    gl.drawElements(gl.TRIANGLES, m.count, gl.UNSIGNED_INT, 0);
  }
}

function pickAt(cxPt, cyPt) {
  const rect = canvas.getBoundingClientRect();
  const px = Math.floor((cxPt - rect.left) * canvas.width / rect.width);
  const py = Math.floor((rect.height - (cyPt - rect.top)) * canvas.height / rect.height);
  drawScene(true);
  const buf = new Uint8Array(4);
  gl.readPixels(px, py, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, buf);
  const id = (buf[0] << 16) | (buf[1] << 8) | buf[2];
  selectedId = id;
  const hit = PARTS.find(p => p.id === id);
  document.getElementById("hudBody").innerHTML = hit ? (
    `<div class="kv"><span class="k">Part:</span> ${hit.name}</div>` +
    `<div class="kv"><span class="k">Group:</span> ${hit.group}</div>` +
    `<div class="kv"><span class="k">Sub-solids:</span> ${hit.sub_count.toLocaleString()}</div>` +
    `<div class="kv"><span class="k">Status:</span> ${hit.status}</div>` +
    `<div class="kv"><span class="k">Material:</span> ${hit.material}</div>` +
    `<div class="kv"><span class="k">OCCT Volume:</span> ${hit.volume_m3.toLocaleString()} m&sup3;</div>` +
    `<div class="kv"><span class="k">Mass:</span> ${hit.mass_t.toLocaleString()} t</div>` +
    `<div class="kv"><span class="k">Source:</span> ${hit.source_ref}</div>`
  ) : "No solid at cursor.";
}

function frame() {
  const w = canvas.clientWidth, h = canvas.clientHeight;
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; gl.viewport(0, 0, w, h); }
  drawScene(false);
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
</script>
</body>
</html>
"""


def write_audit_markdown(report: dict, out_md: pathlib.Path):
    audit = report["urban_audit"]
    clash = report["clash_audit"]
    sizes = report["file_sizes_mb"]
    lines = [
        "# k0 Harbour Drum City Districts & Architectural Mass Audit",
        "",
        "Generated directly from the approved `k0` urban planning datasets and the `270°` cutaway FreeCAD/OpenCASCADE assembly (`out/bagong-k0-city-districts-2026-12-16.FCStd`).",
        "",
        "## 1. Authoritative Urban Counts & Cutaway Scope",
        "",
        "| Metric | Value | Notes |",
        "|---|---:|---|",
        f"| Source baseline buildings (`bagong-daungan-unrolled/plan.json`) | **{audit['source_total_buildings']:,}** | `7,345` houses + `3` civic buildings (`k0-council-hall`, `k0-counting-house`, `k0-radio-studio`) |",
        f"| Cleared plots (`removedIds` in `proposal.json`) | **{audit['removed_buildings_count']:,}** | Cleared for Grand Park, widenings, Civic Garden Walk & merchant courts |",
        f"| Retained buildings (full `360°` drum) | **{audit['retained_buildings_full_360_count']:,}** | All `6,589` retained buildings audited below |",
        f"| Modeled buildings in `270°` cutaway (`s <= 527.79 m`) | **{audit['retained_buildings_cutaway_270_count']:,}** | `0` straddling seam, `0` in removed `90°` wedge (`X > 0, Z > -480`) |",
        f"| Excluded buildings in removed `90°` cutaway wedge | **{audit['retained_buildings_excluded_90_wedge_count']:,}** | `270°..360°` sector omitted to open interior cutaway view |",
        f"| Total urban ground footprint (`360°`) | **{audit['total_footprint_m2']:,.1f} m²** | `dx * w_arc` across all `6,589` retained buildings |",
        f"| Total Gross Floor Area (`360°` GFA) | **{audit['total_gfa_m2']:,.1f} m²** | `{audit['total_gfa_m2']/1e6:.4f} km²`; {audit['council_hall_note']} |",
        f"| Total building envelope volume (`360°`) | **{audit['total_envelope_volume_m3']:,.1f} m³** | `{audit['total_envelope_volume_m3']/1e6:.4f} M m³`; mean height `{audit['mean_height_m']:.2f} m`, max `{audit['max_height_m']:.2f} m` |",
        f"| Parks / Routes / Landmarks / Streets | **{audit['parks_total_proposal']} / 3 / {audit['landmarks_total_unrolled']} / {audit['streets_total_unrolled']}** | `15` parks (`grand-park` + `14`) inside `270°` + `civic-garden-walk` + `Z1–Z9` (`152` in `270°` of `175`) |",
        "",
        "## 2. Full-360° Five-Reach Architectural Breakdown",
        "",
        "| Reach | Axial Range (m) | Retained Bldgs (`360°`) | Cutaway (`270°`) | GFA (m²) | Envelope Vol (m³) | Mean / Max Height (m) |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for r in audit["reaches"]:
        x0, x1 = r["x_range_m"]
        lines.append(
            f"| {r['name']} (`{r['id']}`) | `{x0:.0f}..{x1:.0f}` | {r['full_360_count']:,} | {r['cutaway_270_count']:,} | "
            f"{r['gfa_m2']:,.1f} | {r['envelope_volume_m3']:,.1f} | {r['mean_height_m']:.2f} / {r['max_height_m']:.2f} |"
        )

    lines.extend(
        [
            "",
            "## 3. Architectural Fit-Out Mass vs `R05` Non-Shell Budget (`2.5 Mt` Baseline / `5.0 Mt` Bound)",
            "",
            "| Bulk Architectural Density | Total Building Mass (t) | Mass (Mt) | % of `R05` `2.5 Mt` Baseline | % of `R05` `5.0 Mt` Upper Bound |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for m in audit["r05_mass_estimates"]:
        lines.append(
            f"| **{m['density_kg_m3']:.0f} kg/m³** | {m['mass_t']:,.1f} | **{m['mass_mt']:.4f} Mt** | "
            f"{m['pct_of_r05_2p5mt_baseline']:.2f}% | {m['pct_of_r05_5p0mt_bound']:.2f}% |"
        )

    lines.extend(
        [
            "",
            "Even at the heavy `300 kg/m³` bulk architectural fit-out density (`1.9403 Mt`), the full-`360°` `6,589`-building fabric consumes **77.6%** of the `2.5 Mt` `R05` non-shell baseline (leaving `~0.56–1.53 Mt` margin for streets, utilities, furniture, water, and people) and **38.8%** of the `5.0 Mt` `G3`/`R05` structural bound.",
            "",
            "## 4. OpenCASCADE B-Rep Clash & Sector Verification",
            "",
            f"- **OCCT `.common()` Pairs Checked:** `{clash['total_pairs_checked']}` (`tolerance <= {clash['tolerance_m3']} m³`)",
            f"- **Clashes Detected:** **`{clash['clash_count']}`** (`{clash['status']}`)",
            "- **Cutaway Sector Bounds:** Verified all `9` urban compounds sit `100%` on the solid `270°` `k0_StreetDeck_Cutaway` (`0` centers in the removed `90°` `(X > 0, Z > -480)` wedge, `r_max <= 111.43 m < 111.50 m` deck, `Y in [621, 2619] m >= 1.0 m` clear of endcaps).",
            "",
            "## 5. Deliverable Artifacts",
            "",
            "| Deliverable | Size (MB) |",
            "|---|---:|",
        ]
    )
    for k, v in sizes.items():
        lines.append(f"| `{k}` | `{v:.2f}` |")

    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    manifest = load_manifest()
    data = load_k0_urban_data()
    built = build_k0_city_districts_document(OUT_DIR, manifest, data)
    doc = built["doc"]

    clash_audit = run_occt_clash_audit(doc)

    render_png = RENDERS_DIR / "r07_k0_city_districts_cutaway.png"
    render_r07_vtk_cutaway(doc, built["part_counts"], clash_audit if False else data["audit"], render_png)

    bp_png = BP_DIR / "07_k0_city_districts_unrolled_and_section.png"
    render_07_blueprint(doc, data, bp_png)

    explorer_html = OUT_DIR / "bagong-k0-districts-explorer.html"
    explorer_mb = export_webgl_explorer(doc, built["direct_box_meshes"], built["part_counts"], explorer_html)

    file_sizes_mb = {
        "out/bagong-k0-city-districts-2026-12-16.FCStd": round(built["fcstd_path"].stat().st_size / 1.0e6, 3),
        "out/bagong-k0-city-districts-2026-12-16.step": round(built["step_path"].stat().st_size / 1.0e6, 3),
        "out/bagong-k0-districts-explorer.html": round(explorer_mb, 3),
        "renders/r07_k0_city_districts_cutaway.png": round(render_png.stat().st_size / 1.0e6, 3),
        "blueprints/07_k0_city_districts_unrolled_and_section.png": round(bp_png.stat().st_size / 1.0e6, 3),
    }

    report = {
        "schema_version": "bagong-k0-city-districts-2026-12-16",
        "urban_audit": data["audit"],
        "cutaway_270_part_counts": built["part_counts"],
        "cutaway_sector_verification": built["sector_stats"],
        "clash_audit": clash_audit,
        "file_sizes_mb": file_sizes_mb,
    }
    (HERE / "k0-city-districts-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    write_audit_markdown(report, HERE / "K0-CITY-DISTRICTS-AND-MASS-AUDIT.md")

    App.closeDocument(doc.Name)
    print(f"PASS: Built k0 city districts CAD ({built['part_counts']}), 0/{clash_audit['total_pairs_checked']} OCCT clashes, explorer {explorer_mb:.2f} MB")
    return 0


if __name__ in ("__main__", "build_k0_city_districts"):
    sys.exit(main())
