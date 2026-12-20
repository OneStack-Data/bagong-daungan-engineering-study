"""Offscreen VTK 1080p 6-chapter 3D studio video renderer for Bagong Daungan.

Renders all 6 FreeCAD 26.3 B-Rep `.FCStd` assemblies into a 1,215-frame (40.5 s @ 30 fps)
1920x1080 showcase sequence with smooth easing camera sweeps, 0.5 s cross-fades,
live physical rotation of k0 lift shafts, F13/R84 hub internals, and BMP-1's 48 rotor poles
across the 0.20 m magnetic air gap, plus motion contact sheets and exposure telemetry.

Note: `import FreeCAD as App` and `import Part` precede stdlib/vtk imports (`Init.py` guard).
"""

import FreeCAD as App
import Part
import math
import pathlib
import sys
import time

import numpy as np
import vtk
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from cad_builders.assemblies_detail import make_segmented_poles_or_coils
from cad_builders.primitives import (
    MM,
    checked_compound,
    load_manifest,
    make_annular_cylinder,
)

OUT_DIR = HERE / "out"
FRAMES_DIR = OUT_DIR / "video_frames"
RENDERS_DIR = HERE / "renders"

WIDTH = 1920
HEIGHT = 1080
FPS = 30
CHAPTER_FRAMES = 215
XFADE_FRAMES = 15
FADE_EDGE_FRAMES = 15
BG_TOP = (0.055, 0.082, 0.125)
BG_BOT = (0.12, 0.175, 0.255)
FADE_RGB = np.array([11, 18, 30], dtype=np.float32)

MATERIAL_STYLE = {
    "steel_s355": ((0.56, 0.64, 0.72), 0.35, 35.0, 1.0),
    "cast_spoil": ((0.46, 0.43, 0.39), 0.08, 12.0, 0.55),
    "vectran_lcp": ((0.24, 0.48, 0.74), 0.15, 20.0, 0.65),
    "aerogel_cryo": ((0.80, 0.86, 0.90), 0.05, 8.0, 0.42),
    "ice_shield_core": ((0.55, 0.82, 0.95), 0.25, 30.0, 0.75),
    "copper_alloy": ((0.85, 0.50, 0.20), 0.55, 45.0, 1.0),
    "composite_deck": ((0.30, 0.66, 0.40), 0.18, 18.0, 0.88),
    "aluminium_truss": ((0.76, 0.80, 0.86), 0.45, 40.0, 0.92),
}

NAME_COLOR_OVERRIDE = {
    "Seals": ((0.12, 0.74, 0.56), 1.0),
    "Labyrinth": ((0.12, 0.74, 0.56), 1.0),
    "Bellows": ((0.92, 0.58, 0.12), 1.0),
    "Plenum": ((0.16, 0.56, 0.90), 0.78),
    "Nozzle": ((0.16, 0.65, 0.92), 1.0),
    "OffsetBridge": ((0.10, 0.76, 0.54), 1.0),
    "Endcap": ((0.72, 0.79, 0.88), 1.0),
    "Rotor": ((0.86, 0.72, 0.18), 1.0),
    "BearingPad": ((0.85, 0.52, 0.18), 1.0),
    "TRing": ((0.88, 0.62, 0.16), 1.0),
    "StreetDeck": ((0.88, 0.62, 0.18), 0.82),
    "CityDeck": ((0.88, 0.62, 0.18), 0.75),
    "CropDeck": ((0.22, 0.68, 0.34), 0.82),
    "Spider": ((0.92, 0.64, 0.14), 1.0),
    "F15_InnerIce": ((0.88, 0.25, 0.22), 0.78),
    "F15_Outer": ((0.88, 0.25, 0.22), 0.85),
    "Chambers": ((0.86, 0.28, 0.24), 0.72),
    "KeepOut": ((0.86, 0.28, 0.24), 0.35),
    "F26_Air": ((0.10, 0.68, 0.66), 0.82),
    "HotArray": ((0.90, 0.32, 0.14), 1.0),
    "Cryo": ((0.15, 0.68, 0.88), 1.0),
}


