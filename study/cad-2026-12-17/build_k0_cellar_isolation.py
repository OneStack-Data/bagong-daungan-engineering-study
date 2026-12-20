"""Track 2 Master Build, OCCT Clash Audit, BOM Report, VTK Studio Cutaway & Dimensioned Blueprint
for `bagong-k0-cellar-and-isolation-2026-12-16` (k0 6 m cellar, 9 MW isolation bays, lamp spine,
lifts, hub isolation doors, and F26-to-Harbour air-recovery manifold).

Note: `import FreeCAD as App` and `import Part` MUST precede stdlib/vtk/matplotlib imports
(`Init.py` globals guard).
"""

import FreeCAD as App
import Part
import json
import math
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import vtk
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from cad_builders.cellar_isolation import (
    BAY_9MW_AZIMUTH_DEG,
    build_k0_cellar_isolation_document,
    polar_xz,
)
from cad_builders.primitives import MM, load_manifest

OUT_DIR = HERE / "out"
RENDERS_DIR = HERE / "renders"
BP_DIR = HERE / "blueprints"
VOL_TOL_MM3 = 1.0e6  # 1e-3 m^3


def obj_map(doc):
    return {o.Name: o.Shape for o in doc.Objects if o.isDerivedFrom("Part::Feature")}


def check_pair(sa, sb, doc_label: str, name_a: str, name_b: str, desc: str) -> dict:
    if not sa.BoundBox.intersect(sb.BoundBox):
        vol_m3 = 0.0
    else:
        inter = sa.common(sb)
        vol_m3 = float(inter.Volume) / 1.0e9
    passed = (vol_m3 * 1.0e9) <= VOL_TOL_MM3
    return {
        "document": doc_label,
        "pair": [name_a, name_b],
        "description": desc,
        "overlap_volume_m3": round(vol_m3, 6),
        "status": "PASS" if passed else "CLASH",
    }


