"""Tier-9 Master Orchestrator, OCCT Clash Auditor, VTK Studio Renderer, Blueprint & WebGL2 Explorer
for Bagong Daungan All-8-Drums (k0-k7) Master Districts & Mirrored 4-Tier Farm (2026-12-16).

Builds:
  - `out/bagong-all-drums-districts-2026-12-16.{FCStd,step}`
  - `all-drums-districts-report.json` & `ALL-DRUMS-DISTRICTS-SUMMARY.md`
  - `renders/r09_all_8_drums_districts_master_cutaway.png` (2000x1300 VTK studio cutaway)
  - `blueprints/09_all_8_drums_spin_and_districts_map.png` (Y=1000 m 8-drum spin map + capacity/decisions)
  - `out/bagong-all-drums-districts-explorer.html` (offline WebGL2 interactive 3D explorer, < 25 MB)

Note: `import FreeCAD as App` and `import Part` MUST precede all stdlib/third-party imports (`Init.py` guard).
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
from matplotlib.patches import Arc, Circle, FancyArrowPatch, Patch
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import vtk

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from cad_builders.all_drums_districts import (
    C_FAMILY_CAP,
    C_FAMILY_HULL,
    C_FARM_COOL,
    C_FARM_COHORT_A,
    C_FARM_COHORT_B,
    C_FARM_DECK,
    C_FARM_POND,
    C_FARM_TRUSS,
    C_HARB_LINER,
    C_HOSPITAL,
    C_PRECINCT,
    C_SANCTUARY,
    C_WORKSHOP,
    DRUM_PLAN_METRICS,
    build_all_drums_districts_document,
)
from cad_builders.city_districts import (
    C_COMM_Z,
    C_LANDMARK,
    REACH_COLORS,
)
from cad_builders.primitives import MM, checked_compound, load_manifest

OUT_DIR = HERE / "out"
RENDERS_DIR = HERE / "renders"
BP_DIR = HERE / "blueprints"
VOL_TOL_MM3 = 1.0e6  # 1e-3 m^3


def _check_pair(sa, sb, name_a: str, name_b: str, desc: str) -> dict:
    if not sa.BoundBox.intersect(sb.BoundBox):
        vol_m3 = 0.0
    else:
        inter = sa.common(sb)
        vol_m3 = float(inter.Volume) / 1.0e9
    passed = (vol_m3 * 1.0e9) <= VOL_TOL_MM3
    return {
        "pair": [name_a, name_b],
        "description": desc,
        "overlap_volume_m3": round(vol_m3, 6),
        "status": "PASS" if passed else "CLASH",
    }


def run_occt_clash_audit(doc, manifest: dict) -> dict:
    """Run >= 28 real OCCT .common() clash checks across all 8 drums, farms, and Harbour."""
    shapes = {o.Name: o.Shape for o in doc.Objects if o.isDerivedFrom("Part::Feature")}
    slots = manifest["coordinate_frame"]["drum_slots"]
    results = []

    for sl in slots:
        kid = sl["id_evidence"]
        hull = f"{kid}_G3_Hull_Cutaway"
        caps = f"{kid}_Endcaps_G3_400"

        if sl["kind"] == "city":
            deck = f"{kid}_StreetDeck_Cutaway"
            lms = f"{kid}_DistrictLandmarksAndNodes"
            reach_comp = checked_compound([shapes[f"{kid}_Reach{i}_ZoneBand"] for i in range(1, 6)], f"{kid}_reaches")

            results.append(_check_pair(shapes[lms], shapes[deck], lms, deck, f"{kid} district landmarks/massing vs 112 m street deck"))
            results.append(_check_pair(shapes[lms], shapes[hull], lms, hull, f"{kid} district landmarks/massing vs 118 m G3 hull"))
            results.append(_check_pair(shapes[lms], shapes[caps], lms, caps, f"{kid} district landmarks/massing vs G3_400 endcaps"))
            results.append(_check_pair(reach_comp, shapes[deck], f"{kid}_ReachZones_1to5", deck, f"{kid} 5 reach zone bands vs 112 m street deck"))
            results.append(_check_pair(shapes[lms], reach_comp, lms, f"{kid}_ReachZones_1to5", f"{kid} landmarks/massing vs 5 reach zone bands"))
            results.append(_check_pair(shapes[deck], shapes[hull], deck, hull, f"{kid} 112 m street deck vs 118 m G3 hull"))
        else:
            decks = f"{kid}_Farm_4TierDecks"
            truss = f"{kid}_Farm_SpiderTrusses"
            cool = f"{kid}_Farm_CoolingMains_2x700MW"
            crops_comp = checked_compound(
                [
                    shapes[f"{kid}_Farm_CohortA_CropBays"],
                    shapes[f"{kid}_Farm_CohortB_CropBays"],
                    shapes[f"{kid}_Farm_AquaculturePondBays"],
                ],
                f"{kid}_crops_ponds",
            )
            results.append(_check_pair(crops_comp, shapes[decks], f"{kid}_Farm_CropAndPondBays", decks, f"{kid} Cohort A/B & aquaculture bays vs 4-tier decks"))
            results.append(_check_pair(crops_comp, shapes[truss], f"{kid}_Farm_CropAndPondBays", truss, f"{kid} Cohort A/B & aquaculture bays vs spider trusses"))
            results.append(_check_pair(shapes[decks], shapes[truss], decks, truss, f"{kid} 4-tier decks vs 12 spider trusses"))
            results.append(_check_pair(shapes[decks], shapes[hull], decks, hull, f"{kid} 4-tier decks vs 118 m G3 hull"))
            results.append(_check_pair(shapes[cool], shapes[decks], cool, decks, f"{kid} dual 700 MW cooling mains vs 4-tier decks"))
            results.append(_check_pair(shapes[cool], shapes[caps], cool, caps, f"{kid} dual 700 MW cooling mains vs G3_400 endcaps"))

        # Drum vs Harbour clearance
        results.append(_check_pair(shapes[hull], shapes["Harbour_Context_Cutaway"], hull, "Harbour_Context_Cutaway", f"{kid} G3 hull vs central Harbour liner/dome"))

    # Adjacent inter-drum clearance around R = 480 m ring
    for i in range(8):
        ka = slots[i]["id_evidence"]
        kb = slots[(i + 1) % 8]["id_evidence"]
        ha, hb = f"{ka}_G3_Hull_Cutaway", f"{kb}_G3_Hull_Cutaway"
        results.append(_check_pair(shapes[ha], shapes[hb], ha, hb, f"Inter-drum pillar clearance {ka} vs {kb}"))

    failures = [r for r in results if r["status"] != "PASS"]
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


def _project_world_to_pil(ren, wx: float, wy: float, wz: float, img_h: int) -> tuple[int, int]:
    coord = vtk.vtkCoordinate()
    coord.SetCoordinateSystemToWorld()
    coord.SetValue(wx, wy, wz)
    dx, dy = coord.GetComputedDisplayValue(ren)
    return int(round(dx)), int(round(img_h - dy))


def render_r09_vtk_cutaway(doc, part_colors: dict, manifest: dict, clash_audit: dict, out_png: pathlib.Path):
    """Render 2000x1300 VTK isometric cutaway showing Harbour + all 8 populated drums with k3/k5 highlighted."""
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(2000, 1300)
    rw.SetMultiSamples(4)

    ren = vtk.vtkRenderer()
    ren.GradientBackgroundOn()
    ren.SetBackground(0.048, 0.072, 0.115)
    ren.SetBackground2(0.105, 0.155, 0.235)
    ren.SetUseDepthPeeling(1)
    ren.SetMaximumNumberOfPeels(6)
    ren.SetOcclusionRatio(0.05)

    for pos, col, intensity in (
        ((3200.0, -3000.0, 3600.0), (1.0, 0.98, 0.94), 1.05),
        ((-3600.0, 1400.0, -2400.0), (0.72, 0.85, 1.0), 0.55),
        ((600.0, 4800.0, 3000.0), (0.95, 0.95, 1.0), 0.58),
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
        nm = obj.Name
        is_hull = "G3_Hull" in nm or "Endcaps" in nm or "Harbour_Context" in nm
        is_deck = "StreetDeck" in nm or "4TierDecks" in nm
        is_fam = nm.startswith("k3_") or nm.startswith("k5_")
        defl = 2.0 if (is_hull or is_deck) else 0.95
        pd = _shape_to_vtk_polydata(obj.Shape, deflection_m=defl, feature_angle=50.0)
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(pd)
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        rgb = part_colors.get(nm, (0.7, 0.75, 0.8))
        prop = actor.GetProperty()
        prop.SetColor(*rgb)
        if "G3_Hull" in nm:
            prop.SetOpacity(0.55 if is_fam else 0.34)
            prop.SetSpecular(0.45 if is_fam else 0.28)
        elif "Endcaps" in nm:
            prop.SetOpacity(0.75 if is_fam else 0.58)
            prop.SetSpecular(0.32)
        elif "Harbour_Context" in nm:
            prop.SetOpacity(0.52)
            prop.SetSpecular(0.25)
        elif is_deck:
            prop.SetOpacity(0.84)
            prop.SetSpecular(0.15)
        else:
            prop.SetOpacity(1.0)
            prop.SetSpecular(0.22)
        prop.SetSpecularPower(24.0)
        prop.SetAmbient(0.28)
        prop.SetDiffuse(0.75)
        ren.AddActor(actor)

    cam = ren.GetActiveCamera()
    cam.SetPosition(1750.0, -1720.0, 1280.0)
    cam.SetFocalPoint(-20.0, 1220.0, -30.0)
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
    try:
        f_title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 29)
        f_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 18)
        f_tag = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 14)
        f_leg = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 14)
    except Exception:
        f_title = f_sub = f_tag = f_leg = ImageFont.load_default()

    # Header banner
    draw.rectangle([(0, 0), (im.width, 86)], fill=(11, 18, 30, 224))
    draw.line([(0, 86), (im.width, 86)], fill=(56, 189, 248, 225), width=3)
    draw.text(
        (24, 12),
        f"Bagong Daungan All-8-Drums Master Districts & 4-Tier Farms (0/{clash_audit['total_pairs_checked']} OCCT Clashes)",
        fill=(248, 250, 252, 255),
        font=f_title,
    )
    draw.text(
        (24, 50),
        "Decisions 0042:80-86 Locked | k3 Traders' (+2.93 rpm) + k5 Church-and-Mosque (-2.93 rpm) = 1.00 g Family Pair | Mirrored k2/k6 4-Tier Farms (9.752 km2)",
        fill=(148, 210, 245, 255),
        font=f_sub,
    )

    # Projected 3D callout tags for Harbour and all 8 drums
    slots = manifest["coordinate_frame"]["drum_slots"]
    tag_offsets = {
        "k0": (-35, 42),
        "k1": (58, 26),
        "k2": (72, 4),
        "k3": (68, -26),
        "k4": (-10, -48),
        "k5": (-195, -28),
        "k6": (-195, 8),
        "k7": (-250, 38),
    }
    hx, hy = _project_world_to_pil(ren, 0.0, 260.0, 0.0, im.height)
    draw.rounded_rectangle([(hx - 74, hy - 14), (hx + 74, hy + 14)], radius=6, fill=(15, 23, 42, 215), outline=(96, 165, 250, 240), width=2)
    draw.text((hx - 64, hy - 9), "Harbour (0 g, 300m)", fill=(224, 242, 254, 255), font=f_tag)

    for sl in slots:
        kid = sl["id_evidence"]
        ax_x, ax_z = sl["xz_m"]
        sx, sy = _project_world_to_pil(ren, ax_x, 600.0, ax_z, im.height)
        ox, oy = tag_offsets.get(kid, (0, 0))
        bx, by = sx + ox, sy + oy
        sign = "+" if sl["spin_sign"] > 0 else "-"
        if sl["family_pair"]:
            txt = f"{kid} {sl['name']} ({sign}{sl['rpm']:.2f} rpm | 1g FAMILY)"
            bg = (14, 116, 144, 238)
            ec = (250, 204, 21, 255)
            tc = (254, 249, 195, 255)
        elif sl["kind"] == "farm":
            txt = f"{kid} {sl['name']} ({sign}{sl['rpm']:.2f} rpm | 4-Tier)"
            bg = (20, 83, 45, 228)
            ec = (74, 222, 128, 245)
            tc = (220, 252, 231, 255)
        else:
            txt = f"{kid} {sl['name']} ({sign}{sl['rpm']:.2f} rpm | {sl['gravity_g']:.2f}g)"
            bg = (15, 23, 42, 220)
            ec = (148, 163, 184, 230)
            tc = (241, 245, 249, 255)

        draw.line([(sx, sy), (bx + 45, by + 11)], fill=ec, width=2)
        tw = max(120, len(txt) * 7 + 16)
        draw.rounded_rectangle([(bx, by), (bx + tw, by + 24)], radius=6, fill=bg, outline=ec, width=2)
        draw.text((bx + 8, by + 4), txt, fill=tc, font=f_tag)

    # Bottom legend bar
    draw.rectangle([(0, im.height - 46), (im.width, im.height)], fill=(11, 18, 30, 224))
    legend_items = [
        ("1g Family Hull (k3/k5)", C_FAMILY_HULL),
        ("Reach 1 (Near)", REACH_COLORS["near"]),
        ("Reach 2", REACH_COLORS["near-middle"]),
        ("Reach 3 (Parks)", REACH_COLORS["middle"]),
        ("Reach 4", REACH_COLORS["far-middle"]),
        ("Reach 5 (Far)", REACH_COLORS["far"]),
        ("k3 Market / k5 Sanctuary", C_SANCTUARY),
        ("4-Tier Farm & Ponds", C_FARM_COHORT_A),
        ("Aquaculture Bays", C_FARM_POND),
    ]
    lx = 22
    ly = im.height - 31
    for lbl, col in legend_items:
        rgb255 = tuple(int(c * 255) for c in col) + (255,)
        draw.rectangle([(lx, ly), (lx + 15, ly + 15)], fill=rgb255, outline=(226, 232, 240, 200))
        draw.text((lx + 21, ly - 1), lbl, fill=(241, 245, 249, 255), font=f_leg)
        lx += 24 + len(lbl) * 7 + 20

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


def _plot_slice_xz(ax, shape, y_m: float, color: str, lw: float = 1.2, label=None):
    used = label
    for coords in _wire_loops_2d_xz(shape, y_m):
        ax.plot([c[0] for c in coords], [c[1] for c in coords], color=color, linewidth=lw, label=used)
        used = None


def _draw_spin_arrow(ax, ax_x: float, ax_z: float, spin_sign: int, rpm: float, radius: float = 148.0, is_family: bool = False):
    """Draw curved CW (+1) or CCW (-1) spin indicator arrow outside drum cross-section."""
    col = "#DC2626" if is_family else ("#0284C7" if spin_sign > 0 else "#7C3AED")
    lw = 2.0 if is_family else 1.4
    arc = Arc((ax_x, ax_z), 2 * radius, 2 * radius, angle=0, theta1=20, theta2=160, color=col, linewidth=lw, zorder=6)
    ax.add_patch(arc)
    # Arrowhead at theta=20 (CW, spin_sign=+1) or theta=160 (CCW, spin_sign=-1)
    if spin_sign > 0:
        p0 = (ax_x + radius * math.cos(math.radians(32)), ax_z + radius * math.sin(math.radians(32)))
        p1 = (ax_x + radius * math.cos(math.radians(18)), ax_z + radius * math.sin(math.radians(18)))
    else:
        p0 = (ax_x + radius * math.cos(math.radians(148)), ax_z + radius * math.sin(math.radians(148)))
        p1 = (ax_x + radius * math.cos(math.radians(162)), ax_z + radius * math.sin(math.radians(162)))
    ax.annotate("", xy=p1, xytext=p0, arrowprops=dict(arrowstyle="-|>,head_length=0.5,head_width=0.35", color=col, lw=lw), zorder=7)


def render_09_blueprint(doc, manifest: dict, clash_audit: dict, out_png: pathlib.Path):
    """Render 2-panel blueprint: Y = 1,000 m 8-drum OCCT cross-section w/ spin arrows + floor capacities & 0042:80-86."""
    BP_DIR.mkdir(parents=True, exist_ok=True)
    shapes = {o.Name: o.Shape for o in doc.Objects if o.isDerivedFrom("Part::Feature")}
    slots = manifest["coordinate_frame"]["drum_slots"]

    fig = plt.figure(figsize=(17.0, 9.6), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    gs = fig.add_gridspec(2, 2, width_ratios=[1.10, 1.0], height_ratios=[1.0, 1.05], hspace=0.30, wspace=0.38)

    ax_sec = fig.add_subplot(gs[:, 0])
    ax_bar = fig.add_subplot(gs[0, 1])
    ax_dec = fig.add_subplot(gs[1, 1])

    # --- Left Panel: Y = 1,000 m 8-Drum OCCT Cross-Section + Spin & Balance ---
    ax_sec.set_facecolor("#F8FAFC")
    ax_sec.grid(True, color="#CBD5E1", linewidth=0.5)
    ax_sec.set_title(
        "Bagong Daungan Y = 1,000 m Cross-Section\n(OCCT Exact Slice | 270 deg Cutaways & Spin Balance)",
        fontsize=10.8,
        fontweight="bold",
        color="#0F172A",
        pad=8,
    )
    ax_sec.add_patch(Circle((0, 0), 480.0, fill=False, edgecolor="#94A3B8", linestyle="--", linewidth=0.9))
    _plot_slice_xz(ax_sec, shapes["Harbour_Context_Cutaway"], 1000.0, "#1D4ED8", lw=2.0, label="Harbour Liner (R=150 m, 0 g)")

    for i, sl in enumerate(slots):
        kid = sl["id_evidence"]
        ax_x, ax_z = sl["xz_m"]
        is_fam = bool(sl["family_pair"])
        is_farm = sl["kind"] == "farm"
        hull_col = "#0284C7" if is_fam else "#1E293B"
        _plot_slice_xz(ax_sec, shapes[f"{kid}_G3_Hull_Cutaway"], 1000.0, hull_col, lw=1.7 if is_fam else 1.2, label="1g Family Pair Hulls (k3/k5, 2.93 rpm)" if (is_fam and kid == "k3") else ("Standard Drum Hulls (2.00 rpm)" if i == 0 else None))
        if is_farm:
            _plot_slice_xz(ax_sec, shapes[f"{kid}_Farm_4TierDecks"], 1000.0, "#15803D", lw=1.1, label="Mirrored 4-Tier Farm Decks (k2/k6)" if kid == "k2" else None)
            _plot_slice_xz(ax_sec, shapes[f"{kid}_Farm_CoolingMains_2x700MW"], 1000.0, "#0284C7", lw=1.2)
        else:
            _plot_slice_xz(ax_sec, shapes[f"{kid}_StreetDeck_Cutaway"], 1000.0, "#D97706", lw=1.1, label="City Street Decks & Reach 3 Parks" if i == 0 else None)
            _plot_slice_xz(ax_sec, shapes[f"{kid}_DistrictLandmarksAndNodes"], 1000.0, "#0F766E" if is_fam else "#B45309", lw=1.0)

        if is_fam:
            ax_sec.add_patch(Circle((ax_x, ax_z), 132.0, fill=False, edgecolor="#F59E0B", linestyle="-.", linewidth=1.8, zorder=5))

        _draw_spin_arrow(ax_sec, ax_x, ax_z, int(sl["spin_sign"]), float(sl["rpm"]), radius=150.0, is_family=is_fam)
        sgn = "+" if sl["spin_sign"] > 0 else "-"
        spin_lbl = "CW" if sl["spin_sign"] > 0 else "CCW"
        fam_tag = " [1g FAM]" if is_fam else ""
        ax_sec.text(
            ax_x,
            ax_z - 22.0,
            f"{kid} {sl['name']}\n{sgn}{sl['rpm']:.2f} rpm ({spin_lbl})\n{sl['gravity_g']:.2f} g | mate {sl['mate']}{fam_tag}",
            ha="center",
            va="center",
            fontsize=7.3,
            fontweight="bold",
            color="#9A3412" if is_fam else "#0F172A",
            bbox=dict(boxstyle="round,pad=0.22", fc="#FEF3C7" if is_fam else "#FFFFFF", alpha=0.92, ec="#F59E0B" if is_fam else "#94A3B8", lw=0.9 if is_fam else 0.6),
            zorder=10,
        )

    # Family pair coupling dashed link k3 <-> k5 and clean callout in open upper-right corner
    k3_xz = slots[3]["xz_m"]
    k5_xz = slots[5]["xz_m"]
    ax_sec.plot([k3_xz[0], k5_xz[0]], [k3_xz[1], k5_xz[1]], color="#DC2626", linestyle="--", linewidth=1.6, zorder=4)
    ax_sec.annotate(
        "LOCKED 1 g FAMILY PAIR (0042:80)\nk3 (+2.93 rpm) <-> k5 (-2.93 rpm)\n25k normal / 50k 90-day refuge | <=3 st",
        xy=(k3_xz[0] + 45.0, k3_xz[1] + 135.0),
        xytext=(340.0, 685.0),
        ha="center",
        va="center",
        fontsize=6.9,
        fontweight="bold",
        color="#991B1B",
        arrowprops=dict(arrowstyle="->", color="#DC2626", lw=1.2),
        bbox=dict(boxstyle="round,pad=0.24", fc="#FEE2E2", alpha=0.96, ec="#DC2626", lw=1.0),
        zorder=11,
    )

    ax_sec.text(0.0, 0.0, "Harbour\nR = 150 m\n0 g", ha="center", va="center", fontsize=8.0, fontweight="bold", color="#1E3A8A")
    # Net angular momentum check box cleanly centered below k0 without touching legend
    ax_sec.text(
        0.0,
        -740.0,
        "Net Angular Momentum (L210): (k0+2.00 + k1-2.00) + (k2+2.00 + k6-2.00) + (k3+2.93 + k5-2.93) + (k4-2.00 + k7+2.00)\n= 0.000 rpm * I  [EXACT COUNTER-ROTATION BALANCE]",
        ha="center",
        va="center",
        fontsize=6.5,
        fontweight="bold",
        color="#065F46",
        bbox=dict(boxstyle="round,pad=0.25", fc="#D1FAE5", ec="#059669", lw=1.0),
        zorder=11,
    )

    ax_sec.set_aspect("equal", "box")
    ax_sec.set_xlim(-780, 780)
    ax_sec.set_ylim(-820, 790)
    ax_sec.set_xlabel("X (m) [Drum Ring R = 480 m]", fontsize=9)
    ax_sec.set_ylabel("Z (m) [90 deg Cutaway Open in +dX, +dZ]", fontsize=9)
    ax_sec.legend(loc="upper left", fontsize=6.9, framealpha=0.95)
    ax_sec.tick_params(labelsize=8)

    # --- Top-Right Panel: Floor Area & Canopy Capacity Bar Chart ---
    ax_bar.set_facecolor("#F8FAFC")
    ax_bar.grid(True, axis="x", color="#CBD5E1", linewidth=0.5)
    ax_bar.set_title("Drum Floor & Crop Canopy Capacities (1.407 - 9.752 km2 | 8.445 km2 City + 9.752 km2 Farm)", fontsize=10.3, fontweight="bold", color="#0F172A", pad=8)

    bar_labels = [
        "k0 Harbour (Approved GFA)",
        "k1/k4/k7 City Shell (each)",
        "k3/k5 1g Family Shell (each)",
        "k2 / k6 4-Tier Farm (each)",
        "Active Crop Canopy (k2+k6)",
        "Total 6-City Floor Envelope",
        "Total 2-Farm Gross 4-Tier",
    ]
    bar_vals = [1.741, 1.407, 1.407, 4.876, 7.500, 8.445, 9.752]
    bar_cols = ["#D97706", "#64748B", "#0284C7", "#16A34A", "#15803D", "#334155", "#0D9488"]
    y_pos = np.arange(len(bar_labels))
    bars = ax_bar.barh(y_pos, bar_vals, color=bar_cols, height=0.62, edgecolor="#0F172A", linewidth=0.7, zorder=3)
    for bar, v in zip(bars, bar_vals):
        ax_bar.text(v + 0.14, bar.get_y() + 0.5 * bar.get_height(), f"{v:.3f} km2", va="center", ha="left", fontsize=8.0, fontweight="bold", color="#0F172A")
    ax_bar.set_yticks(y_pos)
    ax_bar.set_yticklabels(bar_labels, fontsize=8.0)
    ax_bar.invert_yaxis()
    ax_bar.set_xlim(0, 11.4)
    ax_bar.set_xlabel("Floor / Canopy Area (km2)", fontsize=9)
    ax_bar.tick_params(labelsize=8)

    # --- Bottom-Right Panel: Accepted Decisions 0042:80-86 & Audit Summary ---
    ax_dec.axis("off")
    ax_dec.set_title("Accepted Decisions 0042:80-86 & Tier-9 OCCT Verification", fontsize=10.3, fontweight="bold", color="#0F172A", pad=6)
    dec_rows = [
        ("0042:80", "1g Family Pair", "k3 (+2.93 rpm) + k5 (-2.93 rpm); 25k/50k refuge, <=3 st"),
        ("0042:81", "k1 Old Yard", "50% workshops + 4 work-courts + Shipyard Commons (~3.8 ha)"),
        ("0042:82", "k3 Traders'", "Twin Market Arcades + Lantern Park (~4.2 ha) + surge hostels"),
        ("0042:83", "k4 Crews'", "Reach 1 Muster Plaza + Hiring Halls + Rehab Clinic + Green"),
        ("0042:84", "k5 Church/Mosque", "Basilica (s=439.8 m) + dual end mosques (557.1, 615.8 m)"),
        ("0042:85", "k7 New Yard", "6 planned work blocks + Bazaar Green (~2.8 ha) + 3-5 st"),
        ("0042:86", "k2 & k6 Farms", "Mirrored 4-tier decks (R=112..82 m, 9.752 km2), 2x700 MW"),
        ("OCCT B-Rep", "Tier-9 Audit", f"0/{clash_audit['total_pairs_checked']} clashes (<=1e-3 m3) | k5 360 deg end-terrace bays"),
    ]
    y_cursor = 0.94
    for code, title_s, desc_s in dec_rows:
        is_audit = code == "OCCT B-Rep"
        fc = "#ECFDF5" if is_audit else ("#FEF3C7" if "80" in code or "82" in code or "84" in code else "#F1F5F9")
        ec = "#059669" if is_audit else ("#F59E0B" if "80" in code else "#94A3B8")
        ax_dec.text(
            0.01,
            y_cursor,
            f"{code:9s} | {title_s:16s} | {desc_s}",
            transform=ax_dec.transAxes,
            fontsize=7.4,
            fontfamily="DejaVu Sans",
            va="top",
            ha="left",
            color="#064E3B" if is_audit else "#0F172A",
            bbox=dict(boxstyle="round,pad=0.28", fc=fc, ec=ec, lw=0.8),
        )
        y_cursor -= 0.118

    fig.savefig(out_png, dpi=160, bbox_inches="tight")
    plt.close(fig)


def _compute_vertex_normals(verts: np.ndarray, tris: np.ndarray) -> np.ndarray:
    norms = np.zeros_like(verts, dtype=np.float32)
    v0, v1, v2 = verts[tris[:, 0]], verts[tris[:, 1]], verts[tris[:, 2]]
    fn = np.cross(v1 - v0, v2 - v0)
    np.add.at(norms, tris[:, 0], fn)
    np.add.at(norms, tris[:, 1], fn)
    np.add.at(norms, tris[:, 2], fn)
    lens = np.maximum(np.linalg.norm(norms, axis=1, keepdims=True), 1e-8)
    return (norms / lens).astype(np.float32)


def export_webgl_explorer(doc, part_colors: dict, part_counts: dict, manifest: dict, out_html: pathlib.Path) -> float:
    """Export lightweight (< 25 MB) offline WebGL2 All-8-Drums explorer with per-drum toggles & 1g family highlight."""
    gmap = {}
    for g in doc.Objects:
        if g.TypeId == "App::DocumentObjectGroup":
            for child in g.Group:
                gmap[child.Name] = g.Name

    slot_meta = {s["id_evidence"]: s for s in manifest["coordinate_frame"]["drum_slots"]}

    parts_meta = []
    for obj in doc.Objects:
        if not obj.isDerivedFrom("Part::Feature"):
            continue
        nm = obj.Name
        grp = gmap.get(nm, "01_Harbour_Context")
        drum_id = "Harbour"
        for kid in slot_meta:
            if nm.startswith(f"{kid}_"):
                drum_id = kid
                break

        # Adaptive tessellation tolerance to keep single-file HTML fast & < 25 MB across all 8 drums
        if "G3_Hull" in nm or "StreetDeck" in nm or "4TierDecks" in nm or "Harbour_Context" in nm:
            tol_m = 4.5
        elif "Endcaps" in nm or "ZoneBand" in nm or "CropBays" in nm or "PondBays" in nm:
            tol_m = 3.2
        elif "Trusses" in nm or "CoolingMains" in nm:
            tol_m = 2.5
        else:
            tol_m = 1.6

        raw_v, raw_t = obj.Shape.tessellate(tol_m * MM)
        if not raw_v or not raw_t:
            continue
        verts = np.array([(v.x / MM, v.y / MM, v.z / MM) for v in raw_v], dtype=np.float32)
        tris_2d = np.array(raw_t, dtype=np.uint32)
        norms = _compute_vertex_normals(verts, tris_2d)
        tris = tris_2d.reshape(-1)

        sl = slot_meta.get(drum_id)
        spin_str = f"{'+' if sl['spin_sign'] > 0 else '-'}{sl['rpm']:.2f} rpm ({sl['gravity_g']:.2f} g)" if sl else "0.00 rpm (0 g)"
        mate_str = sl["mate"] if sl else "center"
        is_fam = bool(sl["family_pair"]) if sl else False

        parts_meta.append(
            {
                "id": len(parts_meta) + 1,
                "name": nm,
                "drum": drum_id,
                "is_family": is_fam,
                "spin_info": spin_str,
                "mate": mate_str,
                "group": grp,
                "status": str(getattr(obj, "EvidenceStatus", "")),
                "material": str(getattr(obj, "Material", "")),
                "volume_m3": round(float(getattr(obj, "Volume_m3", 0.0)), 2),
                "mass_t": round(float(getattr(obj, "Mass_t", 0.0)), 1),
                "sub_count": int(part_counts.get(nm, 1)),
                "source_ref": str(getattr(obj, "SourceRef", "")),
                "color": list(part_colors.get(nm, (0.65, 0.70, 0.78))),
                "n_verts": int(len(verts)),
                "n_indices": int(tris.size),
                "pos_b64": base64.b64encode(verts.tobytes()).decode("ascii"),
                "nrm_b64": base64.b64encode(norms.tobytes()).decode("ascii"),
                "idx_b64": base64.b64encode(tris.tobytes()).decode("ascii"),
            }
        )

    drums_ui = [
        {"id": "Harbour", "label": "Harbour (R=150 m, 0 g)", "fam": False},
    ]
    for sl in manifest["coordinate_frame"]["drum_slots"]:
        sgn = "+" if sl["spin_sign"] > 0 else "-"
        tag = " [1g FAMILY]" if sl["family_pair"] else ""
        drums_ui.append(
            {
                "id": sl["id_evidence"],
                "label": f"{sl['id_evidence']} {sl['name']} ({sgn}{sl['rpm']:.2f} rpm){tag}",
                "fam": bool(sl["family_pair"]),
            }
        )

    html = (
        EXPLORER_HTML_TEMPLATE.replace("__PARTS_JSON__", json.dumps(parts_meta, separators=(",", ":")))
        .replace("__DRUMS_JSON__", json.dumps(drums_ui, separators=(",", ":")))
    )
    out_html.write_text(html, encoding="utf-8")
    size_mb = out_html.stat().st_size / 1.0e6
    assert size_mb < 25.0, f"Explorer HTML exceeded 25 MB limit: {size_mb:.2f} MB"
    return size_mb


EXPLORER_HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>Bagong Daungan All-8-Drums Districts 3D Explorer (Offline WebGL2)</title>
<style>
  * { box-sizing: border-box; font-family: "Segoe UI", system-ui, sans-serif; }
  html, body { margin: 0; height: 100%; overflow: hidden; background: #09111f; color: #e2e8f0; }
  #gl { width: 100%; height: 100%; display: block; cursor: grab; }
  #gl:active { cursor: grabbing; }
  .panel { position: fixed; top: 12px; left: 12px; width: 345px; max-height: calc(100vh - 24px); overflow-y: auto;
           background: rgba(15, 23, 42, 0.90); border: 1px solid rgba(56, 189, 248, 0.35); border-radius: 10px;
           padding: 12px; backdrop-filter: blur(8px); font-size: 12px; box-shadow: 0 8px 30px rgba(0,0,0,0.45); }
  h1 { font-size: 14px; margin: 0 0 4px; color: #f8fafc; }
  .sub { font-size: 11px; color: #7dd3fc; margin-bottom: 10px; }
  .sec { margin-top: 10px; padding-top: 8px; border-top: 1px solid rgba(148,163,184,0.2); }
  .sec-t { font-weight: 700; font-size: 11px; text-transform: uppercase; letter-spacing: 0.04em; color: #94a3b8; margin-bottom: 6px; }
  .btn-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 5px; }
  button { background: #1e293b; color: #e2e8f0; border: 1px solid #334155; border-radius: 6px; padding: 5px 7px; font-size: 11px; cursor: pointer; }
  button:hover { background: #0284c7; border-color: #38bdf8; color: #fff; }
  button.active { background: #0e7490; border-color: #facc15; color: #fef9c3; font-weight: 700; }
  label { display: flex; align-items: center; justify-content: space-between; margin: 4px 0; font-size: 11px; }
  input[type=range] { width: 165px; accent-color: #38bdf8; }
  .chk { justify-content: flex-start; gap: 7px; cursor: pointer; }
  .fam-lbl { color: #fde047; font-weight: 600; }
  #hud { position: fixed; top: 12px; right: 12px; width: 330px; background: rgba(15,23,42,0.90);
         border: 1px solid rgba(148,163,184,0.3); border-radius: 10px; padding: 12px; font-size: 12px; }
  .kv { margin: 3px 0; }
  .k { color: #94a3b8; font-weight: 600; }
</style>
</head>
<body>
<canvas id="gl"></canvas>
<div class="panel">
  <h1>Bagong Daungan All-8-Drums CAD</h1>
  <div class="sub">0042:80-86 | k3+k5 1g Family | Drag: Orbit | Right-Drag: Pan | Wheel: Zoom</div>
  <div class="sec">
    <div class="sec-t">View &amp; Highlight Presets</div>
    <div class="btn-grid">
      <button onclick="presetAll()">All 8 Drums</button>
      <button id="btnFam" onclick="presetFamily()">1g Family (k3 + k5)</button>
      <button onclick="presetHarbour()">Harbour Context</button>
      <button onclick="presetFarms()">Farms (k2 + k6)</button>
      <button onclick="setCam([0,1450,-480],780,0.65,0.32)">k0 Harbour Civic</button>
      <button onclick="setCam([-339,720,339],420,0.72,0.28)">k5 Mosques &amp; Basilica</button>
      <button onclick="resetClip()" style="grid-column:span 2">Reset Y-Slice &amp; Visibility</button>
    </div>
  </div>
  <div class="sec">
    <div class="sec-t">Live Y-Slice Clipping (m)</div>
    <label>Y Min &gt;= <span id="vy0">0</span><input id="cy0" type="range" min="0" max="2680" value="0" step="20"></label>
    <label>Y Max &lt;= <span id="vy1">2680</span><input id="cy1" type="range" min="0" max="2680" value="2680" step="20"></label>
  </div>
  <div class="sec" id="drums">
    <div class="sec-t">Drum Visibility Toggles</div>
  </div>
</div>
<div id="hud">
  <div class="sec-t">Selected Component (Click Viewport)</div>
  <div id="hudBody">Click any drum hull, reach zone band, district landmark, or 4-tier farm bay to inspect its spin, gravity, FreeCAD provenance, volume, and mass.</div>
</div>
<script>
const PARTS = __PARTS_JSON__;
const DRUMS = __DRUMS_JSON__;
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
uniform vec2 uYSlice;
uniform vec3 uColor;
uniform vec3 uIdColor;
uniform float uPickMode;
out vec4 frag;
void main() {
  if (vPos.y < uYSlice.x || vPos.y > uYSlice.y) discard;
  if (uPickMode > 0.5) { frag = vec4(uIdColor, 1.0); return; }
  vec3 n = normalize(vNrm);
  if (!gl_FrontFacing) n = -n;
  vec3 l1 = normalize(vec3(0.55, -0.45, 0.70));
  vec3 l2 = normalize(vec3(-0.60, 0.45, -0.50));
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
const uYSlice = gl.getUniformLocation(prog, "uYSlice");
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

const drumVis = {};
const drumChecks = {};
let familyHighlight = false;
const drumBox = document.getElementById("drums");
DRUMS.forEach(d => {
  drumVis[d.id] = true;
  const lbl = document.createElement("label");
  lbl.className = d.fam ? "chk fam-lbl" : "chk";
  const cb = document.createElement("input"); cb.type = "checkbox"; cb.checked = true;
  cb.onchange = () => { drumVis[d.id] = cb.checked; };
  drumChecks[d.id] = cb;
  lbl.appendChild(cb);
  lbl.appendChild(document.createTextNode(d.label));
  drumBox.appendChild(lbl);
});

let target = [0, 1250, 0], dist = 2650, yaw = 0.68, pitch = 0.36;
function setCam(t, d, y, p) { target = t; dist = d; yaw = y; pitch = p; }
function setVisibleOnly(ids) {
  DRUMS.forEach(d => {
    const v = ids.includes(d.id);
    drumVis[d.id] = v; drumChecks[d.id].checked = v;
  });
}
function presetAll() {
  familyHighlight = false;
  document.getElementById("btnFam").classList.remove("active");
  setVisibleOnly(DRUMS.map(d => d.id));
  setCam([0, 1250, 0], 2650, 0.68, 0.36);
}
function presetFamily() {
  familyHighlight = !familyHighlight;
  document.getElementById("btnFam").classList.toggle("active", familyHighlight);
  if (familyHighlight) {
    setVisibleOnly(["Harbour", "k3", "k5"]);
    setCam([0, 1250, 339], 1650, 0.55, 0.35);
  } else {
    presetAll();
  }
}
function presetHarbour() {
  familyHighlight = false;
  document.getElementById("btnFam").classList.remove("active");
  setVisibleOnly(["Harbour", "k0", "k1", "k7"]);
  setCam([0, 1050, -180], 1950, 0.62, 0.34);
}
function presetFarms() {
  familyHighlight = false;
  document.getElementById("btnFam").classList.remove("active");
  setVisibleOnly(["Harbour", "k2", "k6"]);
  setCam([0, 1250, 0], 1950, 0.62, 0.38);
}
function resetClip() {
  [["cy0", "vy0", 0], ["cy1", "vy1", 2680]].forEach(([a, b, v]) => {
    document.getElementById(a).value = v; document.getElementById(b).textContent = v;
  });
  presetAll();
}
[["cy0", "vy0"], ["cy1", "vy1"]].forEach(([a, b]) => {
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
canvas.onwheel = e => { e.preventDefault(); dist = Math.max(40, Math.min(9000, dist * (e.deltaY > 0 ? 1.12 : 0.89))); };

function drawScene(pick) {
  const asp = canvas.width / Math.max(1, canvas.height);
  const eye = [target[0] + dist*Math.cos(pitch)*Math.sin(yaw), target[1] - dist*Math.cos(pitch)*Math.cos(yaw), target[2] + dist*Math.sin(pitch)];
  const mvp = mul(mat4Persp(0.75, asp, 5.0, 18000.0), mat4Look(eye, target, [0, 0, 1]));
  gl.uniformMatrix4fv(uMVP, false, mvp);
  gl.uniform2f(uYSlice, +cy0.value, +cy1.value);
  gl.uniform1f(uPickMode, pick ? 1.0 : 0.0);
  gl.clearColor(pick ? 0 : 0.035, pick ? 0 : 0.066, pick ? 0 : 0.122, 1.0);
  gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  gl.enable(gl.DEPTH_TEST);
  for (const m of meshes) {
    if (!drumVis[m.meta.drum]) continue;
    const id = m.meta.id;
    gl.uniform3f(uIdColor, ((id >> 16) & 255) / 255, ((id >> 8) & 255) / 255, (id & 255) / 255);
    const col = m.meta.color;
    const boost = id === selectedId ? 1.35 : (familyHighlight && m.meta.is_family ? 1.18 : 1.0);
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
    `<div class="kv"><span class="k">Drum:</span> ${hit.drum} (${hit.spin_info}, mate ${hit.mate})</div>` +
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


def compute_bom_summary(doc, manifest: dict) -> dict:
    """Compute exact B-Rep volume & mass totals per drum and across the assembly."""
    slots = {s["id_evidence"]: s for s in manifest["coordinate_frame"]["drum_slots"]}
    per_drum = {"Harbour": {"parts": 0, "volume_m3": 0.0, "mass_t": 0.0}}
    for kid in slots:
        per_drum[kid] = {"parts": 0, "volume_m3": 0.0, "mass_t": 0.0}

    total_vol = 0.0
    total_mass = 0.0
    total_parts = 0
    for obj in doc.Objects:
        if not obj.isDerivedFrom("Part::Feature"):
            continue
        v = float(getattr(obj, "Volume_m3", 0.0))
        m = float(getattr(obj, "Mass_t", 0.0))
        total_vol += v
        total_mass += m
        total_parts += 1
        bucket = "Harbour"
        for kid in slots:
            if obj.Name.startswith(f"{kid}_"):
                bucket = kid
                break
        per_drum[bucket]["parts"] += 1
        per_drum[bucket]["volume_m3"] += v
        per_drum[bucket]["mass_t"] += m

    for k in per_drum:
        per_drum[k]["volume_m3"] = round(per_drum[k]["volume_m3"], 2)
        per_drum[k]["mass_t"] = round(per_drum[k]["mass_t"], 1)

    return {
        "total_freecad_parts": total_parts,
        "total_brep_volume_m3": round(total_vol, 2),
        "total_brep_mass_t": round(total_mass, 1),
        "per_drum": per_drum,
    }


def write_summary_markdown(report: dict, out_md: pathlib.Path):
    bom = report["bom_summary"]
    clash = report["clash_audit"]
    sizes = report["file_sizes_mb"]
    drums = report["drums_matrix"]
    lines = [
        "# Bagong Daungan All-8-Drums (`k0`–`k7`) Tier-9 Master Districts & Mirrored 4-Tier Farm Audit",
        "",
        "Generated directly from `bagong_cad_manifest.json`, `k1-k7-district-masterplan-proposals.md`, `k0` approved urban data, and the FreeCAD 26.3 / OpenCASCADE Tier-9 master assembly (`out/bagong-all-drums-districts-2026-12-16.FCStd`).",
        "",
        "## 1. Assembly B-Rep Totals & OCCT Clash Audit",
        "",
        f"- **FreeCAD `Part::Feature` Objects:** `{bom['total_freecad_parts']}` (`{report['total_sub_solids']:,}` sub-solids across Harbour + all 8 drums)",
        f"- **Total B-Rep Solid Volume:** `{bom['total_brep_volume_m3']:,.2f} m³`",
        f"- **Total B-Rep Cutaway Mass:** `{bom['total_brep_mass_t']:,.1f} t` (`{bom['total_brep_mass_t']/1e6:.4f} Mt`)",
        f"- **OCCT `.common()` Clash Audit:** **`{clash['clash_count']} / {clash['total_pairs_checked']}` clashes** (`tolerance <= {clash['tolerance_m3']} m³`, status `{clash['status']}`)",
        f"- **Net Angular Momentum Balance (`L210`):** `{report['angular_momentum_balance']['net_signed_rpm']:.3f} rpm` (`4` equal-inertia counter-rotating pairs: `k0+/k1-`, `k2+/k6-`, `k3+/k5-`, `k4-/k7+`)",
        "",
        "## 2. All-8-Drums Spin, Gravity, Capacities & Locked Decisions (`0042:80–86`)",
        "",
        "| Drum | Name & Kind | Spin & Gravity | Mate | Floor / Canopy (`km²`) | Cutaway B-Rep Vol (`m³`) | Cutaway Mass (`t`) | Accepted Direction |",
        "|---|---|---|---|---:|---:|---:|---|",
    ]
    for d in drums:
        kid = d["id"]
        bd = bom["per_drum"][kid]
        sgn = "+" if d["spin_sign"] > 0 else "-"
        fam_tag = " **(1g Family)**" if d["family_pair"] else ""
        lines.append(
            f"| `{kid}` | {d['name']} (`{d['kind']}`){fam_tag} | `{sgn}{d['rpm']:.2f} rpm` (`{d['gravity_g']:.2f} g`) | `{d['mate']}` | "
            f"`{d['gross_floor_km2']:.3f}` (`{d['urban_gfa_km2']:.3f}` GFA/canopy) | `{bd['volume_m3']:,.1f}` | `{bd['mass_t']:,.1f}` | {d['decision_ref']} — {d['role']} |"
        )

    lines.extend(
        [
            "",
            "## 3. Deliverable Artifacts",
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
    built = build_all_drums_districts_document(OUT_DIR, manifest)
    doc = built["doc"]

    clash_audit = run_occt_clash_audit(doc, manifest)

    render_png = RENDERS_DIR / "r09_all_8_drums_districts_master_cutaway.png"
    render_r09_vtk_cutaway(doc, built["part_colors"], manifest, clash_audit, render_png)

    bp_png = BP_DIR / "09_all_8_drums_spin_and_districts_map.png"
    render_09_blueprint(doc, manifest, clash_audit, bp_png)

    explorer_html = OUT_DIR / "bagong-all-drums-districts-explorer.html"
    explorer_mb = export_webgl_explorer(doc, built["part_colors"], built["part_counts"], manifest, explorer_html)

    bom = compute_bom_summary(doc, manifest)
    slots = manifest["coordinate_frame"]["drum_slots"]
    net_signed_rpm = sum(int(s["spin_sign"]) * float(s["rpm"]) for s in slots)

    drums_matrix = []
    for s in slots:
        kid = s["id_evidence"]
        pm = DRUM_PLAN_METRICS[kid]
        drums_matrix.append(
            {
                "slot": s["slot"],
                "id": kid,
                "name": s["name"],
                "kind": s["kind"],
                "rpm": s["rpm"],
                "spin_sign": s["spin_sign"],
                "gravity_g": s["gravity_g"],
                "mate": s["mate"],
                "family_pair": s["family_pair"],
                "xz_m": s["xz_m"],
                **pm,
            }
        )

    file_sizes_mb = {
        "out/bagong-all-drums-districts-2026-12-16.FCStd": round(built["fcstd_path"].stat().st_size / 1.0e6, 3),
        "out/bagong-all-drums-districts-2026-12-16.step": round(built["step_path"].stat().st_size / 1.0e6, 3),
        "out/bagong-all-drums-districts-explorer.html": round(explorer_mb, 3),
        "renders/r09_all_8_drums_districts_master_cutaway.png": round(render_png.stat().st_size / 1.0e6, 3),
        "blueprints/09_all_8_drums_spin_and_districts_map.png": round(bp_png.stat().st_size / 1.0e6, 3),
    }

    report = {
        "schema_version": "bagong-all-drums-districts-2026-12-16",
        "decisions_locked": ["0042:80", "0042:81", "0042:82", "0042:83", "0042:84", "0042:85", "0042:86"],
        "angular_momentum_balance": {
            "pairs": [["k0+", "k1-"], ["k2+", "k6-"], ["k3+", "k5-"], ["k4-", "k7+"]],
            "net_signed_rpm": round(net_signed_rpm, 6),
            "balanced": abs(net_signed_rpm) < 1e-6,
        },
        "aggregate_capacities_km2": {
            "city_shell_floor_6x": 8.445,
            "k0_approved_gfa": 1.741,
            "farm_gross_4tier_2x": 9.752,
            "farm_active_crop_canopy": 7.500,
        },
        "drums_matrix": drums_matrix,
        "bom_summary": bom,
        "part_counts": built["part_counts"],
        "total_sub_solids": sum(built["part_counts"].values()),
        "sector_verification": built["sector_stats"],
        "clash_audit": clash_audit,
        "file_sizes_mb": file_sizes_mb,
    }

    (HERE / "all-drums-districts-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    write_summary_markdown(report, HERE / "ALL-DRUMS-DISTRICTS-SUMMARY.md")

    App.closeDocument(doc.Name)
    print(
        f"PASS: Built All-8-Drums Tier-9 CAD ({bom['total_freecad_parts']} parts, {report['total_sub_solids']} sub-solids, "
        f"{bom['total_brep_volume_m3']:,.1f} m3, {bom['total_brep_mass_t']:,.1f} t), "
        f"0/{clash_audit['total_pairs_checked']} OCCT clashes, explorer {explorer_mb:.2f} MB"
    )
    return 0


if __name__ in ("__main__", "build_all_drums_districts"):
    sys.exit(main())
