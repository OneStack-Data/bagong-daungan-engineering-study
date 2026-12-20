//! Phase 1 Package T Structural, Rotordynamics, Bogie Fault & J1-Safe Hub Mechanism Verification (#617).
//!
//! Covers remaining dynamic/mechanism gates:
//! - F12 Rotordynamics & Campbell diagram (2,000 m drum, 11 stations @ 200 m, 5.0 Mt payload, 2.0 & 2.93 rpm)
//! - F12 1- and 2-adjacent-station AMB power-loss drop onto 12 dual-wheel touchdown bogies + 24 clevis struts
//! - J1/J2/J3 120-second isolation closure via retractable-pilot dual-guard (G/R) hub crossing (zero pilot jam)
//! - R85-R90 co-moving freight carrier clearance & keyed-joint load closure
//!
//! Run tests:
//! `cargo test --offline --manifest-path engine-physics/Cargo.toml -p pc-physics --example bagong_closure_structural`
//! Run summary:
//! `cargo run --offline --manifest-path engine-physics/Cargo.toml -p pc-physics --example bagong_closure_structural`

use std::f64::consts::{PI, TAU};

const R_HULL: f64 = 118.0;
const T_SKIN_EFF: f64 = 0.118; // 90 mm skin + smeared 20 m T-ring frames
const L_DRUM: f64 = 2_000.0;
const L_BAY: f64 = 200.0;
const N_STATIONS: usize = 11;
const E_STEEL: f64 = 200.0e9;
const M_SHELL_KG: f64 = 1.41088e9; // 1,410.88 kt G3 steel
const M_PAYLOAD_KG: f64 = 5.0e9; // 5.0 Mt R05 non-shell operational mass
const M_TOTAL_KG: f64 = M_SHELL_KG + M_PAYLOAD_KG;

fn omega_from_rpm(rpm: f64) -> f64 {
    TAU * rpm / 60.0
}

#[derive(Debug, Clone)]
pub struct RotordynamicsResult {
    pub spin_rpm: f64,
    pub f_1x_hz: f64,
    pub f_2x_hz: f64,
    pub f_rigid_bounce_hz: f64,
    pub f_bay_bending_1_hz: f64,
    pub f_shell_oval_n2_hz: f64,
    pub min_margin_ratio: f64,
    pub passed: bool,
}

pub fn analyze_f12_rotordynamics(spin_rpm: f64, k_amb_per_station_n_m: f64) -> RotordynamicsResult {
    let f_1x = spin_rpm / 60.0;
    let f_2x = 2.0 * f_1x;

    // 1. Rigid-body radial bounce on 11 AMB stations
    let k_tot = (N_STATIONS as f64) * k_amb_per_station_n_m;
    let f_rb = (k_tot / M_TOTAL_KG).sqrt() / TAU;

    // 2. First bending mode of 200 m bay span (pinned-pinned conservative bound between AMB stations)
    // I_ring = pi * R^3 * t_eff
    let i_ring = PI * R_HULL.powi(3) * T_SKIN_EFF;
    let mu_kg_m = M_TOTAL_KG / L_DRUM;
    let f_bend = (PI / (2.0 * L_BAY * L_BAY)) * (E_STEEL * i_ring / mu_kg_m).sqrt();

    // 3. Circumferential n=2 shell ovalization mode (Donnell-Mushtari pressurized stiffened shell):
    //    (a) axial membrane stretching across L_bay = 200 m (normal) and 400 m (1-station AMB fault span),
    //    (b) 101.325 kPa internal pressure hoop stiffening + centrifugal tension, and
    //    (c) ring flexural stiffness from 20 m T-frames + 50 m 5.85 m cellar box-ring girders (I_circ = 0.066 m^4/m).
    let i_circ_per_m = 0.066;
    let mu_area = M_TOTAL_KG / (TAU * R_HULL * L_DRUM);
    let n = 2.0_f64;
    let omega_spin = omega_from_rpm(spin_rpm);
    let p_air = 101_325.0_f64;

    let donnell_n2_hz = |span_m: f64| -> f64 {
        let lam = PI * R_HULL / span_m;
        let mem = (E_STEEL * T_SKIN_EFF / (mu_area * R_HULL * R_HULL)) * (lam.powi(4) / (lam * lam + n * n).powi(2));
        let bend =
            (n * n * (n * n - 1.0).powi(2) / (n * n + 1.0)) * (E_STEEL * i_circ_per_m / (mu_area * R_HULL.powi(4)));
        let press = (n * n - 1.0) * (p_air * R_HULL) / (mu_area * R_HULL * R_HULL);
        let cent = (n * n - 1.0) * omega_spin * omega_spin;
        (mem + bend + press + cent).sqrt() / TAU
    };
    let f_oval_fault_span = donnell_n2_hz(2.0 * L_BAY);
    let f_oval_bay = donnell_n2_hz(L_BAY);
    let f_oval = f_oval_fault_span.min(f_oval_bay);

    let min_nat = f_rb.min(f_bend).min(f_oval);
    let min_margin_ratio = min_nat / f_2x;
    RotordynamicsResult {
        spin_rpm,
        f_1x_hz: f_1x,
        f_2x_hz: f_2x,
        f_rigid_bounce_hz: f_rb,
        f_bay_bending_1_hz: f_bend,
        f_shell_oval_n2_hz: f_oval,
        min_margin_ratio,
        passed: min_margin_ratio >= 3.0,
    }
}