def run_clash_audit(s_cellar: dict, s_whole: dict) -> dict:
    internal_pairs = [
        ("k0_G3_Hull_Cutaway", "k0_CellarRingGirders_Notched", "G3 90 mm hull vs 20 notched cellar ring girders (100 mm radial gap)"),
        ("k0_StreetDeck_Cutaway", "k0_CellarRingGirders_Notched", "112 m street deck vs 20 notched cellar ring girders (50 mm radial gap)"),
        ("k0_G3_Hull_Cutaway", "k0_StreetDeck_Cutaway", "118 m G3 hull vs 112 m street deck"),
        ("k0_CellarRingGirders_Notched", "k0_L646_CoolingPlenumDucts_12x", "Notched cellar girders vs 12 L646 cooling ducts (+25 mm sleeve clearance)"),
        ("k0_CellarRingGirders_Notched", "k0_UtilityTrunkMains_8x", "Notched cellar girders vs 8 utility trunk mains (+25 mm sleeve clearance)"),
        ("k0_CellarRingGirders_Notched", "k0_L646_CirculationFans_24x", "Notched cellar girders vs 24 circulation fan housings (Y=800,1600,2400)"),
        ("k0_CellarRingGirders_Notched", "k0_Independent9MW_LifeSupportBays_5x", "Notched cellar girders vs 5x 9 MW isolation bays (Y=700..2300)"),
        ("k0_L646_CoolingPlenumDucts_12x", "k0_L646_CirculationFans_24x", "12 L646 cooling ducts vs 24 blower shrouds (20 mm radial clearance)"),
        ("k0_L646_CoolingPlenumDucts_12x", "k0_UtilityTrunkMains_8x", "12 cooling ducts (r=116.4) vs 8 utility trunks & risers (r<=113.9)"),
        ("k0_L646_CoolingPlenumDucts_12x", "k0_Independent9MW_LifeSupportBays_5x", "12 cooling ducts (r>=115.75) vs 5x 9 MW bays (r<=115.05)"),
        ("k0_L646_CoolingPlenumDucts_12x", "k0_G3_Hull_Cutaway", "12 cooling ducts (r<=117.05) vs G3 hull (r>=118.0)"),
        ("k0_L646_CoolingPlenumDucts_12x", "k0_StreetDeck_Cutaway", "12 cooling ducts vs 112 m street deck"),
        ("k0_L646_CirculationFans_24x", "k0_G3_Hull_Cutaway", "24 fan blower housings (r<=117.42) vs G3 hull (r>=118.0)"),
        ("k0_L646_CirculationFans_24x", "k0_UtilityTrunkMains_8x", "24 fan housings vs 8 utility trunks & risers"),
        ("k0_UtilityTrunkMains_8x", "k0_Independent9MW_LifeSupportBays_5x", "8 utility trunks (80/160 deg) vs 5x 9 MW bays (135 deg)"),
        ("k0_UtilityTrunkMains_8x", "k0_StreetDeck_Cutaway", "8 utility trunks & 5 risers (r>=112.05) vs street deck (r<=112.0)"),
        ("k0_Independent9MW_LifeSupportBays_5x", "k0_StreetDeck_Cutaway", "5x 9 MW life-support bays (r>=112.30) vs street deck (r<=112.0)"),
        ("k0_Independent9MW_LifeSupportBays_5x", "k0_G3_Hull_Cutaway", "5x 9 MW life-support bays (r<=114.95) vs G3 hull (r>=118.0)"),
        ("k0_AxialLampLine_Spine", "k0_ZeroG_TransitRail", "2 km axial lamp spine (r<=1.34) vs zero-G transit rail (r=1.8..2.2)"),
        ("k0_ZeroG_TransitRail", "k0_HubIsolationDoors_NearFar", "Zero-G transit rail (Y=601..2630) vs hub isolation doors (Y=580.5, 2659.5)"),
        ("k0_AxialLampLine_Spine", "k0_HubIsolationDoors_NearFar", "Axial lamp spine (Y=620..2620) vs hub isolation doors (Y=580.5, 2659.5)"),
        ("k0_ZeroG_TransitRail", "k0_LiftShafts_8x_NearFar", "Zero-G transit rail (r<=2.2) vs radial lift shafts (r>=14.0)"),
        ("k0_LiftShafts_8x_NearFar", "k0_LiftCabs_And_Lobbies", "Hollow U-channel lift shafts vs 8 staggered cabs & street lobbies"),
        ("k0_LiftShafts_8x_NearFar", "k0_StreetDeck_Cutaway", "Near/far lift shafts (Y=613.4..616.6, 2623.4..2626.6) vs street deck (Y=620..2620)"),
        ("k0_LiftCabs_And_Lobbies", "k0_StreetDeck_Cutaway", "Lift cabs & boarding lobbies (Y<=616.6 or >=2623.4) vs street deck"),
        ("k0_LiftShafts_8x_NearFar", "k0_CellarRingGirders_Notched", "Lift shafts vs cellar ring girders (Y=650..2550)"),
    ]

    results = []
    for a, b, desc in internal_pairs:
        assert a in s_cellar and b in s_cellar, f"Missing internal object: {a} or {b}"
        results.append(check_pair(s_cellar[a], s_cellar[b], "bagong-k0-cellar-and-isolation-2026-12-16", a, b, desc))

    cross_pairs = [
        ("F26_To_Harbour_AirRecoveryManifold_Y320", "Harbour_HollowLiner_And_Dome", "Y=320 F26-to-Harbour recovery manifold vs Harbour liner (r_out=151.5 m)"),
        ("F26_To_Harbour_AirRecoveryManifold_Y320", "Harbour_ExternalHoopRibs", "Y=320 recovery manifold vs Harbour external hoop ribs (Y=250, 350)"),
        ("F26_To_Harbour_AirRecoveryManifold_Y320", "F26_CompressorHall", "Y=320 recovery manifold (Z>=-1429.5) vs F26 Compressor Hall (Z<=-1430)"),
        ("F26_To_Harbour_AirRecoveryManifold_Y320", "HubDocks_8x", "Y=320 recovery manifold vs 8 airless drum docks (R=480 m)"),
        ("k0_LiftShafts_8x_NearFar", "k0_NearEndcap_G3_400mm", "Near lift shafts (Y=613.4..616.6) vs near G3_400 endcap"),
        ("k0_LiftShafts_8x_NearFar", "k0_FarEndcap_G3_400mm", "Far lift shafts (Y=2623.4..2626.6) vs far G3_400 endcap"),
        ("k0_LiftCabs_And_Lobbies", "k0_NearEndcap_G3_400mm", "Near lift cabs & lobbies vs near G3_400 endcap"),
        ("k0_LiftShafts_8x_NearFar", "k0_R84_OffsetBearingBridges_NearFar", "Lift shafts vs R84 offset bearing bridges (Y=601..610, 2630..2639)"),
        ("k0_HubIsolationDoors_NearFar", "k0_NearAxisCrossing_7p2m", "Near hub isolation door (r<=3.15) vs axis crossing tube (r_in=3.20)"),
        ("k0_G3_Hull_Cutaway", "k0_MagneticStators_11x", "k0 G3 hull (r<=118.09) vs BMP-1 magnetic stators (r>=120.2)"),
    ]

    for a, b, desc in cross_pairs:
        assert a in s_cellar and b in s_whole, f"Missing cross object: {a} or {b}"
        results.append(check_pair(s_cellar[a], s_whole[b], "k0-cellar-vs-master", a, b, desc))

    failures = [r for r in results if r["status"] != "PASS"]
    report = {
        "total_pairs_checked": len(results),
        "clash_count": len(failures),
        "tolerance_m3": VOL_TOL_MM3 / 1.0e9,
        "status": "PASS" if not failures else "FAIL",
        "results": results,
    }
    (HERE / "k0-cellar-clash-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def generate_bom_report(doc) -> dict:
    parts = []
    by_material = {}
    by_status = {}
    by_group = {}
    total_vol_m3 = 0.0
    total_mass_t = 0.0

    # Map object -> parent group name
    obj_group = {}
    for g in doc.Objects:
        if g.isDerivedFrom("App::DocumentObjectGroup"):
            for child in g.Group:
                obj_group[child.Name] = g.Name

    for obj in doc.Objects:
        if not obj.isDerivedFrom("Part::Feature"):
            continue
        vol_m3 = float(getattr(obj, "Volume_m3", obj.Shape.Volume / 1.0e9))
        area_m2 = float(obj.Shape.Area / 1.0e6)
        density = float(getattr(obj, "Density_kg_m3", 7850.0))
        mass_t = float(getattr(obj, "Mass_t", vol_m3 * density / 1000.0))
        mat = str(getattr(obj, "Material", "steel_s355"))
        status = str(getattr(obj, "EvidenceStatus", "UNKNOWN"))
        grp = obj_group.get(obj.Name, "Ungrouped")

        total_vol_m3 += vol_m3
        total_mass_t += mass_t

        for bucket, key in ((by_material, mat), (by_status, status), (by_group, grp)):
            bucket.setdefault(key, {"volume_m3": 0.0, "mass_t": 0.0, "part_count": 0})
            bucket[key]["volume_m3"] += vol_m3
            bucket[key]["mass_t"] += mass_t
            bucket[key]["part_count"] += 1

        parts.append(
            {
                "name": obj.Name,
                "group": grp,
                "evidence_status": status,
                "source_ref": str(getattr(obj, "SourceRef", "")),
                "material": mat,
                "density_kg_m3": density,
                "volume_m3": round(vol_m3, 3),
                "surface_area_m2": round(area_m2, 2),
                "mass_t": round(mass_t, 2),
            }
        )

    for bucket in (by_material, by_status, by_group):
        for rec in bucket.values():
            rec["volume_m3"] = round(rec["volume_m3"], 3)
            rec["mass_t"] = round(rec["mass_t"], 2)

    report = {
        "document": "bagong-k0-cellar-and-isolation-2026-12-16.FCStd",
        "part_count": len(parts),
        "total_volume_m3": round(total_vol_m3, 3),
        "total_mass_t": round(total_mass_t, 2),
        "by_group": by_group,
        "by_material": by_material,
        "by_evidence_status": by_status,
        "parts": parts,
    }
    (HERE / "k0-cellar-bom-report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def _shape_to_vtk_polydata(shape, deflection_m: float = 0.25) -> vtk.vtkPolyData:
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
    nf.SplittingOff()
    nf.ComputePointNormalsOn()
    nf.ComputeCellNormalsOn()
    nf.ConsistencyOn()
    nf.AutoOrientNormalsOn()
    nf.Update()
    return nf.GetOutput()


def render_r08_vtk_cutaway(doc, clash_report: dict):
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(2000, 1300)
    rw.SetMultiSamples(4)

    ren = vtk.vtkRenderer()
    ren.GradientBackgroundOn()
    ren.SetBackground(0.055, 0.082, 0.125)
    ren.SetBackground2(0.12, 0.175, 0.255)
    ren.SetUseDepthPeeling(1)
    ren.SetMaximumNumberOfPeels(8)
    ren.SetOcclusionRatio(0.05)

    for pos, col, intensity in (
        ((900.0, -400.0, 900.0), (1.0, 0.98, 0.94), 1.05),
        ((-900.0, 900.0, -900.0), (0.72, 0.84, 1.0), 0.55),
        ((300.0, 2200.0, 800.0), (0.95, 0.95, 1.0), 0.60),
    ):
        lt = vtk.vtkLight()
        lt.SetPosition(*pos)
        lt.SetColor(*col)
        lt.SetIntensity(intensity)
        lt.PositionalOff()
        ren.AddLight(lt)
    rw.AddRenderer(ren)

    style_map = {
        "k0_G3_Hull_Cutaway": ((0.52, 0.60, 0.68), 0.35, 32.0, 1.0, 0.65),
        "k0_StreetDeck_Cutaway": ((0.90, 0.62, 0.18), 0.18, 18.0, 0.18, 0.65),
        "k0_CellarRingGirders_Notched": ((0.60, 0.68, 0.76), 0.35, 32.0, 1.0, 0.30),
        "k0_L646_CoolingPlenumDucts_12x": ((0.16, 0.64, 0.94), 0.45, 35.0, 1.0, 0.22),
        "k0_L646_CirculationFans_24x": ((0.06, 0.88, 0.82), 0.48, 35.0, 1.0, 0.15),
        "k0_UtilityTrunkMains_8x": ((0.92, 0.48, 0.16), 0.55, 45.0, 1.0, 0.18),
        "k0_Independent9MW_LifeSupportBays_5x": ((0.10, 0.86, 0.52), 0.40, 30.0, 1.0, 0.15),
        "k0_AxialLampLine_Spine": ((0.98, 0.86, 0.24), 0.45, 35.0, 1.0, 0.12),
        "k0_ZeroG_TransitRail": ((0.78, 0.84, 0.90), 0.45, 35.0, 0.50, 0.18),
        "k0_LiftShafts_8x_NearFar": ((0.64, 0.70, 0.78), 0.35, 30.0, 1.0, 0.18),
        "k0_LiftCabs_And_Lobbies": ((0.94, 0.34, 0.22), 0.35, 30.0, 1.0, 0.15),
        "k0_HubIsolationDoors_NearFar": ((0.88, 0.26, 0.24), 0.38, 30.0, 1.0, 0.15),
    }

    for obj in doc.Objects:
        if not obj.isDerivedFrom("Part::Feature"):
            continue
        if obj.Name not in style_map:
            continue
        rgb, spec, spec_p, op, defl = style_map[obj.Name]
        pd = _shape_to_vtk_polydata(obj.Shape, deflection_m=defl)
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(pd)
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        prop = actor.GetProperty()
        prop.SetColor(*rgb)
        prop.SetSpecular(spec)
        prop.SetSpecularPower(spec_p)
        prop.SetAmbient(0.24)
        prop.SetDiffuse(0.76)
        prop.SetOpacity(op)
        ren.AddActor(actor)

    cam = ren.GetActiveCamera()
    cam.SetPosition(250.0, 405.0, -245.0)
    cam.SetFocalPoint(-22.0, 770.0, -510.0)
    cam.SetViewUp(0.0, 0.0, 1.0)
    ren.ResetCameraClippingRange()
    rw.Render()

    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.Update()
    vtk_img = w2i.GetOutput()
    dims = vtk_img.GetDimensions()
    arr = vtk_img.GetPointData().GetScalars()
    im = Image.frombytes("RGB", (dims[0], dims[1]), bytes(bytearray(arr))).transpose(Image.FLIP_TOP_BOTTOM)

    draw = ImageDraw.Draw(im, "RGBA")
    draw.rectangle([(0, 0), (im.width, 84)], fill=(11, 18, 30, 215))
    draw.line([(0, 84), (im.width, 84)], fill=(56, 189, 248, 220), width=3)
    try:
        f_title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 30)
        f_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 19)
        f_leg = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 16)
    except Exception:
        f_title = ImageFont.load_default()
        f_sub = ImageFont.load_default()
        f_leg = ImageFont.load_default()

    title = (
        f"k0 6 m Under-Floor Cellar, 9 MW Isolation Bays, Lamp Spine & Lifts "
        f"({clash_report['clash_count']}/{clash_report['total_pairs_checked']} Clashes)"
    )
    subtitle = (
        "20 Notched Girders (+25 mm Bores) | 12 L646 Cooling Ducts + 24 Fans | 8 Utility Mains + 5 Risers | "
        "5x 9 MW Bays (135 deg) | Hollow Lift Shafts & Staggered Cabs"
    )
    draw.text((26, 12), title, fill=(248, 250, 252, 255), font=f_title)
    draw.text((26, 50), subtitle, fill=(148, 210, 245, 255), font=f_sub)

    # Compact legend pill bar at bottom-left
    legend_items = [
        ((230, 158, 46), "112 m Street Deck (18% translucent)"),
        ((153, 173, 194), "20x Notched Cellar Girders (r=112.05..117.9)"),
        ((41, 163, 240), "12x L646 Cooling Ducts + 24x Fans (r=116.4)"),
        ((235, 122, 41), "8x Utility Trunks + 5x Risers (r=113.5)"),
        ((26, 219, 133), "5x 9 MW Isolation Bays (Y=700..2300 @ 135 deg)"),
        ((250, 219, 61), "2 km Axial Lamp Spine + Zero-G Transit Rail"),
        ((240, 87, 56), "8x Staggered Lift Cabs & Hub Isolation Doors"),
    ]
    lx0, ly0 = 24, im.height - 196
    draw.rounded_rectangle([(lx0, ly0), (lx0 + 445, im.height - 20)], radius=10, fill=(11, 18, 30, 205), outline=(56, 189, 248, 140), width=1)
    for idx, (col, lbl) in enumerate(legend_items):
        cy = ly0 + 12 + idx * 23
        draw.rectangle([(lx0 + 14, cy + 3), (lx0 + 30, cy + 16)], fill=col + (255,))
        draw.text((lx0 + 40, cy), lbl, fill=(241, 245, 249, 255), font=f_leg)

    out_png = RENDERS_DIR / "r08_k0_cellar_and_isolation_cutaway.png"
    im.save(out_png, optimize=True)
    return out_png