def shape_to_vtk_polydata(shape, deflection_m: float = 0.8) -> vtk.vtkPolyData:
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


def pick_style(obj):
    mat = str(getattr(obj, "Material", "steel_s355"))
    rgb, spec, spec_p, opacity = MATERIAL_STYLE.get(mat, ((0.6, 0.65, 0.72), 0.3, 25.0, 1.0))
    for key, (ov_rgb, ov_op) in NAME_COLOR_OVERRIDE.items():
        if key in obj.Name:
            rgb = ov_rgb
            opacity = ov_op
            break
    return rgb, spec, spec_p, opacity


def make_actor_from_shape(shape, deflection_m: float, style, clip_planes=None):
    rgb, spec, spec_p, op = style
    pd = shape_to_vtk_polydata(shape, deflection_m=deflection_m)
    mapper = vtk.vtkPolyDataMapper()
    mapper.SetInputData(pd)
    if clip_planes:
        for pl in clip_planes:
            mapper.AddClippingPlane(pl)
    actor = vtk.vtkActor()
    actor.SetMapper(mapper)
    prop = actor.GetProperty()
    prop.SetColor(*rgb)
    prop.SetSpecular(spec)
    prop.SetSpecularPower(spec_p)
    prop.SetAmbient(0.24)
    prop.SetDiffuse(0.76)
    prop.SetOpacity(op)
    return actor


def make_axis_rotation_transform(axis_xz, angle_deg: float) -> vtk.vtkTransform:
    tf = vtk.vtkTransform()
    tf.PostMultiply()
    tf.Translate(-axis_xz[0], 0.0, -axis_xz[1])
    tf.RotateY(angle_deg)
    tf.Translate(axis_xz[0], 0.0, axis_xz[1])
    return tf


def setup_renderer_1080p():
    rw = vtk.vtkRenderWindow()
    rw.SetOffScreenRendering(1)
    rw.SetSize(WIDTH, HEIGHT)
    rw.SetMultiSamples(4)

    ren = vtk.vtkRenderer()
    ren.GradientBackgroundOn()
    ren.SetBackground(*BG_TOP)
    ren.SetBackground2(*BG_BOT)
    ren.SetUseDepthPeeling(1)
    ren.SetMaximumNumberOfPeels(8)
    ren.SetOcclusionRatio(0.05)

    for pos, col, intensity in (
        ((3000.0, -3500.0, 4000.0), (1.0, 0.98, 0.94), 1.05),
        ((-4000.0, 1500.0, -2500.0), (0.72, 0.84, 1.0), 0.55),
        ((500.0, 5000.0, 3500.0), (0.95, 0.95, 1.0), 0.60),
    ):
        lt = vtk.vtkLight()
        lt.SetPosition(*pos)
        lt.SetColor(*col)
        lt.SetIntensity(intensity)
        lt.PositionalOff()
        ren.AddLight(lt)

    rw.AddRenderer(ren)
    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    return rw, ren, w2i


def smoothstep(u: float) -> float:
    u_c = max(0.0, min(1.0, u))
    return 0.5 - 0.5 * math.cos(math.pi * u_c)


def lerp3(a, b, s: float):
    return (
        a[0] + (b[0] - a[0]) * s,
        a[1] + (b[1] - a[1]) * s,
        a[2] + (b[2] - a[2]) * s,
    )


def eval_3pt(p0, p1, p2, s: float):
    """Smooth quadratic Bezier interpolation through control points near endpoints."""
    u = 1.0 - s
    return (
        u * u * p0[0] + 2 * u * s * p1[0] + s * s * p2[0],
        u * u * p0[1] + 2 * u * s * p1[1] + s * s * p2[1],
        u * u * p0[2] + 2 * u * s * p1[2] + s * s * p2[2],
    )