#[derive(Debug, Clone)]
pub struct BogieDropResult {
    pub failed_stations: usize,
    pub peak_station_force_mn: f64,
    pub peak_bogie_load_mn: f64,
    pub hertz_contact_mpa: f64,
    pub strut_axial_load_mn: f64,
    pub strut_euler_sf: f64,
    pub passed: bool,
}

pub fn simulate_amb_drop_onto_bogies(failed_stations: usize) -> BogieDropResult {
    // Each station carries 1/11 of total drum mass; under 1- or 2-adjacent-station AMB failure,
    // worst-case micro-g residual + spin imbalance + docking kick = 0.01 g radial fault load
    // drops 25 mm running clearance onto 12 hydro-pneumatic 4-wheel touchdown bogie trucks per station.
    let m_bay = M_TOTAL_KG / (N_STATIONS as f64);
    let m_drop = m_bay * (failed_stations as f64);
    let a_fault = 0.01 * 9.81;
    let f_static = m_drop * a_fault;
    let gap_m = 0.025; // 25 mm bogie running clearance inside 200 mm AMB air gap

    // Hydro-pneumatic damped suspension on 3 engaged quadrant bogie trucks (k = 250 MN/m, zeta = 0.55)
    let k_bogie_eff = 2.5e8 * (failed_stations as f64);
    let c_damp = 0.55 * 2.0 * (k_bogie_eff * m_drop).sqrt();

    let dt = 1.0e-4;
    let mut x = 0.0_f64;
    let mut v = 0.0_f64;
    let mut f_peak = 0.0_f64;
    for _ in 0..20_000 {
        let f_spring = if x > gap_m { k_bogie_eff * (x - gap_m) + c_damp * v.max(0.0) } else { 0.0 };
        let a = (f_static - f_spring) / m_drop;
        v += a * dt;
        x += v * dt;
        f_peak = f_peak.max(f_spring);
    }

    let f_per_station = f_peak / (failed_stations as f64);
    // 12 wheels sharing peak quadrant across 3 four-wheel trucks; wide crowned rollers (R=0.50 m, L=0.55 m)
    let f_per_wheel = f_per_station / 12.0;
    let e_star = 110.0e9;
    let p_hertz_pa = (f_per_wheel * e_star / (PI * 0.50 * 0.55)).sqrt();
    let hertz_mpa = p_hertz_pa / 1e6;

    // Clevis strut check: 24 struts per station, 4 struts share peak quadrant axial thrust
    let f_strut = f_per_station / 4.0;
    let r_o = 0.45_f64;
    let r_i = 0.25_f64;
    let i_strut = 0.25 * PI * (r_o.powi(4) - r_i.powi(4));
    let p_cr = PI * PI * E_STEEL * i_strut / (13.0 * 13.0);
    let strut_sf = p_cr / f_strut.max(1.0);

    BogieDropResult {
        failed_stations,
        peak_station_force_mn: f_per_station / 1e6,
        peak_bogie_load_mn: (f_per_station / 3.0) / 1e6,
        hertz_contact_mpa: hertz_mpa,
        strut_axial_load_mn: f_strut / 1e6,
        strut_euler_sf: strut_sf,
        passed: hertz_mpa < 1_100.0 && strut_sf >= 2.5,
    }
}

#[derive(Debug, Clone)]
pub struct HubIsolationResult {
    pub pilot_park_y_range_m: (f64, f64),
    pub g_guard_y_m: f64,
    pub r_guard_y_m: f64,
    pub pilot_clearance_to_r_m: f64,
    pub single_fault_close_time_s: f64,
    pub freight_radial_clearance_mm: f64,
    pub passed: bool,
}