def _wire_loops_2d(shape, normal_vec, offset_m: float, proj_axes: str):
    loops = []
    n = App.Vector(*normal_vec)
    try:
        wires = shape.slice(n, offset_m * MM)
    except Exception:
        return loops
    for w in wires:
        edges = list(getattr(w, "OrderedEdges", w.Edges))
        pts_xyz = []
        for edge in edges:
            n_pts = 2 if edge.Curve.TypeId == "Part::GeomLine" else 120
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
                        loops.append(_proj(pts_xyz, proj_axes))
                    pts_xyz = pts
        if len(pts_xyz) >= 2:
            loops.append(_proj(pts_xyz, proj_axes))
    return loops


def _proj(pts_xyz, proj_axes: str):
    if proj_axes == "XZ":
        return [(p.x / MM, p.z / MM) for p in pts_xyz]
    if proj_axes == "YZ":
        return [(p.y / MM, p.z / MM) for p in pts_xyz]
    raise ValueError(proj_axes)


def _plot_slice(ax, shape, normal_vec, offset_m: float, proj_axes: str, color: str, lw: float = 1.2, fill: bool = False, alpha: float = 0.25, label=None, z_shift: float = 0.0, ls: str = "-"):
    loops = _wire_loops_2d(shape, normal_vec, offset_m, proj_axes)
    used = label
    for coords in loops:
        xs = [c[0] for c in coords]
        ys = [c[1] + z_shift for c in coords]
        if fill and len(xs) >= 3:
            ax.fill(xs, ys, facecolor=color, alpha=alpha, edgecolor="none")
        ax.plot(xs, ys, color=color, linewidth=lw, linestyle=ls, label=used)
        used = None
    return len(loops)


