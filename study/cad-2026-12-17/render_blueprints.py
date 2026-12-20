"""OCCT-sliced dimensioned blueprint & contact-sheet renderer for Bagong Daungan (2026-12-16).

Opens the three FreeCAD `.FCStd` assemblies under `./out/`, takes genuine OCCT planar sections
(`Shape.slice(normal, offset_mm)` with ordered head-to-tail wires and high-res circular arcs), and
renders 6 crisp 160 dpi dimensioned blueprint PNGs plus `bagong_cad_contact_sheet.png` in `./blueprints/`.
"""

import FreeCAD as App
import Part
import json
import math
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle
from PIL import Image

HERE = pathlib.Path(__file__).resolve().parent
OUT_DIR = HERE / "out"
BP_DIR = HERE / "blueprints"
MM = 1000.0


def wire_loops_2d(shape, normal_vec, offset_m: float, proj_axes: str):
    """Slice an OCCT shape on `normal_vec * r = offset_m` using OrderedEdges in head-to-tail sequence."""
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
                d_head = (pts[0] - last).Length
                d_tail = (pts[-1] - last).Length
                if d_tail < d_head:
                    pts.reverse()
                if (pts[0] - last).Length < 50.0:
                    pts_xyz.extend(pts[1:])
                else:
                    # Disconnected loop segment: flush and start fresh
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
    if proj_axes == "XY":
        return [(p.x / MM, p.y / MM) for p in pts_xyz]
    raise ValueError(proj_axes)


def plot_slice(ax, shape, normal_vec, offset_m: float, proj_axes: str, color: str, lw: float = 1.2, fill: bool = False, alpha: float = 0.25, label=None):
    loops = wire_loops_2d(shape, normal_vec, offset_m, proj_axes)
    used_label = label
    for coords in loops:
        xs = [c[0] for c in coords]
        ys = [c[1] for c in coords]
        if fill and len(xs) >= 3:
            ax.fill(xs, ys, facecolor=color, alpha=alpha, edgecolor="none")
        ax.plot(xs, ys, color=color, linewidth=lw, label=used_label)
        used_label = None
    return len(loops)


def style_blueprint_ax(ax, title: str, xlabel: str, ylabel: str):
    ax.set_facecolor("#F7FAFC")
    ax.grid(True, which="major", color="#CBD5E1", linestyle="-", linewidth=0.55)
    ax.grid(True, which="minor", color="#E2E8F0", linestyle=":", linewidth=0.35)
    ax.minorticks_on()
    ax.set_title(title, fontsize=11, fontweight="bold", color="#0F172A", pad=8)
    ax.set_xlabel(xlabel, fontsize=9, color="#1E293B")
    ax.set_ylabel(ylabel, fontsize=9, color="#1E293B")
    ax.tick_params(labelsize=8, colors="#334155")
    for sp in ax.spines.values():
        sp.set_edgecolor("#475569")


def obj_dict(doc):
    return {o.Name: o.Shape for o in doc.Objects if o.isDerivedFrom("Part::Feature")}


def render_01_whole_base_xz(whole, manifest):
    fig, ax = plt.subplots(figsize=(11, 9.5), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    style_blueprint_ax(
        ax,
        "Bagong Daungan Master Cross-Section (Y = 800 m Looking +Y | OCCT Exact Slice)",
        "X (m)",
        "Z (m)",
    )

    y_cut = 800.0
    plot_slice(ax, whole["Harbour_HollowLiner_And_Dome"], (0, 1, 0), y_cut, "XZ", "#1D4ED8", lw=1.8, fill=True, alpha=0.18, label="Harbour Liner/Membrane (R=150..151.5 m)")
    plot_slice(ax, whole["k0_CastSpoilLiner"], (0, 1, 0), y_cut, "XZ", "#64748B", lw=1.3, label="Cavern Liners (R=135.5..136.5 m)")
    plot_slice(ax, whole["Drums_k1_to_k7_HollowLiners"], (0, 1, 0), y_cut, "XZ", "#64748B", lw=1.1)
    plot_slice(ax, whole["k0_PressureBarrel_G3_90mm"], (0, 1, 0), y_cut, "XZ", "#0F172A", lw=1.5, label="G3 Drum Hulls (R=118.0 m, 90 mm + frames)")
    plot_slice(ax, whole["Drums_k1_to_k7_G3_HullsAndTRings"], (0, 1, 0), y_cut, "XZ", "#0F172A", lw=1.1)
    plot_slice(ax, whole["k0_HabitableFloorDeck_112m"], (0, 1, 0), y_cut, "XZ", "#D97706", lw=1.2, label="City Floor Decks (R=112 m)")
    plot_slice(ax, whole["Farms_k2_k6_FourTierCropDecks"], (0, 1, 0), y_cut, "XZ", "#15803D", lw=1.2, label="Farm 4-Tier Decks (k2, k6: R=112..82 m)")

    for yi in (1, 2, 3):
        lbl = "Hollow Twin-Vault Shipyards + 8 m Tie Wall (L625)" if yi == 1 else None
        plot_slice(ax, whole[f"YardBay_{yi}_HollowTwinVault"], (0, 1, 0), y_cut, "XZ", "#0369A1", lw=1.6, fill=False, label=lbl)

    plot_slice(ax, whole["F26_AirStorageFarm_100Spheres"], (0, 1, 0), 765.0, "XZ", "#0D9488", lw=1.4, fill=True, alpha=0.30, label="F26 100-Sphere 1.0 MPa Air Farm (R=20 m, y=765 cut)")
    plot_slice(ax, whole["F26_SupportSkirts_100x"], (0, 1, 0), 765.0, "XZ", "#475569", lw=1.0)
    plot_slice(ax, whole["F26_ManifoldHeaders"], (0, 1, 0), 765.0, "XZ", "#D97706", lw=1.2)

    ax.add_patch(Circle((0, 0), 480.0, fill=False, edgecolor="#94A3B8", linestyle="--", linewidth=0.9))
    for sl in manifest["coordinate_frame"]["drum_slots"]:
        sx, sz = sl["xz_m"]
        short_nm = "Church/\nMosque" if sl["name"] == "ChurchMosque" else sl["name"]
        ax.text(sx, sz, f"{sl['id_evidence']}\n{short_nm}", ha="center", va="center", fontsize=7.0, fontweight="bold", color="#0F172A")

    ax.text(0, 0, "Harbour\n(R=150 m)", ha="center", va="center", fontsize=7.5, fontweight="bold", color="#1E3A8A")
    ax.annotate("Harbour pillar\n192.0 m", xy=(0, -151.5), xytext=(-295, -185), arrowprops=dict(arrowstyle="->", color="#475569", lw=0.9), fontsize=8, color="#1E293B", bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.85, ec="none"))
    ax.annotate("Inter-drum rock pillar = 94.4 m", xy=(255, -355), xytext=(600, -560), arrowprops=dict(arrowstyle="->", color="#475569", lw=0.9), fontsize=8, color="#1E293B")
    ax.annotate("F26 Tank Farm (100x R=20 m)\n3.2M m3 usable | Tank-yard 330 m", xy=(-700, -1430), xytext=(-1550, -1120), arrowprops=dict(arrowstyle="->", color="#0F766E", lw=1.0), fontsize=8, fontweight="bold", color="#0F766E")
    ax.text(-1400, -2250, "Yard Bay 1\n(-1400, -2000)", ha="center", fontsize=8, color="#0369A1", fontweight="bold")
    ax.text(0, -2250, "Yard Bay 2 (central 8 m tie wall)\nYard-to-k0 pillar 1,270 m", ha="center", fontsize=8, color="#0369A1", fontweight="bold")
    ax.text(1400, -2250, "Yard Bay 3\n(+1400, -2000)", ha="center", fontsize=8, color="#0369A1", fontweight="bold")
    ax.text(0, -1770, "Yard-yard pillar = 880.0 m (symmetric)", ha="center", fontsize=8, color="#334155")

    ax.set_aspect("equal", "box")
    ax.set_xlim(-1850, 1850)
    ax.set_ylim(-2400, 750)
    ax.legend(loc="upper right", fontsize=7.5, framealpha=0.94)
    fig.tight_layout()
    fig.savefig(BP_DIR / "01_whole_base_xz_cross_section.png", dpi=160)
    plt.close(fig)