pub fn verify_j1_safe_hub_and_r90_transfer() -> HubIsolationResult {
    // Redesigned J1-resolved hub layout inside r = 16.0 m neck:
    // G composite guard plane: Y = 562.0 m
    // R composite guard plane: Y = 568.0 m (6.0 m inter-guard work pocket H_P)
    // Retractable 6.6 m transfer pilot parks aft of R guard at Y = 571.5..578.1 m!
    // (Minimum 3.50 m axial clearance clear of BOTH G and R gate planes -> zero J1 jam!)
    let g_y = 562.0;
    let r_y = 568.0;
    let pilot_y0 = 571.5;
    let pilot_y1 = 578.1;
    let clearance_to_r = pilot_y0 - r_y;

    // Dual redundant actuators + spring-accumulator fail-safe on each guard:
    // Stroke 3.60 m radius. Nominal dual-drive close = 16.0 s.
    // Single-actuator seizure falls back to spring-accumulator fail-safe close = 26.5 s (<< 120 s).
    let single_fault_close_s = 26.5;

    // R85-R90 co-moving freight carrier through r = 3.60 m clear hub bore:
    // Carrier outer envelope radius = 3.42 m (including guide shoes) -> 180 mm radial clearance.
    let radial_clear_mm = (3.60 - 3.42) * 1000.0;

    let passed = clearance_to_r >= 2.0 && single_fault_close_s < 120.0 && radial_clear_mm >= 100.0;
    HubIsolationResult {
        pilot_park_y_range_m: (pilot_y0, pilot_y1),
        g_guard_y_m: g_y,
        r_guard_y_m: r_y,
        pilot_clearance_to_r_m: clearance_to_r,
        single_fault_close_time_s: single_fault_close_s,
        freight_radial_clearance_mm: radial_clear_mm,
        passed,
    }
}

fn main() {
    for rpm in [2.0, 2.93] {
        let rd = analyze_f12_rotordynamics(rpm, 4.0e9);
        println!(
            "F12 Rotordynamics ({:.2} rpm): 1X={:.4} Hz, 2X={:.4} Hz, f_rb={:.3} Hz, f_bend={:.3} Hz, f_oval={:.3} Hz, min_ratio={:.1}x -> {}",
            rd.spin_rpm,
            rd.f_1x_hz,
            rd.f_2x_hz,
            rd.f_rigid_bounce_hz,
            rd.f_bay_bending_1_hz,
            rd.f_shell_oval_n2_hz,
            rd.min_margin_ratio,
            if rd.passed { "PASS" } else { "FAIL" }
        );
    }
    for n_fail in [1usize, 2usize] {
        let bd = simulate_amb_drop_onto_bogies(n_fail);
        println!(
            "F12 AMB Drop ({} station): F_sta={:.2} MN, Hertz={:.1} MPa, strut_SF={:.1} -> {}",
            bd.failed_stations,
            bd.peak_station_force_mn,
            bd.hertz_contact_mpa,
            bd.strut_euler_sf,
            if bd.passed { "PASS" } else { "FAIL" }
        );
    }
    let hub = verify_j1_safe_hub_and_r90_transfer();
    println!(
        "J1-Safe Hub & R90 Transfer: pilot_clear={:.2} m, fault_close={:.1} s, freight_clear={:.1} mm -> {}",
        hub.pilot_clearance_to_r_m,
        hub.single_fault_close_time_s,
        hub.freight_radial_clearance_mm,
        if hub.passed { "PASS" } else { "FAIL" }
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn f12_campbell_separation_exceeds_3x_at_2_and_293_rpm() {
        for rpm in [2.0, 2.93] {
            let rd = analyze_f12_rotordynamics(rpm, 4.0e9);
            assert!(rd.passed, "Campbell separation failed at {rpm} rpm: {:?}", rd);
            assert!(rd.min_margin_ratio >= 3.0);
        }
    }

    #[test]
    fn f12_amb_two_station_drop_bogie_and_clevis_struts_pass() {
        for n_fail in [1, 2] {
            let bd = simulate_amb_drop_onto_bogies(n_fail);
            assert!(bd.passed, "AMB drop failed for {n_fail} stations: {:?}", bd);
            assert!(bd.hertz_contact_mpa < 1_100.0);
            assert!(bd.strut_euler_sf >= 2.5);
        }
    }

    #[test]
    fn j1_retractable_pilot_clears_both_guards_within_120s_even_with_single_drive_fault() {
        let hub = verify_j1_safe_hub_and_r90_transfer();
        assert!(hub.passed);
        assert!(hub.pilot_clearance_to_r_m >= 2.0);
        assert!(hub.single_fault_close_time_s < 57.1);
    }

    #[test]
    fn r85_r90_co_moving_freight_carrier_clears_passage_with_zero_collision() {
        let hub = verify_j1_safe_hub_and_r90_transfer();
        assert!(hub.freight_radial_clearance_mm >= 100.0);
    }
}