def spherical_orbit(cam_start, cam_end, focal, s: float):
    dx0, dy0, dz0 = cam_start[0] - focal[0], cam_start[1] - focal[1], cam_start[2] - focal[2]
    dx1, dy1, dz1 = cam_end[0] - focal[0], cam_end[1] - focal[1], cam_end[2] - focal[2]
    r0 = math.sqrt(dx0 * dx0 + dy0 * dy0 + dz0 * dz0)
    r1 = math.sqrt(dx1 * dx1 + dy1 * dy1 + dz1 * dz1)
    az0 = math.atan2(dy0, dx0)
    az1 = math.atan2(dy1, dx1)
    # Keep orbit moving smoothly along negative Y arc
    while az1 - az0 > math.pi:
        az1 -= 2.0 * math.pi
    while az1 - az0 < -math.pi:
        az1 += 2.0 * math.pi
    el0 = math.asin(max(-0.99, min(0.99, dz0 / r0)))
    el1 = math.asin(max(-0.99, min(0.99, dz1 / r1)))

    r = r0 + (r1 - r0) * s
    az = az0 + (az1 - az0) * s
    el = el0 + (el1 - el0) * s
    return (
        focal[0] + r * math.cos(el) * math.cos(az),
        focal[1] + r * math.cos(el) * math.sin(az),
        focal[2] + r * math.sin(el),
    )


def build_fonts():
    try:
        f_title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 28)
        f_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 18)
        f_badge = ImageFont.truetype("C:/Windows/Fonts/seguisb.ttf", 17)
    except Exception:
        f_title = f_sub = f_badge = ImageFont.load_default()
    return f_title, f_sub, f_badge


def stamp_hud(rgb_arr: np.ndarray, title: str, subtitle: str, badge: str, ch_idx: int, total_ch: int, global_u: float, fonts) -> Image.Image:
    im = Image.fromarray(rgb_arr, mode="RGB")
    draw = ImageDraw.Draw(im, "RGBA")
    f_title, f_sub, f_badge = fonts

    draw.rectangle([(0, 0), (WIDTH, 86)], fill=(11, 18, 30, 212))
    draw.line([(0, 86), (WIDTH, 86)], fill=(56, 189, 248, 225), width=3)
    draw.text((28, 12), title, fill=(248, 250, 252, 255), font=f_title)
    draw.text((28, 50), subtitle, fill=(148, 210, 245, 255), font=f_sub)

    badge_w = min(640, max(320, int(len(badge) * 10.2) + 34))
    bx0, by0, bx1, by1 = WIDTH - badge_w - 28, 20, WIDTH - 28, 62
    draw.rounded_rectangle([(bx0, by0), (bx1, by1)], radius=7, fill=(18, 40, 68, 225), outline=(56, 189, 248, 200), width=2)
    draw.text((bx0 + 16, by0 + 10), badge, fill=(224, 242, 254, 255), font=f_badge)

    # Bottom subtle progress track
    draw.rectangle([(0, HEIGHT - 6), (WIDTH, HEIGHT)], fill=(15, 23, 42, 180))
    fill_x = int(WIDTH * max(0.0, min(1.0, global_u)))
    draw.rectangle([(0, HEIGHT - 6), (fill_x, HEIGHT)], fill=(56, 189, 248, 230))
    return im


def measure_exposure(rgb_arr: np.ndarray) -> dict:
    rgb = rgb_arr.astype(np.float32).reshape(-1, 3) / 255.0
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    return {
        "mean": round(float(lum.mean()), 4),
        "p01": round(float(np.percentile(lum, 1)), 4),
        "p99": round(float(np.percentile(lum, 99)), 4),
        "clipped": round(float((rgb >= 0.995).any(axis=1).mean()), 4),
        "crushed": round(float((lum <= 0.005).mean()), 4),
    }