def render_02_whole_base_yz(whole):
    fig, ax = plt.subplots(figsize=(12.5, 7.5), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    style_blueprint_ax(
        ax,
        "Bagong Daungan Longitudinal Elevation (X = 0 m Section | BM36 Pit -> Yards)",
        "Depth into Asteroid Y (m)",
        "Vertical Elevation Z (m)",
    )

    plot_slice(ax, whole["Harbour_HollowLiner_And_Dome"], (1, 0, 0), 0.0, "YZ", "#1D4ED8", lw=1.7, fill=False, label="Harbour Liner & 150 m End Dome")
    plot_slice(ax, whole["F15_OuterLockGate_Y2_6"], (1, 0, 0), 0.0, "YZ", "#DC2626", lw=1.8, fill=True, alpha=0.35, label="F15 Gates (Outer Y=2..6, Inner 10 m Ice Door Y=390..400)")
    plot_slice(ax, whole["F15_InnerIceShieldDoor_10m_Y390"], (1, 0, 0), 0.0, "YZ", "#DC2626", lw=1.8, fill=True, alpha=0.35)
    plot_slice(ax, whole["k0_CastSpoilLiner"], (1, 0, 0), 0.0, "YZ", "#64748B", lw=1.2, label="k0 & k4 Cavern Liners")
    plot_slice(ax, whole["Drums_k1_to_k7_HollowLiners"], (1, 0, 0), 0.0, "YZ", "#64748B", lw=1.1)
    plot_slice(ax, whole["k0_PressureBarrel_G3_90mm"], (1, 0, 0), 0.0, "YZ", "#0F172A", lw=1.4, label="k0 G3 90 mm + T-Ring Frames & Endcaps")
    plot_slice(ax, whole["k0_ExternalT_RingFrames_20mPitch"], (1, 0, 0), 0.0, "YZ", "#D97706", lw=1.0)
    plot_slice(ax, whole["k0_NearEndcap_G3_400mm"], (1, 0, 0), 0.0, "YZ", "#0284C7", lw=1.5)
    plot_slice(ax, whole["k0_FarEndcap_G3_400mm"], (1, 0, 0), 0.0, "YZ", "#0284C7", lw=1.5)
    plot_slice(ax, whole["k0_HabitableFloorDeck_112m"], (1, 0, 0), 0.0, "YZ", "#EA580C", lw=1.0)
    plot_slice(ax, whole["Drums_k1_to_k7_G3_HullsAndTRings"], (1, 0, 0), 0.0, "YZ", "#334155", lw=1.0)
    plot_slice(ax, whole["Drums_k1_to_k7_Endcaps_G3_400"], (1, 0, 0), 0.0, "YZ", "#0284C7", lw=1.1)
    plot_slice(ax, whole["HubDocks_8x"], (1, 0, 0), 0.0, "YZ", "#64748B", lw=1.1, label="Airless Axis Docks & Near/Far Hub Halls")
    plot_slice(ax, whole["HubHalls_NearAndFar_16x"], (1, 0, 0), 0.0, "YZ", "#475569", lw=1.3)
    plot_slice(ax, whole["YardBay_2_HollowTwinVault"], (1, 0, 0), 0.0, "YZ", "#0369A1", lw=1.6, fill=True, alpha=0.22, label="Yard Bay 2 Tie Wall (Y=0..1000, Z=-2110..-1890)")
    plot_slice(ax, whole["YardAccessLine_Y520_Z1840"], (1, 0, 0), 0.0, "YZ", "#D97706", lw=2.0, fill=True, alpha=0.45, label="Yard Access Gallery (20 m Dog-Leg @ Z=-1080)")
    plot_slice(ax, whole["BM36_HarbourPitCollar_2600m"], (1, 0, 0), 0.0, "YZ", "#78716C", lw=1.5, label="BM36 Pit Collar / External Arrays")
    plot_slice(ax, whole["ExternalHotArray_1000K_12x"], (1, 0, 0), 0.0, "YZ", "#EF4444", lw=1.5)
    plot_slice(ax, whole["ExternalCryoFields_140K_200K"], (1, 0, 0), 0.0, "YZ", "#06B6D4", lw=1.5)

    ax.axvline(0.0, color="#0F172A", linestyle=":", linewidth=1.0)
    ax.text(25, 1150, "Asteroid Face Y = 0", rotation=90, fontsize=8, color="#334155")
    ax.annotate("F15 10 m Ice Door\n(Y = 390..400 m)", xy=(395, 150), xytext=(590, 225), arrowprops=dict(arrowstyle="->", color="#DC2626", lw=1.0), fontsize=7.8, color="#B91C1C", fontweight="bold", bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.88, ec="none"))
    ax.annotate("150 m Dome\nY = 2350..2500 m", xy=(2500, 0), xytext=(2380, -210), arrowprops=dict(arrowstyle="->", color="#1D4ED8", lw=1.0), fontsize=7.8, color="#1D4ED8", fontweight="bold", bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.88, ec="none"))
    ax.text(1620, -490, "k0 Harbour Drum (Y=620..2620, R=118/112 m)", ha="center", va="center", fontsize=8, fontweight="bold", color="#0F172A", bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.88, ec="none"))
    ax.text(1620, 480, "k4 Crews Drum (symmetric +480 m)", ha="center", va="center", fontsize=8, fontweight="bold", color="#0F172A", bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.88, ec="none"))
    ax.annotate("1,000 K Plant Array (Y=-360, Z=+2800)", xy=(-360, 2835), xytext=(80, 2760), arrowprops=dict(arrowstyle="->", color="#DC2626", lw=0.9), fontsize=8, color="#B91C1C")
    ax.annotate("140/200 K Cryo Array (Y=-340, Z=-2900)", xy=(-340, -2860), xytext=(120, -2780), arrowprops=dict(arrowstyle="->", color="#0891B2", lw=0.9), fontsize=8, color="#0E7490")

    ax.set_xlim(-550, 2980)
    ax.set_ylim(-3050, 3050)
    ax.legend(loc="lower right", fontsize=7.5, framealpha=0.94)
    fig.tight_layout()
    fig.savefig(BP_DIR / "02_whole_base_yz_longitudinal_section.png", dpi=160)
    plt.close(fig)