def _style_ax(ax, title: str, xlabel: str, ylabel: str):
    ax.set_facecolor("#F7FAFC")
    ax.grid(True, which="major", color="#CBD5E1", linestyle="-", linewidth=0.55)
    ax.grid(True, which="minor", color="#E2E8F0", linestyle=":", linewidth=0.35)
    ax.minorticks_on()
    ax.set_title(title, fontsize=10.5, fontweight="bold", color="#0F172A", pad=8)
    ax.set_xlabel(xlabel, fontsize=9, color="#1E293B")
    ax.set_ylabel(ylabel, fontsize=9, color="#1E293B")
    ax.tick_params(labelsize=8, colors="#334155")
    for sp in ax.spines.values():
        sp.set_edgecolor("#475569")


def render_08_blueprint(s_cellar: dict, s_whole: dict):
    BP_DIR.mkdir(parents=True, exist_ok=True)
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(15.0, 7.2), dpi=160, gridspec_kw={"width_ratios": [1.08, 1.05]})
    fig.patch.set_facecolor("#FFFFFF")

    # Panel Left: 6 m Cellar Cross-Section at Y = 700 m (9 MW bay) + Y = 650 m Notched Girder outline
    _style_ax(
        axL,
        "k0 6 m Cellar Cross-Section & 9 MW Isolation Bay (Y = 700 m | Girder Y = 650 m)",
        "Local dX from k0 Axis (m)",
        "Local dZ from k0 Axis (m)",
    )
    _plot_slice(axL, s_cellar["k0_G3_Hull_Cutaway"], (0, 1, 0), 700.0, "XZ", "#0F172A", lw=1.7, z_shift=480.0, label="G3 90 mm Hull (r=118.0..118.09 m, 240 deg)")
    _plot_slice(axL, s_cellar["k0_StreetDeck_Cutaway"], (0, 1, 0), 700.0, "XZ", "#D97706", lw=1.5, fill=True, alpha=0.20, z_shift=480.0, label="Street Deck (r=111.5..112.0 m, 270 deg)")
    _plot_slice(axL, s_cellar["k0_CellarRingGirders_Notched"], (0, 1, 0), 650.0, "XZ", "#64748B", lw=1.0, fill=True, alpha=0.14, z_shift=480.0, ls="--", label="Notched Girder @ Y=650 (r=112.05..117.90)")
    _plot_slice(axL, s_cellar["k0_L646_CoolingPlenumDucts_12x"], (0, 1, 0), 700.0, "XZ", "#0284C7", lw=1.4, fill=True, alpha=0.65, z_shift=480.0, label="12x L646 Cooling Ducts (r_p=0.65 @ r=116.4)")
    _plot_slice(axL, s_cellar["k0_UtilityTrunkMains_8x"], (0, 1, 0), 700.0, "XZ", "#EA580C", lw=1.4, fill=True, alpha=0.70, z_shift=480.0, label="8x Utility Trunks (r_p=0.40 @ r=113.5)")
    _plot_slice(axL, s_cellar["k0_Independent9MW_LifeSupportBays_5x"], (0, 1, 0), 700.0, "XZ", "#059669", lw=1.5, fill=True, alpha=0.45, z_shift=480.0, label="9 MW Isolation Bay @ 135 deg (r=112.3..114.95)")
    _plot_slice(axL, s_cellar["k0_AxialLampLine_Spine"], (0, 1, 0), 700.0, "XZ", "#CA8A04", lw=1.2, fill=True, alpha=0.75, z_shift=480.0, label="Axial Lamp Spine (r<=1.34) & Transit Rail (r=1.8..2.2)")
    _plot_slice(axL, s_cellar["k0_ZeroG_TransitRail"], (0, 1, 0), 700.0, "XZ", "#475569", lw=1.2, z_shift=480.0)

    bx, bz = polar_xz((0.0, 0.0), 113.6, BAY_9MW_AZIMUTH_DEG)
    axL.annotate(
        "9 MW Bay @ 135 deg\n(CO2 scrubbers + O2 skids\n0.70 m clear of ducts)",
        xy=(bx, bz),
        xytext=(-68.0, -34.0),
        arrowprops=dict(arrowstyle="->", color="#047857", lw=1.1),
        fontsize=7.6,
        fontweight="bold",
        color="#065F46",
        bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.92, ec="#10B981"),
    )
    axL.annotate(
        "Lamp Spine & Rail\n(0, 0) k0 axis",
        xy=(0.0, 0.0),
        xytext=(-48.0, 26.0),
        arrowprops=dict(arrowstyle="->", color="#B45309", lw=1.0),
        fontsize=7.5,
        fontweight="bold",
        color="#92400E",
        bbox=dict(boxstyle="round,pad=0.18", fc="white", alpha=0.90, ec="#F59E0B"),
    )
    axL.set_aspect("equal", "box")
    axL.set_xlim(-126.0, 126.0)
    axL.set_ylim(-126.0, 118.0)
    axL.legend(loc="upper right", fontsize=6.7, framealpha=0.95)

    # Zoomed inset of the 6 m cellar annulus at 135 deg (9 MW bay + notched girder + ducts + trunks)
    ax_ins = axL.inset_axes([0.50, 0.06, 0.46, 0.36])
    _style_ax(ax_ins, "", "", "")
    ax_ins.set_title("9 MW Bay & Notched Girder (135 deg)", fontsize=7.6, fontweight="bold", pad=3)
    _plot_slice(ax_ins, s_cellar["k0_G3_Hull_Cutaway"], (0, 1, 0), 700.0, "XZ", "#0F172A", lw=1.6, z_shift=480.0)
    _plot_slice(ax_ins, s_cellar["k0_StreetDeck_Cutaway"], (0, 1, 0), 700.0, "XZ", "#D97706", lw=1.4, fill=True, alpha=0.25, z_shift=480.0)
    _plot_slice(ax_ins, s_cellar["k0_CellarRingGirders_Notched"], (0, 1, 0), 650.0, "XZ", "#64748B", lw=1.1, fill=True, alpha=0.25, z_shift=480.0)
    _plot_slice(ax_ins, s_cellar["k0_L646_CoolingPlenumDucts_12x"], (0, 1, 0), 700.0, "XZ", "#0284C7", lw=1.3, fill=True, alpha=0.75, z_shift=480.0)
    _plot_slice(ax_ins, s_cellar["k0_UtilityTrunkMains_8x"], (0, 1, 0), 700.0, "XZ", "#EA580C", lw=1.3, fill=True, alpha=0.80, z_shift=480.0)
    _plot_slice(ax_ins, s_cellar["k0_Independent9MW_LifeSupportBays_5x"], (0, 1, 0), 700.0, "XZ", "#059669", lw=1.4, fill=True, alpha=0.55, z_shift=480.0)
    ax_ins.set_aspect("equal", "box")
    ax_ins.set_xlim(-98.0, -58.0)
    ax_ins.set_ylim(-98.0, -58.0)
    ax_ins.tick_params(labelsize=6.5)

    # Panel Right: Y = 320 m F26-to-Harbour Air-Recovery Manifold Elevation (XZ slice at Y = 320 m)
    _style_ax(
        axR,
        "Y = 320 m F26-to-Harbour Air-Recovery Manifold Elevation (OCCT Slice)",
        "X (m)",
        "Vertical Elevation Z (m)",
    )
    _plot_slice(axR, s_whole["Harbour_HollowLiner_And_Dome"], (0, 1, 0), 320.0, "XZ", "#1D4ED8", lw=1.8, fill=True, alpha=0.16, label="Harbour Liner/Membrane (R=150..151.5 m)")
    _plot_slice(axR, s_whole["HubDocks_8x"], (0, 1, 0), 320.0, "XZ", "#64748B", lw=1.3, fill=True, alpha=0.22, label="Airless Drum Docks (R=480 m, r=25 m)")
    _plot_slice(axR, s_whole["F26_CompressorHall"], (0, 1, 0), 320.0, "XZ", "#2563EB", lw=1.6, fill=True, alpha=0.28, label="F26 Compressor Hall (-700, 320, -1450)")
    _plot_slice(axR, s_cellar["F26_To_Harbour_AirRecoveryManifold_Y320"], (0, 1, 0), 320.0, "XZ", "#0D9488", lw=1.8, fill=True, alpha=0.55, label="Twin R=2.2 m Recovery Ducts + Z=-175 Vault")

    axR.annotate(
        "Z = -175 m Valve Vault\n(2.9 m clear of Harbour)\nLock collars @ Z=-156.5 m",
        xy=(13.0, -175.0),
        xytext=(120.0, -250.0),
        arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.1),
        fontsize=7.5,
        fontweight="bold",
        color="#0F766E",
        bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.92, ec="#14B8A6"),
    )
    axR.annotate(
        "k7 Dock (-339, -339)\n428 m clear of ducts",
        xy=(-339.4, -339.4),
        xytext=(-780.0, -340.0),
        arrowprops=dict(arrowstyle="->", color="#475569", lw=0.9),
        fontsize=7.4,
        color="#334155",
        bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.88, ec="none"),
    )
    axR.annotate(
        "k0 Dock (0, -480)\n305 m clear",
        xy=(0.0, -480.0),
        xytext=(-260.0, -495.0),
        arrowprops=dict(arrowstyle="->", color="#475569", lw=0.9),
        fontsize=7.4,
        color="#334155",
        bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.88, ec="none"),
    )
    axR.annotate(
        "F26 Compressor Hall\n(120 x 60 x 40 m @ Z=-1450)",
        xy=(-700.0, -1430.0),
        xytext=(-610.0, -1230.0),
        arrowprops=dict(arrowstyle="->", color="#1D4ED8", lw=1.0),
        fontsize=7.6,
        fontweight="bold",
        color="#1E3A8A",
        bbox=dict(boxstyle="round,pad=0.18", fc="white", alpha=0.92, ec="#3B82F6"),
    )
    axR.set_aspect("equal", "box")
    axR.set_xlim(-860.0, 640.0)
    axR.set_ylim(-1540.0, 560.0)
    axR.legend(loc="lower right", fontsize=7.0, framealpha=0.95)

    # Zoomed inset of the Harbour-side lock collars & Z=-175 m isolation valve vault
    ax_r_ins = axR.inset_axes([0.59, 0.18, 0.38, 0.27])
    _style_ax(ax_r_ins, "", "", "")
    ax_r_ins.set_title("Harbour Lock Interface & Valve Vault (Y=320)", fontsize=7.4, fontweight="bold", pad=3)
    _plot_slice(ax_r_ins, s_whole["Harbour_HollowLiner_And_Dome"], (0, 1, 0), 320.0, "XZ", "#1D4ED8", lw=1.6, fill=True, alpha=0.18)
    _plot_slice(ax_r_ins, s_cellar["F26_To_Harbour_AirRecoveryManifold_Y320"], (0, 1, 0), 320.0, "XZ", "#0D9488", lw=1.4, fill=True, alpha=0.55)
    ax_r_ins.set_aspect("equal", "box")
    ax_r_ins.set_xlim(-28.0, 28.0)
    ax_r_ins.set_ylim(-190.0, -145.0)
    ax_r_ins.tick_params(labelsize=6.5)

    fig.subplots_adjust(left=0.05, right=0.98, top=0.93, bottom=0.08, wspace=0.16)
    out_png = BP_DIR / "08_k0_cellar_and_isolation_section.png"
    fig.savefig(out_png, dpi=160)
    plt.close(fig)
    return out_png