def make_chapter_specs():
    return [
        {
            "id": 1,
            "fcstd": "bagong-daungan-2026-12-16.FCStd",
            "title": "01 / 06  Bagong Daungan Master 6-Tier FreeCAD Assembly (0/72 OCCT Clashes)",
            "subtitle": "8 Populated Drums | Harbour & 150 m Dome | 3 Hollow Twin-Vault Shipyards | F26 100-Sphere Farm | External Arrays",
            "badge": "STATIC OVERVIEW | 62 PARTS | 210.56 Mt | 0/72 CLASHES",
            "deflection": 1.8,
            "skip": {"ExternalCoolVanes_5Sectors", "FamilyReserveRadiators_4Wings"},
            "cam_fn": lambda s: (
                spherical_orbit((5600.0, -4000.0, 2600.0), (-3600.0, -4800.0, 1450.0), (0.0, 1200.0, -880.0), s),
                (0.0, 1200.0, -880.0),
            ),
            "spin_fn": None,
        },
        {
            "id": 2,
            "fcstd": "bagong-k0-drum-detail-2026-12-16.FCStd",
            "title": "02 / 06  k0 Harbour Drum Cutaway (G3 90 mm + T-Rings + 11 Bearing Stations + 250 K Shroud)",
            "subtitle": "2 km Cavern Liner, Segmented 0.5 m Aerogel, 12 Clocked Cryo Headers (r=133.2 m), Cellar Girders & Rotating Lifts",
            "badge": "k0 ROTATION: 2.0 RPM (3x TIME-LAPSE) | 0.5 g",
            "deflection": 0.8,
            "skip": set(),
            "cam_fn": lambda s: (
                lerp3((620.0, -240.0, -180.0), (540.0, 1080.0, -140.0), s),
                lerp3((0.0, 920.0, -480.0), (0.0, 1480.0, -480.0), s),
            ),
            "spin_fn": lambda t_ch: ({"k0_LiftShafts_4x"}, (0.0, -480.0), 36.0 * t_ch),
        },
        {
            "id": 3,
            "fcstd": "bagong-f13-hub-seal-detail-2026-12-16.FCStd",
            "title": "03 / 06  F13 Rotating Hub & 2-Stage Active Scavenge Labyrinth Seal (Y = 534..626 m)",
            "subtitle": "9 Tapered Fins + 3 Grooved Plenums + 8 Nozzles | 8-Conv Bellows (+/-500 mm) | 4 Slip Rings | R84 Rotating Core",
            "badge": "F13/R84 HUB SPIN: 2.0 RPM (3x) | 136.5 mm CLEAR",
            "deflection": 0.18,
            "skip": {"k0_NearEndcap_G3_400_Cutaway", "k0_OffsetCollarKeepOut"},
            "cam_fn": lambda s: (
                eval_3pt((158.0, 478.0, -372.0), (132.0, 504.0, -396.0), (144.0, 608.0, -386.0), s),
                (0.0, 582.0, -480.0),
            ),
            "spin_fn": lambda t_ch: (
                {
                    "k0_R84_UtilitySleeves_16x",
                    "k0_R84_ReactionSpokes_12x",
                    "k0_R84_TransferChambers_3x",
                    "k0_LiftShafts_4x",
                },
                (0.0, -480.0),
                36.0 * t_ch,
            ),
        },
        {
            "id": 4,
            "fcstd": "bagong-bearing-station-detail-2026-12-16.FCStd",
            "title": "04 / 06  BMP-1 Bearing Station 01 1:1 Cutaway (Y = 810..845 m | 0.20 m Magnetic Air Gap)",
            "subtitle": "Live 48 Rotor Pole Shoes Gliding Past 48 Copper Stator Coils | 12 Dual Bogies | 24 Clevis Struts | Y=840 T-Frame",
            "badge": "BMP-1 ROTOR: 2.0 RPM REAL-TIME (25.1 m/s) | 0.20 m GAP",
            "deflection": 0.15,
            "skip": {"BMP1_Rotor_48Poles"},
            "cam_fn": lambda s: (
                eval_3pt((166.0, 778.0, -456.0), (148.0, 792.0, -465.0), (138.0, 804.0, -471.0), s),
                eval_3pt((121.0, 822.0, -480.5), (120.2, 820.5, -481.5), (120.1, 820.0, -482.5), s),
            ),
            "spin_fn": lambda t_ch: ({"BMP1_LivePoles_360"}, (0.0, -480.0), 12.0 * t_ch),
        },
        {
            "id": 5,
            "fcstd": "bagong-harbour-and-shipyards-detail-2026-12-16.FCStd",
            "title": "05 / 06  Harbour Ship Lock (F15 Pockets), L625 Twin-Vault Shipyards & F26 100-Sphere Farm",
            "subtitle": "150 m Dome + Berths & Lighters | 8 m Tie Wall (22.29 MN/m) + Bay-2 Hull Skeleton | 100 R=20 m Spheres + Hall",
            "badge": "HARBOUR + L625 YARDS + F26 100-SPHERE FARM",
            "deflection": 1.1,
            "skip": set(),
            "cam_fn": lambda s: (
                eval_3pt((3350.0, -2350.0, 1300.0), (1150.0, -680.0, -820.0), (1680.0, -980.0, 420.0), s),
                eval_3pt((-200.0, 950.0, -1100.0), (-680.0, 820.0, -1450.0), (0.0, 820.0, -120.0), s),
            ),
            "spin_fn": None,
        },
        {
            "id": 6,
            "fcstd": "bagong-farm-drum-detail-2026-12-16.FCStd",
            "title": "06 / 06  k2 Farm North 4-Tier Concentric Crop Drum Cutaway (X = +480 m)",
            "subtitle": "Canon 4-Tier Crop Decks (R = 112, 102, 92, 82 m) | 12 Segmented Spider Trusses (200 m Pitch) | Dual 700 MW Mains",
            "badge": "k2 FARM NORTH | 4-TIER CROPS (9.75 km^2) | 2x700 MW",
            "deflection": 0.85,
            "skip": set(),
            "cam_fn": lambda s: (
                eval_3pt((980.0, -180.0, 260.0), (840.0, 1150.0, 280.0), (1080.0, 200.0, 340.0), s),
                eval_3pt((480.0, 950.0, 0.0), (480.0, 1450.0, 0.0), (480.0, 1100.0, 0.0), s),
            ),
            "spin_fn": None,
        },
    ]