def render_03_k0_drum_bay_and_bearing(whole, _k0_doc):
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(13.5, 6.2), dpi=160, gridspec_kw={"width_ratios": [1.05, 1.25]})
    fig.patch.set_facecolor("#FFFFFF")

    style_blueprint_ax(axL, "k0 Bearing Station Cross-Section (Y = 820 m)", "Local dX from k0 Axis (m)", "Local dZ from k0 Axis (m)")
    def plot_k0_xz(shape, color, lw, fill=False, alpha=0.25, label=None):
        loops = wire_loops_2d(shape, (0, 1, 0), 820.0, "XZ")
        used = label
        for c in loops:
            xs = [p[0] for p in c]
            zs = [p[1] + 480.0 for p in c]
            if fill and len(xs) >= 3:
                axL.fill(xs, zs, facecolor=color, alpha=alpha, edgecolor="none")
            axL.plot(xs, zs, color=color, lw=lw, label=used)
            used = None

    plot_k0_xz(whole["k0_CastSpoilLiner"], "#64748B", 1.5, fill=False, label="Cast Liner (135.5..136.5 m)")
    plot_k0_xz(whole["k0_BearingPads_11x"], "#D97706", 1.5, fill=False, label="BMP-1 Bearing Pad (134.5..135.5 m)")
    plot_k0_xz(whole["k0_CryoCoolantHeaders_12x"], "#06B6D4", 1.5, fill=True, alpha=0.75, label="12 Coolant Headers (r=133.2 m, 7.5+30k)")
    plot_k0_xz(whole["k0_RadialStruts_11x24"], "#EA580C", 1.4, fill=True, alpha=0.45, label="24 Radial Struts (15 deg pitch)")
    plot_k0_xz(whole["k0_MagneticStators_11x"], "#2563EB", 1.6, fill=False, label="Stator (120.2..121.5 m, 0.20 m air gap)")
    plot_k0_xz(whole["k0_MagneticRotors_11x"], "#CA8A04", 1.6, fill=False, label="Rotor + Bearing Frame (118.09..120 m)")
    plot_k0_xz(whole["k0_PressureBarrel_G3_90mm"], "#0F172A", 1.7, fill=False, label="G3 90 mm Skin (118.0 m)")
    plot_k0_xz(whole["k0_HabitableFloorDeck_112m"], "#15803D", 1.5, fill=False, label="Street Deck (112.0 m)")
    axL.set_aspect("equal", "box")
    axL.set_xlim(98, 141)
    axL.set_ylim(-48, 52)
    axL.legend(loc="lower left", fontsize=6.9, framealpha=0.95)
    axL.annotate("0.20 m gap\n(120.0..120.2)", xy=(120.1 * math.cos(0.30), 120.1 * math.sin(0.30)), xytext=(101.5, 42.0), arrowprops=dict(arrowstyle="->", color="#1D4ED8", lw=0.9), fontsize=7.5, color="#1E3A8A", fontweight="bold", bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.9, ec="none"))
    axL.annotate("Header @ 7.5 deg\n(r = 133.2 m)", xy=(133.2 * math.cos(math.radians(7.5)), 133.2 * math.sin(math.radians(7.5))), xytext=(100.5, 16.0), arrowprops=dict(arrowstyle="->", color="#0891B2", lw=0.9), fontsize=7.5, color="#0E7490", fontweight="bold", bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.9, ec="none"))

    style_blueprint_ax(axR, "G3 Ring-Stiffened Half-Bay (Y = 812..910 m, R = 110..138 m)", "Axial Depth Y (m)", "Radius from k0 Axis (m)")
    def plot_k0_yr(shape, color, lw, fill=False, alpha=0.25, label=None):
        loops = wire_loops_2d(shape, (1, 0, 0), 0.0, "YZ")
        used = label
        for c in loops:
            ys = [p[0] for p in c]
            rs = [-p[1] - 480.0 for p in c]
            if min(rs) < 105.0 or max(ys) < 750.0 or min(ys) > 950.0:
                continue
            if fill and len(ys) >= 3:
                axR.fill(ys, rs, facecolor=color, alpha=alpha, edgecolor="none")
            axR.plot(ys, rs, color=color, lw=lw, label=used)
            used = None

    plot_k0_yr(whole["k0_CastSpoilLiner"], "#64748B", 1.4, fill=True, alpha=0.22, label="Cast Liner (135.5..136.5)")
    plot_k0_yr(whole["k0_AerogelInsulation_0p5m"], "#94A3B8", 1.2, fill=True, alpha=0.30, label="Segmented 0.5 m Aerogel (135.0..135.5)")
    plot_k0_yr(whole["k0_ThermalShroud250K"], "#06B6D4", 1.1, fill=True, alpha=0.30, label="250 K Thermal Shroud (134.8..135.0)")
    plot_k0_yr(whole["k0_BearingPads_11x"], "#D97706", 1.4, fill=True, alpha=0.38, label="Bearing Pad (815..825)")
    plot_k0_yr(whole["k0_RadialStruts_11x24"], "#EA580C", 1.3, fill=True, alpha=0.35, label="Struts & Backup Rollers")
    plot_k0_yr(whole["k0_MagneticStators_11x"], "#2563EB", 1.4, fill=True, alpha=0.35, label="Stator (120.2..121.5)")
    plot_k0_yr(whole["k0_MagneticRotors_11x"], "#EAB308", 1.4, fill=True, alpha=0.35, label="Rotor + Bearing Frame")
    plot_k0_yr(whole["k0_BearingStationFrames_11x"], "#475569", 1.4, fill=True, alpha=0.45)
    plot_k0_yr(whole["k0_ExternalT_RingFrames_20mPitch"], "#B45309", 1.5, fill=True, alpha=0.55, label="20 m T-Ring Frames (0.5x0.8 m + flange)")
    plot_k0_yr(whole["k0_PressureBarrel_G3_90mm"], "#0F172A", 1.8, label="G3 90 mm Skin (VM 175.5 MPa @ 2.93 rpm)")
    plot_k0_yr(whole["k0_HabitableFloorDeck_112m"], "#15803D", 1.3, label="112 m Habitable Floor")

    axR.annotate("20 m Frame Pitch\n(u_r = 22.9..104.9 mm)", xy=(840, 118.89), xytext=(830, 123.5), arrowprops=dict(arrowstyle="->", color="#B45309", lw=1.0), fontsize=7.8, fontweight="bold", color="#92400E")
    axR.text(840, 130.5, "17 m Airless Vacuum Gap", fontsize=7.8, color="#475569", fontweight="bold")
    axR.set_xlim(810, 910)
    axR.set_ylim(110.5, 138.0)
    axR.legend(loc="center right", fontsize=6.9, framealpha=0.95)
    fig.tight_layout()
    fig.savefig(BP_DIR / "03_k0_drum_structural_bay_and_bearing.png", dpi=160)
    plt.close(fig)


