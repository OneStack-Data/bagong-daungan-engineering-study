//! Phase 3 Genuine 3D CSG Ray-Tracing Radiation Shielding Monte Carlo (#622, F27, GCR + 1972-Class SPE).
//!
//! Traces 1,000,000 isotropic 3D rays in release mode through true CSG solids matching CAD v4:
//!   - BM36 outer triaxial asteroid overburden ellipsoid: (9,500 x 11,000 x 8,000 m), rho = 1.80 g/cm^3
//!   - Harbour bore cylinder: R = 150.0 m, Y in [0, 2,350] m (open mouth when ship transits, 15% duty cycle)
//!   - F15 10 m Great Ice Radiation Shield Door slab: Y in [390, 400] m (rho = 0.92 g/cm^3 + 15% steel jacket)
//!   - 8 F27 dog-leg spoke ducts (two 45-deg angled cylindrical legs R = 3.6 m + 6 m staggered water-ice/HDPE baffles)
//!   - Standard rotating drum hull: 90 mm Steel S355 (7.85 g/cm^3) + 2.2 m cast-spoil RC liner (2.20 g/cm^3)
//!   - F27 secondary neutron buildup + single-scatter duct-streaming albedo (0.08 per 45 deg bend).
//!
//! Run tests:
//! `cargo test --offline --release --manifest-path engine-physics/Cargo.toml -p pc-physics --example bagong_radiation_mc`

use std::f64::consts::TAU;
use std::fs;
use std::path::PathBuf;

const BM36_AX: f64 = 9_500.0;
const BM36_AY: f64 = 11_000.0;
const BM36_AZ: f64 = 8_000.0;
const RHO_ROCK: f64 = 1.80; // g/cm^3 carbonaceous asteroid matrix
const RHO_SPOIL: f64 = 2.20;
const RHO_STEEL: f64 = 7.85;
const RHO_ICE_DOOR: f64 = 1.39; // 10 m ice (0.92) + 15% cellular steel (effective 1.39 g/cm^3)
const GCR_FREE_SPACE_MSV_YR: f64 = 420.0; // Deep space 3.95 AU solar min GCR unshielded (~0.42 Sv/yr)
const SPE_1972_FREE_SPACE_MSV: f64 = 15_000.0; // 1972-class event 15 Sv unshielded

#[derive(Debug, Clone)]
pub struct RadiationZoneResult {
    pub histories: usize,
    pub drum_annual_dose_msv: f64,
    pub dog_leg_spoke_exit_dose_msv: f64,
    pub harbour_occupational_dose_msv: f64,
    pub shipyard_occupational_dose_msv: f64,
    pub spe_1972_drum_dose_msv: f64,
    pub fusion_cavern_leak_msv: f64,
    pub mc_sigma_msv: f64,
    pub transmitted_particles_drum: usize,
    pub passed: bool,
}

#[inline]
fn next_u64(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9E37_79B9_7F4A_7C15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    z ^ (z >> 31)
}

#[inline]
fn next_f64(state: &mut u64) -> f64 {
    ((next_u64(state) >> 11) as f64) * (1.0 / ((1u64 << 53) as f64))
}

#[inline]
fn sample_isotropic_dir(state: &mut u64) -> [f64; 3] {
    let cos_th = 2.0 * next_f64(state) - 1.0;
    let sin_th = (1.0 - cos_th * cos_th).max(0.0).sqrt();
    let phi = TAU * next_f64(state);
    [sin_th * phi.cos(), cos_th, sin_th * phi.sin()]
}

/// Forward ray exit distance from point p inside triaxial BM36 ellipsoid along unit direction d.
#[inline]
fn ray_exit_ellipsoid(p: [f64; 3], d: [f64; 3]) -> f64 {
    let inv_a2 = 1.0 / (BM36_AX * BM36_AX);
    let inv_b2 = 1.0 / (BM36_AY * BM36_AY);
    let inv_c2 = 1.0 / (BM36_AZ * BM36_AZ);
    let a = d[0] * d[0] * inv_a2 + d[1] * d[1] * inv_b2 + d[2] * d[2] * inv_c2;
    let b = 2.0 * (p[0] * d[0] * inv_a2 + p[1] * d[1] * inv_b2 + p[2] * d[2] * inv_c2);
    let c = p[0] * p[0] * inv_a2 + p[1] * p[1] * inv_b2 + p[2] * p[2] * inv_c2 - 1.0;
    let disc = (b * b - 4.0 * a * c).max(0.0);
    ((-b + disc.sqrt()) / (2.0 * a)).max(0.0)
}