def build_bmp1_live_actors(manifest: dict, deflection_m: float):
    """Build stationary 240-deg backiron actor + world-clipped rotating 360-deg 48-pole actor."""
    slots = manifest["coordinate_frame"]["drum_slots"]
    k0_axis = tuple(slots[0]["xz_m"])
    liner = manifest["backed_fea"]["cavern_liner_and_bearing_pads"]
    barrel = manifest["backed_fea"]["barrel"]
    g3_skin_t = manifest["backed_fea_candidates"]["g3_ring_stiffened_hull"]["skin_thickness_m"]
    r_rot0 = max(barrel["inner_radius_m"] + g3_skin_t, 118.09)
    r_rot1 = liner["rotor_r_m"][1]
    y_sta = 820.0
    ry0, ry1 = y_sta - 0.5 * liner["ring_width_m"], y_sta + 0.5 * liner["ring_width_m"]
    bf_y0, bf_y1 = y_sta - 1.0, y_sta + 1.0

    backiron_parts = [
        make_annular_cylinder(r_rot0, 119.64, ry0, bf_y0 - 0.02, k0_axis, angle_deg=240.0),
        make_annular_cylinder(r_rot0, 119.64, bf_y1 + 0.02, ry1, k0_axis, angle_deg=240.0),
        make_annular_cylinder(119.60, 119.64, bf_y0 - 0.02, bf_y1 + 0.02, k0_axis, angle_deg=240.0),
    ]
    rotor_style = ((0.86, 0.72, 0.18), 0.35, 35.0, 1.0)
    backiron_actor = make_actor_from_shape(checked_compound(backiron_parts, "ch4_rotor_backiron"), deflection_m, rotor_style)

    poles_360 = make_segmented_poles_or_coils(
        119.65,
        r_rot1,
        ry0 + 0.3,
        ry1 - 0.3,
        liner["rotor_pole_count"],
        0.62,
        k0_axis,
        360.0,
    )
    pl_z = vtk.vtkPlane()
    pl_z.SetOrigin(k0_axis[0], 825.0, k0_axis[1])
    pl_z.SetNormal(0.0, 0.0, -1.0)
    pl_x = vtk.vtkPlane()
    pl_x.SetOrigin(k0_axis[0], 825.0, k0_axis[1])
    pl_x.SetNormal(1.0, 0.0, 0.0)
    poles_actor = make_actor_from_shape(
        checked_compound(poles_360, "ch4_rotor_poles_360"),
        deflection_m,
        rotor_style,
        clip_planes=(pl_z, pl_x),
    )
    return backiron_actor, poles_actor