def main() -> int:
    manifest = load_manifest()
    doc = build_k0_cellar_isolation_document(OUT_DIR, manifest)

    doc_whole = App.openDocument(str(OUT_DIR / "bagong-daungan-2026-12-16.FCStd"))
    s_cellar = obj_map(doc)
    s_whole = obj_map(doc_whole)

    clash_report = run_clash_audit(s_cellar, s_whole)
    bom_report = generate_bom_report(doc)
    r08_path = render_r08_vtk_cutaway(doc, clash_report)
    bp08_path = render_08_blueprint(s_cellar, s_whole)

    App.closeDocument(doc_whole.Name)
    App.closeDocument(doc.Name)

    print(
        f"BUILT: {bom_report['part_count']} parts, "
        f"{bom_report['total_volume_m3']:,.1f} m^3, "
        f"{bom_report['total_mass_t']:,.1f} t | "
        f"CLASHES: {clash_report['clash_count']}/{clash_report['total_pairs_checked']} ({clash_report['status']})"
    )
    print(f"RENDERED: {r08_path} & {bp08_path}")
    if clash_report["clash_count"] > 0:
        for entry in clash_report["results"]:
            if entry["status"] != "PASS":
                print(f"  CLASH: {entry['pair']} = {entry['overlap_volume_m3']} m^3 ({entry['description']})")
        return 1
    return 0


if __name__ in ("__main__", "build_k0_cellar_isolation"):
    sys.exit(main())