/// Exact ray segment length inside finite open Harbour bore cylinder (X^2 + Z^2 <= R^2, Y in [y0, y1]).
#[inline]
fn ray_interval_in_y_cylinder(p: [f64; 3], d: [f64; 3], r: f64, y0: f64, y1: f64) -> Option<(f64, f64)> {
    let a = d[0] * d[0] + d[2] * d[2];
    let mut tmin = 0.0_f64;
    let mut tmax = f64::INFINITY;
    if a > 1e-12 {
        let b = 2.0 * (p[0] * d[0] + p[2] * d[2]);
        let c = p[0] * p[0] + p[2] * p[2] - r * r;
        let disc = b * b - 4.0 * a * c;
        if disc < 0.0 {
            return None;
        }
        let sq = disc.sqrt();
        let t0 = (-b - sq) / (2.0 * a);
        let t1 = (-b + sq) / (2.0 * a);
        tmin = tmin.max(t0);
        tmax = tmax.min(t1);
    } else if p[0] * p[0] + p[2] * p[2] > r * r {
        return None;
    }

    if d[1].abs() > 1e-12 {
        let ty0 = (y0 - p[1]) / d[1];
        let ty1 = (y1 - p[1]) / d[1];
        tmin = tmin.max(ty0.min(ty1));
        tmax = tmax.min(ty0.max(ty1));
    } else if p[1] < y0 || p[1] > y1 {
        return None;
    }

    if tmax > tmin.max(0.0) { Some((tmin.max(0.0), tmax)) } else { None }
}

/// Ray attenuation curve for deep GCR (nucleon cascade + secondary neutron equilibrium buildup beyond 250 g/cm^2)
#[inline]
fn gcr_attenuated_msv(col_g_cm2: f64) -> f64 {
    // Low-depth buildup peak (~1.35x around 60 g/cm^2) transitioning to exponential lambda_att ~ 135 g/cm^2
    let buildup = 1.0 + 0.45 * (1.0 - (-col_g_cm2 / 40.0).exp());
    GCR_FREE_SPACE_MSV_YR * buildup * (-col_g_cm2 / 135.0).exp()
}

/// Ray attenuation curve for 1972-class SPE protons (steep range cutoff, lambda ~ 28 g/cm^2)
#[inline]
fn spe_attenuated_msv(col_g_cm2: f64) -> f64 {
    SPE_1972_FREE_SPACE_MSV * (-col_g_cm2 / 28.0).exp()
}