def save_sheet(tiles, cols: int, rows: int, out_path: pathlib.Path, tw: int = 640, th: int = 360):
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 8, rows * th + (rows + 1) * 8), (15, 23, 42))
    for i, (im, label) in enumerate(tiles):
        r, c = divmod(i, cols)
        resized = im.resize((tw, th), Image.Resampling.LANCZOS)
        d = ImageDraw.Draw(resized, "RGBA")
        d.rectangle([(8, th - 30), (260, th - 6)], fill=(11, 18, 30, 215))
        d.text((14, th - 26), label, fill=(224, 242, 254, 255))
        sheet.paste(resized, (8 + c * (tw + 8), 8 + r * (th + 8)))
    sheet.save(out_path, optimize=True)


def render_raw_frame(rw, ren, w2i, cam_pos, focal_pt) -> np.ndarray:
    cam = ren.GetActiveCamera()
    cam.SetPosition(*cam_pos)
    cam.SetFocalPoint(*focal_pt)
    cam.SetViewUp(0.0, 0.0, 1.0)
    ren.ResetCameraClippingRange()
    rw.Render()
    w2i.Modified()
    w2i.Update()
    vtk_img = w2i.GetOutput()
    arr = vtk_img.GetPointData().GetScalars()
    raw = bytes(bytearray(arr))
    im = np.frombuffer(raw, dtype=np.uint8).reshape(HEIGHT, WIDTH, 3)
    return np.flipud(im).copy()