def render_04_f13_and_r84_longitudinal(whole, f13):
    fig, (axTop, axBot) = plt.subplots(2, 1, figsize=(12.5, 9.0), dpi=160, gridspec_kw={"height_ratios": [1.0, 1.15]})
    fig.patch.set_facecolor("#FFFFFF")

    style_blueprint_ax(axTop, "F13 Connected 40 m Torispherical Endcap Profile (G3_400: 90/400/160/280 mm, Hoop SF=1.55)", "Axial Depth Y (m)", "Radius from k0 Axis (m)")
    def plot_f13_yr(ax, shape, color, lw, fill=False, alpha=0.25, label=None, y_min=530.0, y_max=635.0):
        loops = wire_loops_2d(shape, (1, 0, 0), 0.0, "YZ")
        used = label
        for c in loops:
            ys = [p[0] for p in c]
            rs = [p[1] + 480.0 for p in c]
            if max(ys) < y_min or min(ys) > y_max or max(rs) < -2.0:
                continue
            if all(r >= -0.2 for r in rs):
                if fill and len(ys) >= 3:
                    ax.fill(ys, rs, facecolor=color, alpha=alpha, edgecolor="none")
                ax.plot(ys, rs, color=color, lw=lw, label=used)
                used = None

    plot_f13_yr(axTop, whole["k0_NearEndcap_G3_400mm"], "#1D4ED8", 1.8, fill=True, alpha=0.35, label="G3_400 Endcap (Peak VM 205.4 MPa, SF_coll=6.22)")
    plot_f13_yr(axTop, whole["k0_PressureBarrel_G3_90mm"], "#0F172A", 1.8, label="G3 90 mm Barrel (Y >= 620)")
    plot_f13_yr(axTop, whole["k0_LiftShafts_4x"], "#D97706", 1.5, fill=True, alpha=0.30, label="Radial Lift Shafts (Y=612..618, clear of cap & bridge)")
    plot_f13_yr(axTop, whole["k0_R84_OffsetBearingBridges_NearFar"], "#059669", 1.6, fill=True, alpha=0.45, label="R84 Offset Bearing Bridge (Y=601..610)")
    plot_f13_yr(axTop, whole["k0_LabyrinthSeals_NearFar"], "#0D9488", 1.6, fill=True, alpha=0.45, label="r=16 m 2-Stage Labyrinth Seal (Y=555..562)")
    axTop.annotate("400 mm Knuckle Belt\nsigma_theta_min = -159 MPa\nHoop Buckling SF = 1.55", xy=(610, 117.0), xytext=(562, 92.0), arrowprops=dict(arrowstyle="->", color="#1D4ED8", lw=1.0), fontsize=8, fontweight="bold", color="#1E3A8A")
    axTop.annotate("2 m Nozzle Flare & 16 m Neck", xy=(579, 17.5), xytext=(553, 46.0), arrowprops=dict(arrowstyle="->", color="#0F172A", lw=0.9), fontsize=8, color="#0F172A")
    axTop.set_xlim(548, 632)
    axTop.set_ylim(0, 125)
    axTop.legend(loc="lower left", fontsize=7.5, framealpha=0.94)

    style_blueprint_ax(axBot, "F13 Rotating Hub & R84 Collision-Free Offset Bridge Detail (Y = 534..622 m, R = 0..34 m)", "Axial Depth Y (m)", "Radius from k0 Axis (m)")
    plot_f13_yr(axBot, f13["k0_NearHubHall_Flange"], "#475569", 1.6, fill=True, alpha=0.35, label="Near Hub Hall Flange (R=29..30)")
    plot_f13_yr(axBot, f13["k0_OffsetCollarHousing"], "#DC2626", 1.4, fill=True, alpha=0.18, label="Static Collar Housing (R=18..24)")
    plot_f13_yr(axBot, f13["k0_2Stage_LabyrinthSeal_9Teeth"], "#059669", 1.5, fill=True, alpha=0.45, label="2-Stage Labyrinth (9 Fins, 50 um, 280.2 kW)")
    plot_f13_yr(axBot, f13["k0_ScavengePlenums_1kPa_100Pa_10Pa"], "#0284C7", 1.4, fill=True, alpha=0.45, label="Scavenge Plenums (1 kPa / 100 Pa / 10 Pa)")
    plot_f13_yr(axBot, f13["k0_BellowsCarrier_24Conv_3p84m"], "#D97706", 1.4, fill=True, alpha=0.55, label="24-Conv PHYS-11 Bellows (3.84 m, 417 MPa)")
    plot_f13_yr(axBot, f13["k0_VacuumExtractionNozzles_8x"], "#0891B2", 1.4, fill=True, alpha=0.45)
    plot_f13_yr(axBot, f13["k0_SlipRings_35kV_4x_And_Brushes"], "#B45309", 1.4, fill=True, alpha=0.45, label="L647 35 kV Slip Rings + Brushes (R=7.6..8.4)")
    plot_f13_yr(axBot, f13["k0_J1_Guard_G_Y562"], "#059669", 1.5, fill=True, alpha=0.40, label="J1 Guards G/R (562/568) & Aft Pilot (571.5..578)")
    plot_f13_yr(axBot, f13["k0_J1_Guard_R_Y568"], "#059669", 1.5, fill=True, alpha=0.40)
    plot_f13_yr(axBot, f13["k0_J1_RetractablePilot_Y571_578"], "#F59E0B", 1.5, fill=True, alpha=0.45)
    plot_f13_yr(axBot, f13["k0_NearAxisCrossing_7p2m"], "#334155", 1.4, fill=True, alpha=0.30, label="Airlock Crossing (R=3.2..3.6)")
    plot_f13_yr(axBot, f13["k0_R84_TransferChambers_3x"], "#E11D48", 1.3, fill=True, alpha=0.28, label="3 Transfer Chambers (Y=555..575)")
    plot_f13_yr(axBot, f13["k0_R84_UtilitySleeves_16x"], "#06B6D4", 1.4, fill=True, alpha=0.35, label="16 Utility Sleeves & 12 Re-Clocked Spokes (Y=576..598)")
    plot_f13_yr(axBot, f13["k0_HubRoom_28m"], "#64748B", 1.3, fill=True, alpha=0.30, label="Hub Room Wall (R=13.85..14, Y=581..600)")
    plot_f13_yr(axBot, f13["k0_R84_RibbedOffsetBridge_Y601_610"], "#10B981", 1.8, fill=True, alpha=0.55, label="Ribbed R84 Bridge (r=12.2..13.8, Y=601..610, 0.65 MPa)")
    plot_f13_yr(axBot, f13["k0_LiftShafts_4x"], "#F59E0B", 1.5, fill=True, alpha=0.35, label="4 Lift Shafts (Y=612..618)")
    plot_f13_yr(axBot, f13["k0_Neck_16m_Cylinder_Flanged"], "#1D4ED8", 1.6, fill=True, alpha=0.35, label="16 m Flanged Hub Neck (t=280 mm)")

    axBot.annotate("9 teeth + bellows\n(+/-500 mm stroke)", xy=(558.5, 16.5), xytext=(543, 25.5), arrowprops=dict(arrowstyle="->", color="#059669", lw=1.0), fontsize=7.5, fontweight="bold", color="#047857")
    axBot.annotate("200 mm radial &\n1000/2000 mm axial\nclearances", xy=(605, 13.8), xytext=(594, 23.0), arrowprops=dict(arrowstyle="->", color="#059669", lw=1.0), fontsize=7.5, fontweight="bold", color="#047857")
    axBot.set_xlim(534, 622)
    axBot.set_ylim(0, 34)
    axBot.legend(loc="upper center", fontsize=6.6, ncol=3, framealpha=0.95)
    fig.tight_layout()
    fig.savefig(BP_DIR / "04_f13_endcap_and_r84_hub_longitudinal.png", dpi=160)
    plt.close(fig)