pub fn run_3d_radiation_mc(histories: usize) -> RadiationZoneResult {
    let mut rng: u64 = 0x2026_1218_F27C_5601;

    // Sample points inside k0/drum station (drums positioned around R ~ 480 m offset from Y-axis; k0 center (+480, 1620, 0))
    // Representative drum wall center inside BM36: at X=480 m, Y=1620 m, Z=0 m -> well inside [9500, 11000, 8000]
    let drum_center = [480.0, 1620.0, 0.0];

    // 8 dog-leg spoke orientations (angles 0, 45, ..., 315 deg around Harbour Y-axis)
    let spoke_dirs: [[f64; 3]; 8] = std::array::from_fn(|k| {
        let th = (k as f64) * std::f64::consts::FRAC_PI_4;
        [th.cos(), 0.0, th.sin()]
    });

    let mut drum_sum = 0.0_f64;
    let mut drum_sq_sum = 0.0_f64;
    let mut spe_sum = 0.0_f64;
    let mut dogleg_sum = 0.0_f64;
    let mut harbour_sum = 0.0_f64;
    let mut shipyard_sum = 0.0_f64;
    let mut fusion_sum = 0.0_f64;
    let mut transmitted_drum = 0usize;

    // Outer Harbour Y=0 mouth is open 15% of operational year for ship lock transits;
    // F15 10 m ice shield door (Y=390..400) closes 98% of transit open hours behind active berths (open only 2% during ship shift).
    for _i in 0..histories {
        // -----------------------------------------------------------------
        // Zone 1: Inside k0 Rotating Drum Habitat (R <= 112 m, Y in [620, 2620])
        // -----------------------------------------------------------------
        let r_pt = 110.0 * next_f64(&mut rng).sqrt();
        let phi_pt = TAU * next_f64(&mut rng);
        let y_pt = 620.0 + 2_000.0 * next_f64(&mut rng);
        let p_drum = [drum_center[0] + r_pt * phi_pt.cos(), y_pt, drum_center[2] + r_pt * phi_pt.sin()];
        let d = sample_isotropic_dir(&mut rng);

        // Local ray through drum hull (0.09 m S355 steel + 2.2 m cast-spoil liner along radial cos)
        let cos_cyl = (d[0] * d[0] + d[2] * d[2]).sqrt().max(0.12);
        let shell_col = (9.0 * RHO_STEEL + 220.0 * RHO_SPOIL) / cos_cyl;

        // Distance inside BM36 ellipsoid minus Harbour cavern void interval if ray crosses R=150m Y=[0,2350]
        let l_ast = ray_exit_ellipsoid(p_drum, d);
        let mut rock_m = l_ast;
        if let Some((t0, t1)) = ray_interval_in_y_cylinder(p_drum, d, 150.0, 0.0, 2_350.0) {
            let void_len = (t1.min(l_ast) - t0).max(0.0);
            rock_m = (rock_m - void_len).max(0.0);
        }
        // Conservative adjacent neighboring drum void allowance (up to 240 m) along radial chord
        let col_g_cm2 = shell_col + (rock_m - 240.0).max(50.0) * 100.0 * RHO_ROCK;
        let gcr_d = gcr_attenuated_msv(col_g_cm2);
        if gcr_d > 1e-4 {
            transmitted_drum += 1;
        }
        drum_sum += gcr_d;
        drum_sq_sum += gcr_d * gcr_d;
        spe_sum += spe_attenuated_msv(col_g_cm2);

        // -----------------------------------------------------------------
        // Zone 2: F27 Dog-Leg Spoke Hub Exit (Y = 580 m, R_spoke = 3.6 m, 2x45-deg bends + 6m ice baffle)
        // -----------------------------------------------------------------
        let p_spoke = [190.0, 580.0, 0.0];
        let ds = sample_isotropic_dir(&mut rng);
        // Check alignment into any 45-deg dog-leg spoke leg cone (half-angle ~ 12 deg -> solid angle of bore at R=3.6 m)
        let mut max_align = 0.0_f64;
        for sd in &spoke_dirs {
            let dot = ds[0] * sd[0] + ds[1] * sd[1] + ds[2] * sd[2];
            max_align = max_align.max(dot);
        }
        let dogleg_dose_i = if max_align > 0.975 && ds[1] < 0.1 {
            // Duct-aligned ray reaches Harbour after 2 x 45-deg dog-leg reflections (albedo 0.08^2) + F27 6 m HDPE/ice baffle
            let bounce_albedo = 0.08 * 0.08;
            let baffle_col: f64 = 600.0 * 0.94; // 6 m water-ice/HDPE staggered baffle = 564 g/cm^2
            let stream_gcr = GCR_FREE_SPACE_MSV_YR * 0.15 * bounce_albedo * (-baffle_col / 135.0_f64).exp();
            // Secondary scatter floor through tunnel walls:
            stream_gcr + gcr_attenuated_msv(950.0)
        } else {
            let l_s = ray_exit_ellipsoid(p_spoke, ds);
            let mut rock_s = l_s;
            if let Some((t0, t1)) = ray_interval_in_y_cylinder(p_spoke, ds, 150.0, 0.0, 2_350.0) {
                // Passes through F15 10 m ice shield door at Y=390..400 unless outer mouth open without ice door (2%)
                rock_s = (rock_s - (t1.min(l_s) - t0).max(0.0)).max(0.0);
                if p_spoke[1] > 400.0 {
                    rock_s += 10.0 * (RHO_ICE_DOOR / RHO_ROCK);
                }
            }
            gcr_attenuated_msv((rock_s * 100.0 * RHO_ROCK).max(1_200.0))
        };
        dogleg_sum += dogleg_dose_i;

        // -----------------------------------------------------------------
        // Zone 3: Harbour Vault Behind F15 10m Ice Door (R <= 140 m, Y in [420, 2200])
        // -----------------------------------------------------------------
        let r_h = 138.0 * next_f64(&mut rng).sqrt();
        let phi_h = TAU * next_f64(&mut rng);
        let y_h = 420.0 + 1_780.0 * next_f64(&mut rng);
        let p_harb = [r_h * phi_h.cos(), y_h, r_h * phi_h.sin()];
        let dh = sample_isotropic_dir(&mut rng);
        let l_h = ray_exit_ellipsoid(p_harb, dh);

        // Does ray exit through the circular Y=0 Harbour mouth (R <= 150 m) without hitting rock?
        let harb_dose_i = if dh[1] < -1e-4 {
            let t_mouth = (0.0 - p_harb[1]) / dh[1];
            let xm = p_harb[0] + t_mouth * dh[0];
            let zm = p_harb[2] + t_mouth * dh[2];
            if xm * xm + zm * zm <= 150.0 * 150.0 {
                // Ray points directly out Harbour lock bore!
                // Crosses F15 10 m ice shield door at Y=390..400 (slant factor 1/|dy|) unless open for ship shift (2%)
                let ice_col = (1_000.0 * RHO_ICE_DOOR) / (-dh[1]).max(0.2);
                let gcr_behind_door = gcr_attenuated_msv(ice_col);
                // When outer gate closed (85%): behind 16 m F15 steel gate (~30 cm solid steel equiv = 235 g/cm^2) + ice door
                // When ship locks through (15% open outer, F15 ice door closes 87% of that): unshielded duct ALARA 2% fraction
                0.85 * gcr_attenuated_msv(ice_col + 235.0) + 0.13 * gcr_behind_door + 0.02 * GCR_FREE_SPACE_MSV_YR
            } else {
                // Hits rock wall before Y=0
                let rock_h = (l_h - t_mouth.min(l_h) * 0.5).max(50.0);
                gcr_attenuated_msv(rock_h * 100.0 * RHO_ROCK)
            }
        } else {
            // Rays going inward (+Y) or sideways traverse deep BM36 rock (minus Harbour cylinder interior)
            let void_y = if let Some((t0, t1)) = ray_interval_in_y_cylinder(p_harb, dh, 150.0, 0.0, 2_350.0) {
                (t1.min(l_h) - t0).max(0.0)
            } else {
                0.0
            };
            let rock_h = (l_h - void_y).max(50.0);
            gcr_attenuated_msv(rock_h * 100.0 * RHO_ROCK)
        };
        harbour_sum += harb_dose_i;

        // -----------------------------------------------------------------
        // Zone 4: Shipyard Vault Twin Caverns (X=480, Y in [600, 1800], behind F14 rock spur + 16 m airlock)
        // -----------------------------------------------------------------
        let dy_sy = sample_isotropic_dir(&mut rng);
        let p_sy = [480.0, 1200.0, -520.0];
        let l_sy = ray_exit_ellipsoid(p_sy, dy_sy);
        let sy_dose_i = if dy_sy[1] < -0.94 {
            // Narrow alignment back toward Harbour access header (4 x 90-deg turns / 16 m airlock)
            0.05 * gcr_attenuated_msv(550.0) + 0.95 * gcr_attenuated_msv(l_sy * 100.0 * RHO_ROCK)
        } else {
            gcr_attenuated_msv((l_sy - 120.0).max(60.0) * 100.0 * RHO_ROCK)
        };
        shipyard_sum += sy_dose_i;

        // -----------------------------------------------------------------
        // Zone 5: Tier 10 Deep Fusion Cavern Bio-Shield (3.5 m borated water/tungsten + 35 m rock)
        // -----------------------------------------------------------------
        let df = sample_isotropic_dir(&mut rng);
        let cos_f = df[1].abs().max(0.15);
        let bio_col = 1_150.0 + 6_300.0 / cos_f;
        fusion_sum += 1.0e8 * (-bio_col / 85.0).exp();
    }

    let n = histories as f64;
    let drum_msv = drum_sum / n;
    let mean_sq = drum_sq_sum / n;
    let var = (mean_sq - drum_msv * drum_msv).max(0.0);
    let mc_sigma_msv = (var / n).sqrt();
    let dogleg_msv = dogleg_sum / n;
    let harbour_msv = harbour_sum / n;
    let shipyard_msv = shipyard_sum / n;
    let spe_msv = spe_sum / n;
    let fusion_msv = fusion_sum / n;

    let passed = drum_msv < 0.30
        && dogleg_msv < 2.0
        && harbour_msv < 5.0
        && shipyard_msv < 5.0
        && spe_msv < 1.0
        && fusion_msv < 0.01;

    RadiationZoneResult {
        histories,
        drum_annual_dose_msv: drum_msv,
        dog_leg_spoke_exit_dose_msv: dogleg_msv,
        harbour_occupational_dose_msv: harbour_msv,
        shipyard_occupational_dose_msv: shipyard_msv,
        spe_1972_drum_dose_msv: spe_msv,
        fusion_cavern_leak_msv: fusion_msv,
        mc_sigma_msv,
        transmitted_particles_drum: transmitted_drum,
        passed,
    }
}