def main() -> int:
    t0 = time.time()
    FRAMES_DIR.mkdir(parents=True, exist_ok=True)
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    for old_f in FRAMES_DIR.glob("frame_*.png"):
        old_f.unlink()

    manifest = load_manifest()
    chapters = make_chapter_specs()
    fonts = build_fonts()
    total_ch = len(chapters)
    total_frames = total_ch * CHAPTER_FRAMES - (total_ch - 1) * XFADE_FRAMES

    # Pre-allocated slots for blending overlapping raw tails
    prev_tail = []  # list of (raw_rgb, ch_meta, ch_idx, local_frame)
    motion_tiles = []
    spin_tiles = []
    exposure_report = {}
    out_frame_idx = 0

    def emit_frame(raw_rgb: np.ndarray, ch_meta: dict, ch_idx: int, local_f: int):
        nonlocal out_frame_idx
        out_frame_idx += 1
        arr = raw_rgb
        if out_frame_idx <= FADE_EDGE_FRAMES:
            alpha = (out_frame_idx - 1) / float(FADE_EDGE_FRAMES)
            arr = np.clip(FADE_RGB + alpha * (arr.astype(np.float32) - FADE_RGB), 0, 255).astype(np.uint8)
        elif out_frame_idx > total_frames - FADE_EDGE_FRAMES:
            rem = total_frames - out_frame_idx
            alpha = rem / float(FADE_EDGE_FRAMES)
            arr = np.clip(FADE_RGB + alpha * (arr.astype(np.float32) - FADE_RGB), 0, 255).astype(np.uint8)

        global_u = (out_frame_idx - 1) / float(max(1, total_frames - 1))
        final_im = stamp_hud(arr, ch_meta["title"], ch_meta["subtitle"], ch_meta["badge"], ch_idx, total_ch, global_u, fonts)
        final_im.save(FRAMES_DIR / f"frame_{out_frame_idx:05d}.png", compress_level=1)

        if local_f in (15, 75, 135, 195):
            motion_tiles.append((final_im.copy(), f"Ch{ch_meta['id']} f={local_f:03d} ({out_frame_idx / FPS:.1f}s)"))
        if ch_meta["id"] == 3 and local_f in (30, 60, 90, 120, 150, 180):
            spin_tiles.append((final_im.copy(), f"F13 Spin f={local_f:03d} ({local_f / FPS:.1f}s)"))
        if ch_meta["id"] == 4 and local_f in (30, 60, 90, 120, 150, 180):
            spin_tiles.append((final_im.copy(), f"BMP-1 Poles f={local_f:03d} ({local_f / FPS:.1f}s)"))

    for ch_idx, ch in enumerate(chapters):
        doc = App.openDocument(str(OUT_DIR / ch["fcstd"]))
        rw, ren, w2i = setup_renderer_1080p()
        actors = {}
        for obj in doc.Objects:
            if not obj.isDerivedFrom("Part::Feature") or obj.Name in ch["skip"]:
                continue
            actor = make_actor_from_shape(obj.Shape, ch["deflection"], pick_style(obj))
            ren.AddActor(actor)
            actors[obj.Name] = actor

        if ch["id"] == 4:
            backiron_actor, poles_actor = build_bmp1_live_actors(manifest, ch["deflection"])
            ren.AddActor(backiron_actor)
            ren.AddActor(poles_actor)
            actors["BMP1_Backiron_240"] = backiron_actor
            actors["BMP1_LivePoles_360"] = poles_actor

        # Render all CHAPTER_FRAMES raw RGB frames for this chapter
        ch_exposures = []
        new_tail = []
        for lf in range(CHAPTER_FRAMES):
            u = lf / float(CHAPTER_FRAMES - 1)
            s = smoothstep(u)
            t_ch = lf / float(FPS)
            cam_pos, focal_pt = ch["cam_fn"](s)
            if ch["spin_fn"] is not None:
                spin_names, axis_xz, angle_deg = ch["spin_fn"](t_ch)
                tf = make_axis_rotation_transform(axis_xz, angle_deg)
                for sname in spin_names:
                    if sname in actors:
                        actors[sname].SetUserTransform(tf)

            raw_rgb = render_raw_frame(rw, ren, w2i, cam_pos, focal_pt)
            if lf in (20, 105, 190):
                ch_exposures.append(measure_exposure(raw_rgb))

            if ch_idx > 0 and lf < XFADE_FRAMES:
                prev_raw, prev_ch, prev_idx, prev_lf = prev_tail[lf]
                alpha = (lf + 1) / float(XFADE_FRAMES + 1)
                blended = np.clip((1.0 - alpha) * prev_raw.astype(np.float32) + alpha * raw_rgb.astype(np.float32), 0, 255).astype(np.uint8)
                emit_frame(blended, ch if alpha >= 0.5 else prev_ch, ch_idx if alpha >= 0.5 else prev_idx, lf if alpha >= 0.5 else prev_lf)
            elif lf >= CHAPTER_FRAMES - XFADE_FRAMES and ch_idx < total_ch - 1:
                new_tail.append((raw_rgb, ch, ch_idx, lf))
            else:
                emit_frame(raw_rgb, ch, ch_idx, lf)

        prev_tail = new_tail
        App.closeDocument(doc.Name)
        rw.Finalize()

        ch_key = f"Ch{ch['id']}"
        exposure_report[ch_key] = {
            k: round(sum(e[k] for e in ch_exposures) / len(ch_exposures), 4)
            for k in ("mean", "p01", "p99", "clipped", "crushed")
        }
        print(f"Chapter {ch['id']}/6 rendered ({CHAPTER_FRAMES} frames, {round(time.time() - t0, 1)}s elapsed) exposure={exposure_report[ch_key]}")

    save_sheet(motion_tiles, 4, 6, RENDERS_DIR / "bagong_video_motion_sheet.png")
    save_sheet(spin_tiles, 3, 4, OUT_DIR / "bagong_video_spin_action_sheet.png")
    print(f"PASS: Rendered {out_frame_idx} frames ({out_frame_idx / FPS:.1f}s @ {FPS}fps) + motion sheets in {time.time() - t0:.1f}s")
    print("EXPOSURE_SUMMARY:", exposure_report)
    return 0


if __name__ in ("__main__", "render_3d_video"):
    sys.exit(main())
