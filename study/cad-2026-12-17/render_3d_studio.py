"""Offscreen VTK 3D studio cutaway renderer for Bagong Daungan 6-tier FreeCAD CAD.

Loads the 6 `.FCStd` assemblies under `./out/`, tessellates every `Part::Feature` directly from
OpenCASCADE B-Rep shapes (`Shape.tessellate(tol)`), renders 6 crisp anti-aliased 2000x1300 3D shaded
cutaway plates using 3-point studio lighting + `vtkPolyDataNormals`, overlays crisp titles & spec
chips via PIL, and stitches `bagong_3d_studio_contact_sheet.png` in `./renders/`.

Note: `import FreeCAD as App` precedes stdlib/vtk imports (`Init.py` globals guard).
"""

import FreeCAD as App
import Part
import pathlib
import sys

import vtk
from PIL import Image, ImageDraw, ImageFont

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "out"
RENDERS_DIR = HERE / "renders"
MM = 1000.0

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


def setup_renderer():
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

    # 3-point studio lighting (key, cool fill, rim)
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
    return rw, ren


def add_doc_actors(ren, doc, deflection_m: float, skip_names=None):
    skip = skip_names or set()
    for obj in doc.Objects:
        if not obj.isDerivedFrom("Part::Feature") or obj.Name in skip:
            continue
        pd = shape_to_vtk_polydata(obj.Shape, deflection_m=deflection_m)
        mapper = vtk.vtkPolyDataMapper()
        mapper.SetInputData(pd)
        actor = vtk.vtkActor()
        actor.SetMapper(mapper)
        rgb, spec, spec_p, op = pick_style(obj)
        prop = actor.GetProperty()
        prop.SetColor(*rgb)
        prop.SetSpecular(spec)
        prop.SetSpecularPower(spec_p)
        prop.SetAmbient(0.24)
        prop.SetDiffuse(0.76)
        prop.SetOpacity(op)
        ren.AddActor(actor)


def capture_scene(fcstd_name: str, out_png: str, cam_pos, focal_pt, view_up, title: str, subtitle: str, deflection_m: float = 0.5, skip_names=None):
    doc = App.openDocument(str(OUT_DIR / fcstd_name))
    rw, ren = setup_renderer()
    add_doc_actors(ren, doc, deflection_m=deflection_m, skip_names=skip_names)

    cam = ren.GetActiveCamera()
    cam.SetPosition(*cam_pos)
    cam.SetFocalPoint(*focal_pt)
    cam.SetViewUp(*view_up)
    ren.ResetCameraClippingRange()
    rw.Render()

    w2i = vtk.vtkWindowToImageFilter()
    w2i.SetInput(rw)
    w2i.Update()
    vtk_img = w2i.GetOutput()
    dims = vtk_img.GetDimensions()
    arr = vtk_img.GetPointData().GetScalars()
    raw = bytes(bytearray(arr))
    im = Image.frombytes("RGB", (dims[0], dims[1]), raw).transpose(Image.FLIP_TOP_BOTTOM)

    # Studio annotation banner overlay via PIL
    draw = ImageDraw.Draw(im, "RGBA")
    draw.rectangle([(0, 0), (im.width, 84)], fill=(11, 18, 30, 215))
    draw.line([(0, 84), (im.width, 84)], fill=(56, 189, 248, 220), width=3)
    try:
        f_title = ImageFont.truetype("C:/Windows/Fonts/segoeuib.ttf", 30)
        f_sub = ImageFont.truetype("C:/Windows/Fonts/segoeui.ttf", 19)
    except Exception:
        f_title = ImageFont.load_default()
        f_sub = ImageFont.load_default()
    draw.text((26, 12), title, fill=(248, 250, 252, 255), font=f_title)
    draw.text((26, 50), subtitle, fill=(148, 210, 245, 255), font=f_sub)

    im.save(RENDERS_DIR / out_png, optimize=True)
    App.closeDocument(doc.Name)


def build_studio_contact_sheet():
    names = [
        "r01_whole_base_isometric_cutaway.png",
        "r02_k0_drum_cutaway_isometric.png",
        "r03_f13_hub_seal_exploded_cutaway.png",
        "r04_bmp1_bearing_station_closeup.png",
        "r05_harbour_yards_and_f26_cutaway.png",
        "r06_farm_drum_4tier_cutaway.png",
        "r07_tier10_fusion_and_f20_refuges.png",
        "r08_tier11_street_to_rock_townhouse_1to1.png",
    ]
    imgs = [Image.open(RENDERS_DIR / n).convert("RGB") for n in names]
    cw, ch = 1000, 650
    sheet = Image.new("RGB", (2 * cw + 24, 4 * ch + 40), (15, 23, 42))
    for i, im in enumerate(imgs):
        r, c = divmod(i, 2)
        cp = im.resize((cw, ch), Image.Resampling.LANCZOS)
        sheet.paste(cp, (8 + c * (cw + 8), 8 + r * (ch + 8)))
    sheet.save(RENDERS_DIR / "bagong_3d_studio_contact_sheet.png", optimize=True)