def render_05_r84_clocking_and_f27(whole, f13):
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(13.8, 6.6), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")

    style_blueprint_ax(axL, "R84 Hub Azimuthal Clocking (Y = 585 m Cut | 136.5 mm Min Clearance)", "Local dX from k0 Axis (m)", "Local dZ from k0 Axis (m)")
    def plot_f13_xz(shape, y_val, color, lw, fill=False, alpha=0.3, label=None):
        loops = wire_loops_2d(shape, (0, 1, 0), y_val, "XZ")
        used = label
        for c in loops:
            xs = [p[0] for p in c]
            zs = [p[1] + 480.0 for p in c]
            if fill and len(xs) >= 3:
                axL.fill(xs, zs, facecolor=color, alpha=alpha, edgecolor="none")
            axL.plot(xs, zs, color=color, lw=lw, label=used)
            used = None

    plot_f13_xz(f13["k0_HubRoom_28m"], 585.0, "#475569", 1.7, fill=False, label="Hub Room Outer Liner (R=14.0 m)")
    plot_f13_xz(f13["k0_R84_RibbedOffsetBridge_Y601_610"], 605.0, "#059669", 1.7, fill=False, label="Ribbed R84 Offset Bridge @ Y=605 (r=12.2..13.8 m)")
    plot_f13_xz(f13["k0_R84_UtilitySleeves_16x"], 585.0, "#0284C7", 1.3, fill=True, alpha=0.45, label="16 Utility Sleeves (22.5 deg * k, OD 1.80 m)")
    plot_f13_xz(f13["k0_R84_ReactionSpokes_12x"], 585.0, "#D97706", 1.3, fill=True, alpha=0.50, label="12 Re-Clocked Reaction Spokes (11.25 + 90q + 22.5j)")
    plot_f13_xz(f13["k0_R84_TransferChambers_3x"], 565.0, "#E11D48", 1.3, fill=False, label="3 Transfer Chambers @ Y=565 (R_mid=8.08)")
    axL.set_aspect("equal", "box")
    axL.set_xlim(-17.0, 17.0)
    axL.set_ylim(-17.5, 22.0)
    axL.legend(loc="upper right", fontsize=6.9, framealpha=0.95)
    axL.text(-16.0, -16.2, "Verified 136.5 mm min arc gap\nbetween 16 sleeves & 12 spokes", fontsize=7.5, fontweight="bold", color="#0F766E", bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.92))

    style_blueprint_ax(axR, "F27 Spoke 20 m Dog-Leg Radiation Network (Y = 520 m Transfer Plane)", "X (m)", "Z (m)")
    plot_slice(axR, whole["Harbour_HollowLiner_And_Dome"], (0, 1, 0), 520.0, "XZ", "#1D4ED8", lw=1.7, fill=False, label="Harbour Cast Wall (R=150..151.5)")
    plot_slice(axR, whole["HubHalls_NearAndFar_16x"], (0, 1, 0), 520.0, "XZ", "#475569", lw=1.5, fill=False, label="8 Near Hub Halls (R=29..30)")
    plot_slice(axR, whole["HarbourSpokes_DogLeg_8x"], (0, 1, 0), 520.0, "XZ", "#D97706", lw=1.6, fill=True, alpha=0.35, label="8 Dog-Leg Spokes (20 m jog, r=4.0 m)")
    plot_slice(axR, whole["F27_DogLegRadiationBaffles_16x"], (0, 1, 0), 520.0, "XZ", "#059669", lw=1.3, fill=True, alpha=0.40, label="16 F27 Elbow Baffles (7.79e-8 mSv/yr << 0.3)")
    plot_slice(axR, whole["RingTunnels_NearFar_And_Galleries"], (0, 1, 0), 520.0, "XZ", "#0F172A", lw=1.3, label="Ring Tunnel (R=480, r=4.0) & Galleries (Y=512)")
    plot_slice(axR, whole["YardAccessLine_Y520_Z1840"], (0, 1, 0), 520.0, "XZ", "#EA580C", lw=1.5, label="Yard Access Gallery (Z -> -1840)")

    axR.set_aspect("equal", "box")
    axR.set_xlim(-620, 620)
    axR.set_ylim(-680, 560)
    axR.legend(loc="lower left", fontsize=6.8, framealpha=0.95)
    fig.tight_layout()
    fig.savefig(BP_DIR / "05_r84_hub_axial_clocking_and_f27_dogleg.png", dpi=160)
    plt.close(fig)


