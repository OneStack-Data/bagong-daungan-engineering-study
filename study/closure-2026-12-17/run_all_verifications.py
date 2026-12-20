"""Unified verification suite & master-design-basis builder for Bagong Daungan (closure-2026-12-17).

Usage:
    python run_all_verifications.py                # Verify all Phases 1-5 reports, CAD v4, Blender r3 & Rust tests
    python run_all_verifications.py --write-basis  # Also regenerate master-design-basis.json from verified JSONs
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE_ENG = HERE.parent
REPO = HERE.parents[3]
CAD_DIR = BASE_ENG / "cad-2026-12-17"
R3_DIR = REPO / "production/rocks/bagong-daungan/between-layers-r3"
R3_OUT = R3_DIR / "outputs"


def load_json(path: Path) -> dict:
    assert path.exists(), f"Missing artifact: {path}"
    return json.loads(path.read_text(encoding="utf-8"))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_and_collect() -> dict:
    # Phase 1: CalculiX 2.23 Structural Suite
    fea = load_json(HERE / "structural/structural_fea_report.json")
    assert fea["overall_status"] == "PASS", fea["overall_status"]
    for bname, brec in fea["benchmarks"].items():
        assert brec["status"] == "PASS", (bname, brec)
    for dname, drec in fea["decks"].items():
        assert drec["status"] == "PASS", (dname, drec)
    for aname, arec in fea["analytical"].items():
        assert arec["status"] == "PASS", (aname, arec)

    # Phase 2: Systems Engineering (#615, #618, #619)
    pth = load_json(HERE / "systems/power_thermal_report.json")
    ecl = load_json(HERE / "systems/eclss_report.json")
    lck = load_json(HERE / "systems/lock_maintenance_report.json")
    assert pth["overall_status"] == "PASS", pth
    assert ecl["overall_status"] == "PASS", ecl
    assert lck["overall_status"] == "PASS", lck

    # Phase 3: Survival, Excavation, Control, Founding & Radiation (#616, #620, #1485, #621)
    srv = load_json(HERE / "survival_construction_radiation/survival_shelters_report.json")
    exc = load_json(HERE / "survival_construction_radiation/excavation_report.json")
    ctl = load_json(HERE / "survival_construction_radiation/control_founding_report.json")
    rad = load_json(HERE / "survival_construction_radiation/radiation_mc_report.json")
    assert srv["overall_status"] == "PASS", srv
    assert exc["overall_status"] == "PASS", exc
    assert ctl["overall_status"] == "PASS", ctl
    assert rad["overall_status"] == "PASS", rad

    # Phase 4: FreeCAD 26.3 v4 11-Tier CAD Suite
    subprocess.run([sys.executable, str(CAD_DIR / "validate_manifest.py")], check=True)
    cad_manifest = load_json(CAD_DIR / "bagong_cad_manifest.json")
    clash = load_json(CAD_DIR / "clash-audit-report.json")
    bom = load_json(CAD_DIR / "cad-bom-report.json")
    assert clash["status"] == "PASS" and clash["clash_count"] == 0, clash
    assert cad_manifest["schema_version"] == "bagong-cad-2026-12-17-v4"
    assert cad_manifest["tiers"] == 11
    assert bom["documents"][0]["by_material"]["vectran_lcp"]["mass_t"] < 150000.0, bom["documents"][0]["by_material"]["vectran_lcp"]
    for dk in ("f11_liner_0p1MPa", "f11_liner_1MPa", "f11_liner_10MPa", "f11_liner_50MPa", "f11_harbour_101kpa_liner"):
        assert fea["decks"][dk]["max_u_mag_mm"] < 50.0, (dk, fea["decks"][dk]["max_u_mag_mm"])
    assert fea["decks"]["f26_sphere_skirt_nozzle"]["r_sphere_m"] == 20.0
    assert lck["harbour_lock_24h_ode"]["sphere_radius_m"] == 20.0
    assert lck["harbour_lock_24h_ode"]["peak_farm_pressure_kpa"] <= 1000.0
    rads = pth["raytraced_space_radiators"]
    assert rads["asteroid_semi_axes_m"] == [9500.0, 11000.0, 8000.0], rads["asteroid_semi_axes_m"]
    assert rads["pit_floor_vane_area_km2"] == 50.0, rads["pit_floor_vane_area_km2"]
    assert rads["total_rejection_capacity_mwth"] >= 10500.0, rads["total_rejection_capacity_mwth"]
    assert rad["geometry_mode"] == "3d_csg_raytrace" and rad["n_histories"] >= 1000000, rad

    # Phase 5: Blender 5.2 between-layers-r3 Whole-Station + Cutaways
    qa_r3 = load_json(R3_OUT / "qa_r3.json")
    stills_r3 = load_json(R3_OUT / "render_r3_stills.json")
    reopen_r3 = load_json(R3_OUT / "reopen_r3.json")
    flip_r3 = load_json(R3_OUT / "flip_r3.json")
    clips_r3 = {c: load_json(R3_OUT / f"clip-{c}.json") for c in ("station", "hub-phys11", "tunnel-bus", "k0-cellar")}

    assert qa_r3["proposed_objects_remaining"] == 0, qa_r3
    mqa = qa_r3["mesh_qa_section5"]
    for k in ("non_manifold_edges", "wire_edges", "boundary_edges", "degenerate_faces", "zero_length_edges"):
        assert mqa[k] == 0, (k, mqa[k])
    assert not mqa["unapplied_scales"] and not mqa["negative_scales"] and not mqa["dot001_names"], mqa
    assert reopen_r3["link_check"]["missing_libs"] == [], reopen_r3
    r3_sha = sha256_file(R3_OUT / "between-layers-r3.blend")
    assert r3_sha == qa_r3["native_sha256"], "Blend SHA256 mismatch against qa_r3"
    assert reopen_r3["native_sha256"] == r3_sha, "Reopen SHA256 mismatch against blend"
    assert stills_r3["native_sha256"] == r3_sha, "Stills SHA256 mismatch against blend"
    delivery_txt = (R3_DIR / "delivery.md").read_text(encoding="utf-8")
    assert r3_sha in delivery_txt, "delivery.md missing final between-layers-r3.blend SHA256"
    assert len(stills_r3["devices"]) == 14 and all(v == "OPTIX" for v in stills_r3["devices"].values()), stills_r3["devices"]
    assert len(flip_r3["views"]) == 10, flip_r3
    for cname, crep in clips_r3.items():
        mp4 = R3_OUT / crep["mp4"]
        strip = R3_OUT / crep["strip"]
        assert crep["native_sha256"] == r3_sha, (cname, crep["native_sha256"], r3_sha)
        assert mp4.exists() and mp4.stat().st_size > 100000, mp4
        assert strip.exists() and strip.stat().st_size > 10000, strip
        assert crep["frames"] == 144, crep
    assert (R3_OUT / "sheet-r3-stills.png").exists()
    assert (R3_OUT / "sheet-r3-motion.png").exists()
    assert (R3_OUT / "sheet-r3-flip.png").exists()

    # Phase 6: 0042:32 / Decision 100 Pure-Python Parcel Refuge Audit (k3 & k5)
    audit = load_json(HERE / "parcel_refuge_audit/k3_k5_refuge_audit_report.json")
    assert audit["overall_status"] == "PASS", audit
    assert audit["decision_100_audit"] == "PASS", audit
    assert audit["hold_555_refuge_prerequisite"] == "SATISFIED", audit
    assert audit["canonical_family_pair"] == ["k3", "k5"], audit
    for dkey in ("k3_traders", "k5_church_and_mosque"):
        chk = audit[dkey]["checks"]
        assert chk["exact_capacity_json_parity"] is True, (dkey, chk)
        assert chk["zero_parcel_overlaps"] is True, (dkey, chk)
        assert chk["max_retained_storeys"] == 3 and chk["plots_over_3_storeys_after_cap"] == 0, (dkey, chk)
        assert chk["surge_50k_m2_per_person_3fam"] >= 20.0, (dkey, chk)
        assert chk["schools_count"] == 5 and chk["school_surge_double_shift_capacity_pupils"] >= 7500, (dkey, chk)
        assert chk["maternity_hospital_count"] == 1 and chk["peripheral_clinics_count"] == 2, (dkey, chk)
        assert chk["dry_food_vault_volume_m3"] >= 4800.0 and chk["dry_food_capacity_t"] >= 3600.0, (dkey, chk)
        assert chk["internal_heat_extraction_mw"] >= 225.0, (dkey, chk)
        assert chk["f20_cores_count"] == 10 and chk["f20_immediate_seats"] == 25000, (dkey, chk)

    # Remaining-drums land-use & k2/k6 farm plans reconciliation
    rem_plans = REPO / "docs/planning/rock-battles/bagong-daungan-land-use/remaining-drums-plans"
    rem_sum = load_json(rem_plans / "remaining-drums-summary.json")
    assert rem_sum["overall_status"] == "PASS", rem_sum
    pop_rec = rem_sum["station_population_reconciliation"]
    assert pop_rec["nominal_0p5g_subtotal"] == 100000, pop_rec
    assert pop_rec["station_total_population"] == 150000, pop_rec
    farm_plan = load_json(rem_plans / "k2-k6-farm-plan.json")
    assert farm_plan["staggered_lighting_cohorts_h"] == [0, 8, 16], farm_plan
    assert farm_plan["continuous_lamp_load_mwe"] == 1075.0, farm_plan

    # Offline Rust Test Suite (pc-physics library + Phase 1, 2, 3 examples, --release)
    cargo = subprocess.run(
        [
            "cargo",
            "test",
            "--offline",
            "--release",
            "--manifest-path",
            str(REPO / "engine-physics/Cargo.toml"),
            "-p",
            "pc-physics",
            "--examples",
        ],
        cwd=str(REPO),
        check=True,
    )
    assert cargo.returncode == 0

    return {
        "schema_version": "bagong-master-design-basis-2026-12-17",
        "cad_schema_version": cad_manifest["schema_version"],
        "study_status": "PHASE_1_TO_6_VERIFIED_CANON_CLOSURE (Record 0042:120-123 & 143-149 adopted; 0042:32 k3/k5 parcel audit PASS; #555 hold release authorized; #617 OPEN)",
        "phase1_structural_and_mechanisms": {
            "calculix_version": fea["calculix_version"],
            "overall_status": fea["overall_status"],
            "benchmarks": {
                k: {"max_vm_mpa": v["max_vm_mpa"], "parity_err_pct": v["parity_err_pct"], "status": v["status"]}
                for k, v in fea["benchmarks"].items()
            },
            "decks_summary": {
                "g1_150_control_neg": {"vm_mpa": fea["decks"]["g1_150_control"]["max_vm_mpa"], "lambda1": fea["decks"]["g1_150_control"]["buckling_modes"][0]["load_factor"]},
                "g3_400_unstiffened": {"vm_mpa": fea["decks"]["g3_400_unstiffened"]["max_vm_mpa"], "lambda1": fea["decks"]["g3_400_unstiffened"]["buckling_modes"][0]["load_factor"]},
                "g3_400_stiffened_4rings": {"static_vm_mpa": fea["decks"]["g3_400_stiffened"]["max_vm_mpa"], "nlgeom_vm_mpa": fea["decks"]["g3_400_stiffened"]["nlgeom_max_vm_mpa"], "lambda1": fea["decks"]["g3_400_stiffened"]["buckling_modes"][0]["load_factor"]},
                "r84_hub_3d_cutouts": {"vm_mpa": fea["decks"]["r84_hub_3d_cutouts"]["max_vm_mpa"], "u_max_mm": fea["decks"]["r84_hub_3d_cutouts"]["max_u_mag_mm"]},
                "phys11_bellows_24conv": {"vm_mpa": fea["decks"]["phys11_bellows_carrier"]["max_vm_mpa"], "dyn_alt_mpa": fea["decks"]["phys11_bellows_carrier"]["dynamic_runout_alt_mpa"], "lambda1": fea["decks"]["phys11_bellows_carrier"]["buckling_modes"][0]["load_factor"]},
                "f15_outer_lock_gate_3d": {"vm_mpa": fea["decks"]["f15_outer_lock_gate_3d"]["max_vm_mpa"], "u_max_mm": fea["decks"]["f15_outer_lock_gate_3d"]["max_u_mag_mm"], "lambda1": fea["decks"]["f15_outer_lock_gate_3d"]["buckling_modes"][0]["load_factor"]},
                "f11_liner_0p1MPa": {"vm_mpa": fea["decks"]["f11_liner_0p1MPa"]["max_vm_mpa"], "u_max_mm": fea["decks"]["f11_liner_0p1MPa"]["max_u_mag_mm"]},
                "f11_liner_1MPa": {"vm_mpa": fea["decks"]["f11_liner_1MPa"]["max_vm_mpa"], "u_max_mm": fea["decks"]["f11_liner_1MPa"]["max_u_mag_mm"]},
                "f11_liner_10MPa": {"vm_mpa": fea["decks"]["f11_liner_10MPa"]["max_vm_mpa"], "u_max_mm": fea["decks"]["f11_liner_10MPa"]["max_u_mag_mm"]},
                "f11_liner_50MPa": {"vm_mpa": fea["decks"]["f11_liner_50MPa"]["max_vm_mpa"], "u_max_mm": fea["decks"]["f11_liner_50MPa"]["max_u_mag_mm"]},
                "f11_harbour_101kpa_liner": {"vm_mpa": fea["decks"]["f11_harbour_101kpa_liner"]["max_vm_mpa"], "u_max_mm": fea["decks"]["f11_harbour_101kpa_liner"]["max_u_mag_mm"]},
                "f26_sphere_skirt_nozzle": {"vm_mpa": fea["decks"]["f26_sphere_skirt_nozzle"]["max_vm_mpa"], "u_max_mm": fea["decks"]["f26_sphere_skirt_nozzle"]["max_u_mag_mm"]},
                "l625_yard_tiewall_f14": {"vm_mpa": fea["decks"]["l625_yard_tiewall_f14"]["max_vm_mpa"], "u_max_mm": fea["decks"]["l625_yard_tiewall_f14"]["max_u_mag_mm"]},
            },
            "analytical": fea["analytical"],
            "rust_solver": "engine-physics/physics/examples/bagong_closure_structural.rs",
        },
        "phase2_systems_engineering": {
            "power_thermal": {
                "installed_capacity_mwe": pth["seven_mode_manifest"]["installed_capacity_mwe"],
                "normal_demand_mwe": pth["seven_mode_manifest"]["modes"]["Normal"]["total_demand_mwe"],
                "normal_mode_limit_mwe": pth["seven_mode_manifest"]["normal_mode_limit_mwe"],
                "peak_industrial_mwe": pth["seven_mode_manifest"]["modes"]["Peak_Industrial"]["total_demand_mwe"],
                "k3_k5_shrouded_fin_mw": pth["k3_k5_annular_rejection"]["finite_t_radiative_capacity_mw"],
                "k3_k5_fin_outer_r_m": pth["k3_k5_annular_rejection"]["fin_outer_radius_m"],
                "space_radiator_f_deep_space": pth["raytraced_space_radiators"]["f_deep_space"],
                "space_radiator_total_cap_mwth": pth["raytraced_space_radiators"]["total_rejection_capacity_mwth"],
                "cryo_rock_steady_k": pth["calculix_cryo_rock_heat_transfer"]["t_rock_steady_max_k"],
                "cryo_rock_30d_f08_k": pth["calculix_cryo_rock_heat_transfer"]["t_rock_30d_f08_k"] if "t_rock_30d_f08_k" in pth["calculix_cryo_rock_heat_transfer"] else pth["calculix_cryo_rock_heat_transfer"]["t_rock_30d_f08_outage_k"],
                "cryo_rock_f08_margin_days": pth["calculix_cryo_rock_heat_transfer"]["estimated_f08_margin_days"],
                "l647_slip_ring_loss_pct": pth["l647_rotary_slip_ring"]["loss_pct"],
            },
            "eclss": {
                "population": ecl["chon_stoichiometry"]["population"],
                "max_chon_residual_kg_day": ecl["chon_stoichiometry"]["residuals_kg_day"]["max_residual"],
                "human_o2_consumed_kg_day": ecl["chon_stoichiometry"]["daily_rates_kg_day"]["human_o2_consumed"],
                "f22_water_recovery_pct": ecl["water_recovery_f22"]["recovery_efficiency_pct"],
                "f22_autonomous_makeup_days": ecl["water_recovery_f22"]["autonomous_makeup_days"],
                "f23_180d_food_remaining_t": ecl["farm_outage_f23"]["transients"]["180_day_outage"]["food_remaining_t"],
                "f23_180d_peak_co2_kpa": ecl["farm_outage_f23"]["transients"]["180_day_outage"]["peak_co2_kpa"],
                "f24_total_n2_loss_kg_day": ecl["n2_leakage_f24"]["total_n2_loss_kg_day"],
                "f24_passive_buffer_years": ecl["n2_leakage_f24"]["passive_buffer_years"],
            },
            "lock_and_maintenance": {
                "pumpdown_time_hr": lck["harbour_lock_24h_ode"]["pumpdown_time_hr"],
                "peak_compressor_power_mw": lck["harbour_lock_24h_ode"]["peak_compressor_power_mw"],
                "blowdown_mass_loss_pct": lck["harbour_lock_24h_ode"]["blowdown_mass_loss_pct"],
                "peak_pipe_mach": lck["harbour_lock_24h_ode"]["peak_pipe_mach"],
                "f31_amb_campbell_ratio_during_swap": lck["occupied_maintenance_f31"]["amb_coil_hot_swap"]["campbell_ratio_during_service_293rpm"],
                "f31_parking_seal_sf": lck["occupied_maintenance_f31"]["phys11_seal_changeout"]["parking_seal_safety_factor"],
            },
            "rust_solver": "engine-physics/physics/examples/bagong_coupled_habitat_sim.rs",
        },
        "phase3_survival_excavation_control_radiation": {
            "f20_cores_total": srv["f20_distributed_refuge_cores"]["total_cores_station"],
            "f20_worst_walk_m": srv["f20_distributed_refuge_cores"]["worst_case_walk_distance_m"],
            "f20_worst_walk_min": srv["f20_distributed_refuge_cores"]["worst_case_walk_time_min"],
            "f20_capacity_margin_ratio": srv["f20_distributed_refuge_cores"]["capacity_margin_ratio"],
            "c5_hull_puncture_1s_kpa": srv["casualty_transients_7x"]["transients"]["C5_hull_puncture_1m2_1s_ode"]["final_kpa"],
            "c6_seal_failure_1s_kpa": srv["casualty_transients_7x"]["transients"]["C6_r84_seal_failure_1s_ode"]["final_kpa"],
            "excavation_wing_loss_kpa": exc["wing_fin_overburden_closure"]["upgraded_single_bank_loss_kpa"],
            "excavation_shoulder_vm_mpa": exc["calculix_thrust_shoulder_1145mn"]["shoulder_max_vm_mpa"],
            "excavation_rock_vm_mpa": exc["calculix_thrust_shoulder_1145mn"]["anchor_rock_max_vm_mpa"],
            "excavation_u_max_mm": exc["calculix_thrust_shoulder_1145mn"]["max_displacement_mm"],
            "r82_peak_tracking_error_m": ctl["r82_flex_boom_control"]["peak_tracking_error_m"],
            "r82_peak_boom_deflection_m": ctl["r82_flex_boom_control"]["peak_boom_modal_deflection_m"],
            "f32_annual_net_surplus_usd_b": ctl["founding_300yr_bootstrap_f32"]["f32_port_economics"]["annual_net_surplus_usd_b"],
            "radiation_histories_release": rad["histories_release"],
            "radiation_drum_msv_yr": rad["drum_annual_dose_msv_yr"],
            "radiation_harbour_msv_yr": rad["harbour_occupational_dose_msv_yr"],
            "radiation_shipyard_msv_yr": rad["shipyard_occupational_dose_msv_yr"],
            "radiation_fusion_cavern_leak_msv_yr": rad["fusion_cavern_leak_msv_yr"],
        },
        "phase4_freecad_v4": {
            "master_document": bom["master_document"],
            "master_part_count": bom["master_part_count"],
            "master_total_solid_volume_m3": bom["master_total_solid_volume_m3"],
            "master_total_mass_t": bom["master_total_mass_t"],
            "spoil_utilization_pct": bom["spoil_utilization_pct"],
            "pressurized_habitat_volume_m3": bom["pressurized_habitat_volume_m3"],
            "clash_pairs_checked": clash["total_pairs_checked"],
            "clash_count": clash["clash_count"],
        },
        "phase5_blender_r3": {
            "native_file": qa_r3["native_file"],
            "native_bytes": qa_r3["native_bytes"],
            "native_sha256": qa_r3["native_sha256"],
            "k0_native_sha256_unchanged": qa_r3["k0_native_sha256_unchanged"],
            "r2_gate2_sha256_unchanged": qa_r3["r2_gate2_sha256_unchanged"],
            "proposed_objects_remaining": qa_r3["proposed_objects_remaining"],
            "total_mesh_objects": qa_r3["total_mesh_objects"],
            "total_evaluated_triangles": qa_r3["total_evaluated_triangles"],
            "unique_local_meshes_audited": qa_r3["mesh_qa_section5"]["unique_local_meshes_audited"],
            "mesh_qa_defects": 0,
            "stills_count": len(stills_r3["devices"]),
            "clips_count": len(clips_r3),
            "reopen_vs_v01_mean_abs": reopen_r3["vs_v01_tile"]["mean_abs"],
            "flip_mean_range": [
                min(v["mean_flip"] for v in flip_r3["views"].values()),
                max(v["mean_flip"] for v in flip_r3["views"].values()),
            ],
            "cold_read_motion_verdict": "PASS (Pass 3 subagent fca8164b-677f-41f4-b049-16c380768e92)",
        },
        "phase6_governance_and_parcel_audit": {
            "record_0042_decisions_adopted": ["120A", "121A", "122A", "123A", "143A", "144A", "145A", "146A", "147A", "148A", "149A"],
            "canonical_family_pair": audit["canonical_family_pair"],
            "hold_555_refuge_prerequisite": audit["hold_555_refuge_prerequisite"],
            "k3_surge_50k_m2_per_person_3fam": audit["k3_traders"]["checks"]["surge_50k_m2_per_person_3fam"],
            "k3_dry_food_vault_m3": audit["k3_traders"]["checks"]["dry_food_vault_volume_m3"],
            "k3_schools_surge_pupils": audit["k3_traders"]["checks"]["school_surge_double_shift_capacity_pupils"],
            "k5_surge_50k_m2_per_person_3fam": audit["k5_church_and_mosque"]["checks"]["surge_50k_m2_per_person_3fam"],
            "k5_dry_food_vault_m3": audit["k5_church_and_mosque"]["checks"]["dry_food_vault_volume_m3"],
            "k5_schools_surge_pupils": audit["k5_church_and_mosque"]["checks"]["school_surge_double_shift_capacity_pupils"],
            "total_f20_refuge_seats": audit["station_family_pair_summary"]["total_f20_refuge_seats_80_cores"],
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-basis", action="store_true")
    args = ap.parse_args()
    basis = verify_and_collect()
    if args.write_basis:
        (HERE / "master-design-basis.json").write_text(json.dumps(basis, indent=2) + "\n", encoding="utf-8")
    else:
        existing = load_json(HERE / "master-design-basis.json")
        assert existing == basis, "master-design-basis.json drifted from Phase 1-5 reports!"
    print(json.dumps({
        "verification": "PASS",
        "cad_parts": basis["phase4_freecad_v4"]["master_part_count"],
        "cad_clashes": basis["phase4_freecad_v4"]["clash_count"],
        "blender_tris": basis["phase5_blender_r3"]["total_evaluated_triangles"],
        "blender_mesh_qa_defects": basis["phase5_blender_r3"]["mesh_qa_defects"],
        "reopen_mean_abs": basis["phase5_blender_r3"]["reopen_vs_v01_mean_abs"],
    }))


if __name__ == "__main__":
    main()