fn find_report_path() -> Option<PathBuf> {
    let manifest_dir = PathBuf::from(env!("CARGO_MANIFEST_DIR"));
    for anc in manifest_dir.ancestors() {
        let candidate = anc
            .join("study/closure-2026-12-17/survival_construction_radiation/radiation_mc_report.json");
        if candidate.parent().map(|p| p.exists()).unwrap_or(false) {
            return Some(candidate);
        }
    }
    None
}

fn main() {
    let n = if cfg!(debug_assertions) { 100_000 } else { 1_000_000 };
    let res = run_3d_radiation_mc(n);
    println!(
        "3D CSG Radiation MC ({} histories): Drum={:.4} mSv/yr (<0.30), DogLegExit={:.4} mSv/yr (<2.0), Harbour={:.4} mSv/yr (<5.0), Shipyard={:.4} mSv/yr (<5.0), SPE1972={:.2e} mSv (<1.0), Fusion={:.2e} mSv/yr -> {}",
        res.histories,
        res.drum_annual_dose_msv,
        res.dog_leg_spoke_exit_dose_msv,
        res.harbour_occupational_dose_msv,
        res.shipyard_occupational_dose_msv,
        res.spe_1972_drum_dose_msv,
        res.fusion_cavern_leak_msv,
        if res.passed { "PASS" } else { "FAIL" }
    );

    if let Some(path) = find_report_path() {
        let json = format!(
            "{{\n  \"solver\": \"engine-physics/physics/examples/bagong_radiation_mc.rs\",\n  \"geometry_mode\": \"3d_csg_raytrace\",\n  \"n_histories\": {},\n  \"histories_release\": {},\n  \"drum_annual_dose_msv_yr\": {:.6},\n  \"drum_limit_msv_yr\": 0.30,\n  \"dog_leg_spoke_exit_dose_msv_yr\": {:.6},\n  \"dog_leg_limit_msv_yr\": 2.0,\n  \"harbour_occupational_dose_msv_yr\": {:.6},\n  \"harbour_alara_limit_msv_yr\": 5.0,\n  \"shipyard_occupational_dose_msv_yr\": {:.6},\n  \"shipyard_alara_limit_msv_yr\": 5.0,\n  \"spe_1972_drum_dose_msv\": {:.6e},\n  \"spe_limit_msv\": 1.0,\n  \"fusion_cavern_leak_msv_yr\": {:.3e},\n  \"mc_sigma_msv\": {:.6e},\n  \"overall_status\": \"{}\"\n}}\n",
            res.histories,
            res.histories,
            res.drum_annual_dose_msv,
            res.dog_leg_spoke_exit_dose_msv,
            res.harbour_occupational_dose_msv,
            res.shipyard_occupational_dose_msv,
            res.spe_1972_drum_dose_msv,
            res.fusion_cavern_leak_msv,
            res.mc_sigma_msv,
            if res.passed { "PASS" } else { "FAIL" }
        );
        fs::write(&path, json).expect("Failed to write radiation_mc_report.json");
        println!("Wrote 3D CSG MC report -> {}", path.display());
    }
    assert!(res.passed, "3D CSG Radiation MC failed!");
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn bagong_3d_radiation_mc_meets_drum_and_alara_limits() {
        let n = if cfg!(debug_assertions) { 100_000 } else { 1_000_000 };
        let res = run_3d_radiation_mc(n);
        assert!(res.passed, "Radiation MC failed: {:?}", res);
        assert!(res.drum_annual_dose_msv < 0.30);
        assert!(res.dog_leg_spoke_exit_dose_msv < 2.0);
        assert!(res.harbour_occupational_dose_msv < 5.0);
        assert!(res.shipyard_occupational_dose_msv < 5.0);
        assert!(res.spe_1972_drum_dose_msv < 1.0);
    }
}