def render_06_harbour_yards_and_tanks(whole):
    fig = plt.figure(figsize=(13.5, 8.0), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    gs = fig.add_gridspec(2, 2, height_ratios=[1.0, 1.05])
    axTop = fig.add_subplot(gs[0, :])
    axBL = fig.add_subplot(gs[1, 0])
    axBR = fig.add_subplot(gs[1, 1])

    style_blueprint_ax(axTop, "Harbour Ship Lock, F15 Doors, Cantilevered Berths & 150 m Dome (X = 0 / +105 m Sections)", "Depth Y (m)", "Z (m)")
    plot_slice(axTop, whole["Harbour_HollowLiner_And_Dome"], (1, 0, 0), 0.0, "YZ", "#1D4ED8", lw=1.8, fill=False, label="19 mm Vectran Membrane + Cast Wall (15.20 MN/m hoop)")
    plot_slice(axTop, whole["F15_OuterLockGate_Y2_6"], (1, 0, 0), 0.0, "YZ", "#DC2626", lw=1.7, fill=True, alpha=0.35, label="F15 Outer Gate (Y=2..6) & 10 m Inner Ice Door (Y=390..400)")
    plot_slice(axTop, whole["F15_InnerIceShieldDoor_10m_Y390"], (1, 0, 0), 0.0, "YZ", "#DC2626", lw=1.7, fill=True, alpha=0.35)
    plot_slice(axTop, whole["Harbour_Berths_Shrines_And_Rails"], (1, 0, 0), 105.0, "YZ", "#D97706", lw=1.4, fill=True, alpha=0.45, label="7 Berths (b0..b6), Shrines & 45-deg Rails @ X=+105 m")
    axTop.text(200, 0, "400 m Ship Lock\n(33,000 t air cycle)", ha="center", va="center", fontsize=8, fontweight="bold", color="#991B1B")
    axTop.text(1450, 75, "Pressurized Harbour Vault (2,350 m cyl + 150 m hemisphere dome = 2,500 m)", ha="center", fontsize=8.5, fontweight="bold", color="#1E3A8A")
    axTop.set_xlim(-40, 2550)
    axTop.set_ylim(-185, 195)
    axTop.legend(loc="lower right", fontsize=7.5, framealpha=0.94)

    style_blueprint_ax(axBL, "L625 Twin-Vault Shipyard Bay 2 (Y = 500 m | 22.29 MN/m Tie Wall)", "X (m)", "Z (m)")
    plot_slice(axBL, whole["YardBay_2_HollowTwinVault"], (0, 1, 0), 500.0, "XZ", "#0369A1", lw=1.8, fill=False, label="Twin R=110 m Arch Shells + 8 m Tie Wall")
    plot_slice(axBL, whole["YardAccessLine_Y520_Z1840"], (0, 1, 0), 520.0, "XZ", "#D97706", lw=1.7, fill=True, alpha=0.45, label="Yard Access Manifold (Z=-1840, 47 m roof clear)")
    axBL.set_aspect("equal", "box")
    axBL.set_xlim(-255, 255)
    axBL.set_ylim(-2140, -1790)
    axBL.legend(loc="upper right", fontsize=7.0, framealpha=0.94)

    style_blueprint_ax(axBR, "F26 10-Bar Air Tank Farm (X = -700 m Cut | 100 x R=20 m Spheres)", "Depth Y (m)", "Z (m)")
    plot_slice(axBR, whole["F26_AirStorageFarm_100Spheres"], (1, 0, 0), -700.0, "YZ", "#0D9488", lw=1.5, fill=True, alpha=0.35, label="100 x R=20 m Spheres (t=78 mm, 128.2 MPa Lame hoop)")
    plot_slice(axBR, whole["F26_SupportSkirts_100x"], (1, 0, 0), -700.0, "YZ", "#475569", lw=1.2)
    plot_slice(axBR, whole["F26_ManifoldHeaders"], (1, 0, 0), -700.0, "YZ", "#D97706", lw=1.3, label="1.2 m Manifold & Cross Header")
    plot_slice(axBR, whole["F26_CompressorHall"], (1, 0, 0), -700.0, "YZ", "#2563EB", lw=1.4, fill=True, alpha=0.25, label="Compressor Hall (120x60x40 m)")
    axBR.text(740, -1355, "3.351M m3 gross / 3.200M m3 usable | Stores 38,701 t @ 1.0 MPa (~1.17x lock)", ha="center", va="center", fontsize=7.6, fontweight="bold", color="#0F766E", bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.9, ec="none"))
    axBR.set_aspect("equal", "box")
    axBR.set_xlim(270, 1180)
    axBR.set_ylim(-1555, -1330)
    axBR.legend(loc="lower right", fontsize=7.0, framealpha=0.94)

    fig.tight_layout()
    fig.savefig(BP_DIR / "06_harbour_shipyards_and_f26_tank_farm.png", dpi=160)
    plt.close(fig)