def main() -> int:
    RENDERS_DIR.mkdir(parents=True, exist_ok=True)
    capture_scene(
        "bagong-daungan-2026-12-17.FCStd",
        "r01_whole_base_isometric_cutaway.png",
        cam_pos=(5600.0, -4000.0, 2600.0),
        focal_pt=(0.0, 1200.0, -900.0),
        view_up=(0.0, 0.0, 1.0),
        title="Bagong Daungan Master 11-Tier FreeCAD v4 Assembly (0 PROPOSED_ENVELOPE | 0 Clashes)",
        subtitle="8 Populated Drums | Harbour & 50m Cellular F15 | 3 Yards | F26 100 Spheres | Tier 10 3 GW Fusion + 80x F20 Refuges",
        deflection_m=1.8,
        skip_names={"ExternalCoolVanes_5Sectors", "FamilyReserveRadiators_4Wings"},
    )
    capture_scene(
        "bagong-k0-drum-detail-2026-12-17.FCStd",
        "r02_k0_drum_cutaway_isometric.png",
        cam_pos=(620.0, -240.0, -180.0),
        focal_pt=(0.0, 920.0, -480.0),
        view_up=(0.0, 0.0, 1.0),
        title="k0 Harbour Drum Cutaway (G3 90 mm + T-Rings + 11 Bearing Stations + 250 K Shroud)",
        subtitle="2 km Cavern Liner, Segmented 0.5 m Aerogel, 12 Clocked Cryo Headers, Cellar Girders, G3_400 Endcaps & Lifts",
        deflection_m=0.8,
    )
    capture_scene(
        "bagong-f13-hub-seal-detail-2026-12-17.FCStd",
        "r03_f13_hub_seal_exploded_cutaway.png",
        cam_pos=(145.0, 495.0, -385.0),
        focal_pt=(0.0, 582.0, -480.0),
        view_up=(0.0, 0.0, 1.0),
        title="F13 Rotating Hub: 24-Conv PHYS-11 Bellows (3.84 m), J1-Safe G/R Guards & L647 35 kV Slip Rings",
        subtitle="4x G3_400 Knuckle Rings | 9 Tapered Fins + 3 Plenums | Aft Pilot (571.5..578.1 m) | R84 Offset Bridge",
        deflection_m=0.18,
        skip_names={"k0_NearEndcap_G3_400_Cutaway", "k0_OffsetCollarHousing"},
    )
    capture_scene(
        "bagong-bearing-station-detail-2026-12-17.FCStd",
        "r04_bmp1_bearing_station_closeup.png",
        cam_pos=(172.0, 774.0, -456.0),
        focal_pt=(122.0, 825.0, -480.0),
        view_up=(0.0, 0.0, 1.0),
        title="BMP-1 Bearing Station 01 1:1 Cutaway (Y = 810..845 m | 0.20 m Magnetic Air Gap)",
        subtitle="48 Rotor Poles | 48 Copper Stators | 12 Hydro-Pneumatic 4-Wheel Bogies (826 MPa Hertz) | 24 Struts (SF=21.2)",
        deflection_m=0.15,
    )
    capture_scene(
        "bagong-harbour-and-shipyards-detail-2026-12-17.FCStd",
        "r05_harbour_yards_and_f26_cutaway.png",
        cam_pos=(3350.0, -2350.0, 1300.0),
        focal_pt=(-200.0, 950.0, -1100.0),
        view_up=(0.0, 0.0, 1.0),
        title="Harbour Lock (50 m Cellular F15 Gate), L625 Twin-Vault Shipyards & F26 100-Sphere Farm",
        subtitle="150 m Dome + Berths | 7.6 h / 237 MW Lock Cycle | 8 m Tie Wall + Hull Skeleton | 100 Skirted Spheres",
        deflection_m=1.2,
    )
    capture_scene(
        "bagong-farm-drum-detail-2026-12-17.FCStd",
        "r06_farm_drum_4tier_cutaway.png",
        cam_pos=(980.0, -180.0, 260.0),
        focal_pt=(480.0, 950.0, 0.0),
        view_up=(0.0, 0.0, 1.0),
        title="k2 Farm North 4-Tier Concentric Crop Drum Cutaway (X = +480 m)",
        subtitle="Canon 4-Tier Crop Decks (R = 112..82 m) | 12 Spider Trusses | Dual 700 MW Mains | Staggered 1,075 MWe Cohorts",
        deflection_m=0.9,
    )
    capture_scene(
        "bagong-power-and-refuge-cavern-2026-12-17.FCStd",
        "r07_tier10_fusion_and_f20_refuges.png",
        cam_pos=(-450.0, 180.0, 1280.0),
        focal_pt=(-1120.0, 1350.0, 920.0),
        view_up=(0.0, 0.0, 1.0),
        title="Tier 10: 3.0 GW Deep Fusion Cavern (6 x 500 MWe Bio-Shielded Cores + 35 kV Bus)",
        subtitle="Paired with 80x Distributed F20 Cellar Refuge Cores (217.97 m Max Walk < 3 min, 72-hr Independent Survival)",
        deflection_m=0.8,
    )
    capture_scene(
        "bagong-street-to-rock-townhouse-1to1-2026-12-17.FCStd",
        "r08_tier11_street_to_rock_townhouse_1to1.png",
        cam_pos=(42.0, -52.0, 16.0),
        focal_pt=(0.0, 0.0, -10.0),
        view_up=(0.0, 0.0, 1.0),
        title="Tier 11: 1:1 Scale Street-to-Rock Livable Townhouse & Structural Strata Slice",
        subtitle="3-Storey Townhouse, Stairs, Streetcar & Canal | 5.85 m Cellar + F20 Vault | 90 mm G3 Hull | Shrouded Fins | 2.2 m Liner | Cryo-Rock",
        deflection_m=0.08,
    )
    build_studio_contact_sheet()
    print(f"PASS: Rendered 8 VTK 3D studio cutaways + contact sheet into {RENDERS_DIR}")
    return 0


if __name__ in ("__main__", "render_3d_studio"):
    sys.exit(main())