def render_07_tier10_and_tier11(t10, t11):
    fig, (axL, axR) = plt.subplots(1, 2, figsize=(13.5, 6.4), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    style_blueprint_ax(axL, "Tier 10: 3.0 GW Fusion Power Cavern (X = -1120 m Plan Section)", "Axial Depth Y (m)", "Z (m)")
    plot_slice(axL, t10["FusionCavern_3GW_Liner"], (1, 0, 0), -1120.0, "YZ", "#64748B", lw=1.6, fill=True, alpha=0.22, label="3.0 GW Cavern Liner (140x650x90 m)")
    plot_slice(axL, t10["FusionReactors_6x500MWe"], (1, 0, 0), -1120.0, "YZ", "#0284C7", lw=1.6, fill=True, alpha=0.45, label="6 x 500 MWe Reactors")
    plot_slice(axL, t10["FusionBioShields_6x"], (1, 0, 0), -1120.0, "YZ", "#0D9488", lw=1.4, fill=False, label="3.5 m Borated Bio-Shields (<4.25e-18 mSv/yr)")
    plot_slice(axL, t10["Fusion35kV_Busway"], (1, 0, 0), -1120.0, "YZ", "#D97706", lw=1.5, fill=True, alpha=0.50, label="35 kV HV Busway Trunk")
    axL.set_aspect("equal", "box")
    axL.set_xlim(500, 1780)
    axL.set_ylim(840, 1000)
    axL.legend(loc="lower left", fontsize=7.0, framealpha=0.95)

    style_blueprint_ax(axR, "Tier 11: 1:1 Street-to-Rock Cross-Section (Y = 0 m Cut | 0 Clashes)", "Local Width X (m)", "Radial Elevation Z from Street Deck (m)")
    plot_slice(axR, t11["T11_CryoGroutedAsteroidRock"], (0, 1, 0), 0.0, "XZ", "#334155", lw=1.3, fill=True, alpha=0.25, label="Cryo-Grouted Rock (Z=-34.5..-24.6 m)")
    plot_slice(axR, t11["T11_CastSpoilLiner_2p2m"], (0, 1, 0), 0.0, "XZ", "#78716C", lw=1.5, fill=True, alpha=0.35, label="Cast-Spoil Liner 2.2 m")
    plot_slice(axR, t11["T11_InterceptShield_200K_MLI"], (0, 1, 0), 0.0, "XZ", "#06B6D4", lw=1.4, label="200 K Intercept Shield + MLI")
    plot_slice(axR, t11["T11_G3_SteelHull_90mm"], (0, 1, 0), 0.0, "XZ", "#0F172A", lw=1.8, label="G3 90 mm Hull + T-Ring + 5.85 m Cellar")
    plot_slice(axR, t11["T11_CellarBoxGirders_5p85m"], (0, 1, 0), 0.0, "XZ", "#475569", lw=1.3)
    plot_slice(axR, t11["T11_ECLSS_35kV_Piping"], (0, 1, 0), 0.0, "XZ", "#D97706", lw=1.4, fill=True, alpha=0.60, label="Cellar ECLSS + 35 kV Mains")
    plot_slice(axR, t11["T11_StreetDeck_Slab"], (0, 1, 0), 0.0, "XZ", "#EA580C", lw=1.5)
    plot_slice(axR, t11["T11_SoilTerrace_1p15m"], (0, 1, 0), 0.0, "XZ", "#713F12", lw=1.3, fill=True, alpha=0.35)
    plot_slice(axR, t11["T11_3Storey_Townhouse_Frame"], (0, 1, 0), 0.0, "XZ", "#1D4ED8", lw=1.5, fill=True, alpha=0.28, label="3-Storey Livable Townhouse + Balcony + Sky Rib")
    plot_slice(axR, t11["T11_Streetcar_Tramway"], (0, 1, 0), 0.0, "XZ", "#CA8A04", lw=1.4, fill=True, alpha=0.50, label="Streetcar + East Canal + Trees")
    plot_slice(axR, t11["T11_WaterCanal"], (0, 1, 0), 0.0, "XZ", "#0284C7", lw=1.4, fill=True, alpha=0.50)
    plot_slice(axR, t11["T11_BoulevardTrees"], (0, 1, 0), 0.0, "XZ", "#15803D", lw=1.3, fill=True, alpha=0.40)
    axR.set_aspect("equal", "box")
    axR.set_xlim(-13.5, 13.5)
    axR.set_ylim(-36.0, 16.0)
    axR.legend(loc="lower right", fontsize=6.6, framealpha=0.95)
    fig.tight_layout()
    fig.savefig(BP_DIR / "07_tier10_fusion_refuge_and_tier11_street_to_rock.png", dpi=160)
    plt.close(fig)


def build_contact_sheet():
    names = [
        "01_whole_base_xz_cross_section.png",
        "02_whole_base_yz_longitudinal_section.png",
        "03_k0_drum_structural_bay_and_bearing.png",
        "04_f13_endcap_and_r84_hub_longitudinal.png",
        "05_r84_hub_axial_clocking_and_f27_dogleg.png",
        "06_harbour_shipyards_and_f26_tank_farm.png",
        "07_tier10_fusion_refuge_and_tier11_street_to_rock.png",
    ]
    imgs = [Image.open(BP_DIR / n).convert("RGB") for n in names]
    cell_w, cell_h = 920, 620
    sheet = Image.new("RGB", (2 * cell_w + 30, 4 * cell_h + 50), (255, 255, 255))
    for i, im in enumerate(imgs):
        r, c = divmod(i, 2)
        im_copy = im.copy()
        im_copy.thumbnail((cell_w, cell_h), Image.Resampling.LANCZOS)
        x0 = 10 + c * (cell_w + 10) + (cell_w - im_copy.width) // 2
        y0 = 10 + r * (cell_h + 10) + (cell_h - im_copy.height) // 2
        sheet.paste(im_copy, (x0, y0))
    sheet.save(BP_DIR / "bagong_cad_contact_sheet.png", optimize=True)


def main():
    BP_DIR.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((HERE / "bagong_cad_manifest.json").read_text(encoding="utf-8"))
    doc_whole = App.openDocument(str(OUT_DIR / "bagong-daungan-2026-12-17.FCStd"))
    doc_k0 = App.openDocument(str(OUT_DIR / "bagong-k0-drum-detail-2026-12-17.FCStd"))
    doc_f13 = App.openDocument(str(OUT_DIR / "bagong-f13-hub-seal-detail-2026-12-17.FCStd"))
    doc_t10 = App.openDocument(str(OUT_DIR / "bagong-power-and-refuge-cavern-2026-12-17.FCStd"))
    doc_t11 = App.openDocument(str(OUT_DIR / "bagong-street-to-rock-townhouse-1to1-2026-12-17.FCStd"))

    whole = obj_dict(doc_whole)
    k0_shapes = obj_dict(doc_k0)
    f13_shapes = obj_dict(doc_f13)
    t10_shapes = obj_dict(doc_t10)
    t11_shapes = obj_dict(doc_t11)

    render_01_whole_base_xz(whole, manifest)
    render_02_whole_base_yz(whole)
    render_03_k0_drum_bay_and_bearing(whole, k0_shapes)
    render_04_f13_and_r84_longitudinal(whole, f13_shapes)
    render_05_r84_clocking_and_f27(whole, f13_shapes)
    render_06_harbour_yards_and_tanks(whole)
    render_07_tier10_and_tier11(t10_shapes, t11_shapes)
    build_contact_sheet()

    for d in (doc_whole, doc_k0, doc_f13, doc_t10, doc_t11):
        App.closeDocument(d.Name)
    print(f"PASS: Rendered 7 blueprints + contact sheet into {BP_DIR}")


if __name__ in ("__main__", "render_blueprints"):
    main()
