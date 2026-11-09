"""
Forensic Verification & Null-Model Control Suite for the 2026-11-09 Reservoir Audit Amendment
=============================================================================================
Verifies and outputs machine-checkable JSON metrics for:
1. Priority 1 & 2: Exact reproduction and First-Law energy balance closure of
   `lake-memory/experiments/modal_physical_energy_reservoir.py` across Local CPU (32-ch cosine drive)
   and Modal Tesla T4 (64-ch sine drive), isolating:
     - Bug A: Unmasked `drive_t` vs. aperture-masked `f_aperture_drive = drive_t * (0.1 + 0.9 * mask)`
     - Bug B: Right-endpoint quadrature `v_{n+1}` with lagged force `F_{n-1}` vs. exact discrete
       Velocity-Verlet midpoint work-energy identity.
2. Priority 3: Code-level audit & null-model controls for:
     - `surviving_coherent_modes_out_of_729 = 240` (`x.round().clamp(-1, 1)` on RMS=2.35 vectors)
     - `cutoff_idx = 1228` (1536-D) and `cutoff_idx = 204` (256-D) (`int(0.8 * N)` top-20% split)
     - `lyapunov_energy` (3-oscillator Kuramoto potential on `chair_7[0, :3]`) and `dominant_key729 = 364/378`
3. Priority 4: Readout / constant-token collapse across `SwarmBridgedModel`, `TPH_1667`,
   `Stitched 729`, `tph_probe_report.json`, and `arc3_trainer_report.json`.
"""

import hashlib
import json
import math
from pathlib import Path
from typing import Dict, Any

import numpy as np

REPO_ROOT = Path(r"C:\Users\walla\source\repos")
EXP_ROOT = REPO_ROOT / "experiment" / "recurrent-d3-gatea1"
LAKE_SCRIPT = REPO_ROOT / "lake-memory" / "experiments" / "modal_physical_energy_reservoir.py"
OUT_JSON = EXP_ROOT / "research" / "reservoir_energy_and_null_controls_results.json"


def norm_cdf(x: float, scale: float = 1.0) -> float:
    return 0.5 * (1.0 + math.erf(x / (scale * math.sqrt(2.0))))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def audit_physical_energy_reservoir(mode: str, n_steps: int = 100) -> Dict[str, Any]:
    """
    Runs the exact `PhysicalReservoirGPU` trajectory in both float32 (matching the PyTorch script)
    and float64, decomposing the exact energy balance across:
      1. Naive script output (`drive_t` unmasked, endpoint `v_{n+1}`)
      2. Aperture-masked endpoint quadrature (`f_aperture_drive`, endpoint `v_{n+1}`)
      3. Exact discrete Velocity-Verlet midpoint work-energy closure
    """
    n_modes = 729
    period = 33
    mass = 1.0
    gamma = 0.25
    dt = 0.05
    k_eff = 0.00158915
    omega_0 = math.sqrt(k_eff / mass)

    active_indices = [i * period - 1 for i in range(1, (n_modes // period) + 1)]
    mask = np.zeros(n_modes, dtype=np.float64)
    mask[active_indices] = 1.0
    aperture_gain = 0.1 + 0.9 * mask

    # Float32 replica matching PyTorch tensor operations
    q_f32 = np.zeros(n_modes, dtype=np.float32)
    p_f32 = np.zeros(n_modes, dtype=np.float32)
    F_f32 = np.zeros(n_modes, dtype=np.float32)
    mask_f32 = np.zeros(n_modes, dtype=np.float32)
    mask_f32[active_indices] = np.float32(1.0)
    ap_gain_f32 = np.float32(0.1) + np.float32(0.9) * mask_f32

    cum_work_naive_f32 = 0.0
    cum_diss_naive_f32 = 0.0
    cum_work_masked_endpoint_f32 = 0.0

    # Float64 exact Verlet energy tracking
    q = np.zeros(n_modes, dtype=np.float64)
    p = np.zeros(n_modes, dtype=np.float64)
    F_prev = np.zeros(n_modes, dtype=np.float64)
    F_rest_prev = np.zeros(n_modes, dtype=np.float64)
    F_diss_prev = np.zeros(n_modes, dtype=np.float64)
    F_drive_prev = np.zeros(n_modes, dtype=np.float64)

    W_in_exact = 0.0
    Q_diss_exact = 0.0
    dE_symp_exact = 0.0

    for step in range(n_steps):
        t_sim = step * 0.05
        if mode == "local_cpu_32ch_cos":
            drive_list = [math.cos(t_sim * 2.1 + i * 0.2) * 1.5 for i in range(32)]
        elif mode == "modal_t4_64ch_sin":
            drive_list = [math.sin(t_sim * 1.5 + i * 0.1) * 2.0 for i in range(64)]
        else:
            raise ValueError(f"Unknown mode: {mode}")

        # --- Float32 replica ---
        drive_t32 = np.zeros(n_modes, dtype=np.float32)
        drive_t32[:len(drive_list)] = np.array(drive_list, dtype=np.float32)

        p_half32 = p_f32 + np.float32(0.5) * F_f32 * np.float32(dt)
        q_f32 = q_f32 + (p_half32 / np.float32(mass)) * np.float32(dt)
        v_half32 = p_half32 / np.float32(mass)
        f_rest32 = -np.float32(k_eff) * q_f32
        f_diss32 = -np.float32(gamma) * v_half32
        f_ap_drive32 = drive_t32 * ap_gain_f32
        F_f32 = f_rest32 + f_diss32 + f_ap_drive32
        p_f32 = p_half32 + np.float32(0.5) * F_f32 * np.float32(dt)

        v32 = p_f32 / np.float32(mass)
        t_kin32 = float(0.5 * mass * float(np.sum(v32 ** 2, dtype=np.float32)))
        v_pot32 = float(0.5 * k_eff * float(np.sum(q_f32 ** 2, dtype=np.float32)))
        e_tot32 = t_kin32 + v_pot32

        p_in_naive32 = float(np.sum(drive_t32 * v32, dtype=np.float32))
        p_in_masked32 = float(np.sum(f_ap_drive32 * v32, dtype=np.float32))
        p_diss32 = float(gamma * float(np.sum(v32 ** 2, dtype=np.float32)))

        cum_work_naive_f32 += p_in_naive32 * dt
        cum_work_masked_endpoint_f32 += p_in_masked32 * dt
        cum_diss_naive_f32 += p_diss32 * dt

        # --- Float64 exact symplectic Verlet decomposition ---
        drive_u = np.zeros(n_modes, dtype=np.float64)
        drive_u[:len(drive_list)] = np.array(drive_list, dtype=np.float64)

        p_prev = p.copy()

        p_half = p + 0.5 * F_prev * dt
        v_half = p_half / mass
        q = q + v_half * dt

        F_rest_curr = -k_eff * q
        F_diss_curr = -gamma * v_half
        F_drive_curr = aperture_gain * drive_u
        F_curr = F_rest_curr + F_diss_curr + F_drive_curr

        p = p_half + 0.5 * F_curr * dt

        # Exact midpoint velocity across step n: v_bar = (p_prev + p) / (2m)
        v_bar = 0.5 * (p_prev + p) / mass
        F_drive_bar = 0.5 * (F_drive_prev + F_drive_curr)
        F_diss_bar = 0.5 * (F_diss_prev + F_diss_curr)
        F_rest_bar = 0.5 * (F_rest_prev + F_rest_curr)

        W_in_exact += float(np.dot(v_bar, F_drive_bar) * dt)
        Q_diss_exact += float(np.dot(v_bar, -F_diss_bar) * dt)
        dE_symp_exact += float(np.dot(v_bar - v_half, F_rest_bar) * dt)

        F_prev = F_curr
        F_rest_prev = F_rest_curr
        F_diss_prev = F_diss_curr
        F_drive_prev = F_drive_curr

    q_active32 = q_f32[active_indices]
    p_active32 = p_f32[active_indices]
    phase_active32 = np.arctan2(p_active32, q_active32 + 1e-12)
    plv32 = float(np.abs(np.mean(np.exp(1j * phase_active32))))

    T_f64 = float(0.5 * mass * np.sum((p / mass) ** 2))
    V_f64 = float(0.5 * k_eff * np.sum(q ** 2))
    E_f64 = T_f64 + V_f64
    E_reconstructed_f64 = W_in_exact - Q_diss_exact + dE_symp_exact
    closure_error_f64 = abs(E_f64 - E_reconstructed_f64)

    driven_len = 32 if mode == "local_cpu_32ch_cos" else 64
    active_in_driven = [idx for idx in active_indices if idx < driven_len]

    return {
        "mode": mode,
        "n_steps": n_steps,
        "driven_channels": driven_len,
        "active_channels_within_driven_range": active_in_driven,
        "stillness_channels_within_driven_range": driven_len - len(active_in_driven),
        "omega_0_mass_gap_floor": omega_0,
        "float32_script_replica": {
            "kinetic_energy_T": t_kin32,
            "potential_energy_V": v_pot32,
            "total_energy_E": e_tot32,
            "cumulative_work_in_naive_unmasked": cum_work_naive_f32,
            "cumulative_dissipated_endpoint": cum_diss_naive_f32,
            "naive_net_work_minus_diss": cum_work_naive_f32 - cum_diss_naive_f32,
            "naive_balance_discrepancy_J": (cum_work_naive_f32 - cum_diss_naive_f32) - e_tot32,
            "naive_overcount_ratio": cum_work_naive_f32 / cum_work_masked_endpoint_f32,
            "cumulative_work_in_aperture_masked_endpoint": cum_work_masked_endpoint_f32,
            "masked_endpoint_net_work_minus_diss": cum_work_masked_endpoint_f32 - cum_diss_naive_f32,
            "masked_endpoint_residual_J": (cum_work_masked_endpoint_f32 - cum_diss_naive_f32) - e_tot32,
            "masked_endpoint_relative_error_pct": 100.0 * abs((cum_work_masked_endpoint_f32 - cum_diss_naive_f32) - e_tot32) / e_tot32,
            "phase_locking_value_PLV": plv32,
        },
        "float64_exact_verlet_closure": {
            "kinetic_energy_T": T_f64,
            "potential_energy_V": V_f64,
            "total_energy_E": E_f64,
            "W_in_exact_midpoint_masked": W_in_exact,
            "Q_diss_exact_midpoint": Q_diss_exact,
            "dE_symplectic_shadow_term": dE_symp_exact,
            "reconstructed_E_tot": E_reconstructed_f64,
            "first_law_closure_residual_abs_J": closure_error_f64,
        },
    }


def audit_coherent_240_and_outliers() -> Dict[str, Any]:
    """
    Analytical and Monte Carlo null-model verification for:
      trit_l = x_left[0].round().clamp(-1, 1)
      trit_r = x_right[0].round().clamp(-1, 1)
      overlap_cancel_729 = int(((trit_l + trit_r) == 0).sum().item())
      surviving_coherent_729 = int(((trit_l == trit_r) & (trit_l != 0)).sum().item())
    at TARGET_RMS = 2.35 in R^729.
    """
    n_dim = 729
    target_rms = 2.35

    # 1. Exact analytical Gaussian null model (X ~ N(0, sigma^2), sigma = 2.35)
    p_zero = norm_cdf(0.5, scale=target_rms) - norm_cdf(-0.5, scale=target_rms)
    p_pos = 1.0 - norm_cdf(0.5, scale=target_rms)
    p_neg = p_pos

    prob_surviving_coherent = p_pos ** 2 + p_neg ** 2
    prob_overlap_cancel = p_zero ** 2 + 2.0 * p_pos * p_neg
    prob_one_zero_one_nonzero = 1.0 - prob_surviving_coherent - prob_overlap_cancel

    expected_surviving_729 = n_dim * prob_surviving_coherent
    std_surviving_729 = math.sqrt(n_dim * prob_surviving_coherent * (1.0 - prob_surviving_coherent))

    expected_cancel_729 = n_dim * prob_overlap_cancel
    std_cancel_729 = math.sqrt(n_dim * prob_overlap_cancel * (1.0 - prob_overlap_cancel))

    # 2. Monte Carlo with exact RMS=2.35 projection on S^{728}(sqrt(729)*2.35) (10,000 trials)
    rng = np.random.default_rng(20261109)
    n_trials = 10000
    g_l = rng.standard_normal((n_trials, n_dim))
    g_r = rng.standard_normal((n_trials, n_dim))
    x_l = g_l * (target_rms / np.sqrt(np.mean(g_l ** 2, axis=1, keepdims=True)))
    x_r = g_r * (target_rms / np.sqrt(np.mean(g_r ** 2, axis=1, keepdims=True)))

    trit_l = np.clip(np.round(x_l), -1.0, 1.0)
    trit_r = np.clip(np.round(x_r), -1.0, 1.0)

    mc_surviving = np.sum((trit_l == trit_r) & (trit_l != 0), axis=1)
    mc_cancel = np.sum((trit_l + trit_r) == 0, axis=1)

    # 3. Compare against actual H100 report numbers (`stage5_binaural_vliw_stagger_and_729_collapse`)
    probe_report_path = EXP_ROOT / "runs" / "arc_epoch2_tph1667_binary_probe" / "20261025T234020Z_e1247446" / "report.json"
    probe_data = json.loads(probe_report_path.read_text(encoding="utf-8"))
    s5 = probe_data["stages"]["stage5_binaural_vliw_stagger_and_729_collapse"]["sampled_binaural_steps"]
    observed_surviving = [row["surviving_coherent_modes_out_of_729"] for row in s5]
    observed_cancel = [row["overlap_collapsed_modes_out_of_729"] for row in s5]
    observed_cos = [row["left_right_cosine"] for row in s5]

    return {
        "analytical_gaussian_rms_2_35_null": {
            "target_rms": target_rms,
            "n_dim": n_dim,
            "round_clamp_zero_band": "[-0.5, +0.5]",
            "p_zero": p_zero,
            "p_pos": p_pos,
            "p_neg": p_neg,
            "prob_surviving_coherent": prob_surviving_coherent,
            "prob_overlap_cancel": prob_overlap_cancel,
            "prob_asymmetric_one_zero": prob_one_zero_one_nonzero,
            "expected_surviving_coherent_out_of_729": expected_surviving_729,
            "std_surviving_coherent_out_of_729": std_surviving_729,
            "expected_overlap_cancel_out_of_729": expected_cancel_729,
            "std_overlap_cancel_out_of_729": std_cancel_729,
            "z_score_of_240_under_null": (240.0 - expected_surviving_729) / std_surviving_729,
        },
        "monte_carlo_10000_sphere_rms_2_35": {
            "mean_surviving_coherent": float(np.mean(mc_surviving)),
            "std_surviving_coherent": float(np.std(mc_surviving)),
            "p05_surviving_coherent": float(np.percentile(mc_surviving, 5)),
            "p95_surviving_coherent": float(np.percentile(mc_surviving, 95)),
            "mean_overlap_cancel": float(np.mean(mc_cancel)),
            "std_overlap_cancel": float(np.std(mc_cancel)),
        },
        "observed_stage5_h100_report": {
            "surviving_coherent_across_tau": observed_surviving,
            "surviving_mean": float(np.mean(observed_surviving)),
            "cancelled_zero_across_tau": observed_cancel,
            "cancelled_mean": float(np.mean(observed_cancel)),
            "left_right_cosine_across_tau": observed_cos,
        },
        "outlier_cutoff_audit": {
            "rule_in_code": "cutoff_pt = int(N * 0.8)",
            "stitched_729_dim_1536": {
                "N": 1536,
                "cutoff_idx": int(1536 * 0.8),
                "n_outlier_modes": 1536 - int(1536 * 0.8),
                "isotropic_null_energy_ratio": (1536 - int(1536 * 0.8)) / 1536.0,
                "observed_range_in_h100_reports": [0.1859, 0.2352],
            },
            "tph_1667_dim_256": {
                "N": 256,
                "cutoff_idx": int(256 * 0.8),
                "n_outlier_modes": 256 - int(256 * 0.8),
                "isotropic_null_energy_ratio": (256 - int(256 * 0.8)) / 256.0,
                "observed_range_in_h100_reports": [0.1869, 0.1890],
            },
        },
    }


def audit_readout_collapse() -> Dict[str, Any]:
    """
    Extracts and verifies the exact decoder / readout collapse evidence across:
      1. `arc_epoch2_tph1667_binary_probe/20261025T234020Z_e1247446/report.json` (SwarmBridgedModel Stage 3 & TPH Stage 4)
      2. `tph1667_dense_dialogue/20261026T001947Z_2977cf75/report.json` (12-turn dialogue Stage 4)
      3. `baiopenclaw_vliw_gate_swarm/20261026T004051Z_84075257/report.json` (Turn 1 override vs Turn 4 collapse)
      4. `modal_volume_reports/tph_probe_report.json` (`store` lane 80/80 winner)
      5. `modal_volume_reports/arc3_trainer_report.json` (16/22 inert EEG trees)
    """
    probe_path = EXP_ROOT / "runs" / "arc_epoch2_tph1667_binary_probe" / "20261025T234020Z_e1247446" / "report.json"
    dense_path = EXP_ROOT / "runs" / "tph1667_dense_dialogue" / "20261026T001947Z_2977cf75" / "report.json"
    vliw_path = EXP_ROOT / "runs" / "baiopenclaw_vliw_gate_swarm" / "20261026T004051Z_84075257" / "report.json"
    tph_probe_path = EXP_ROOT / "modal_volume_reports" / "tph_probe_report.json"
    arc3_trainer_path = EXP_ROOT / "modal_volume_reports" / "arc3_trainer_report.json"

    probe_data = json.loads(probe_path.read_text(encoding="utf-8"))
    dense_data = json.loads(dense_path.read_text(encoding="utf-8"))
    vliw_data = json.loads(vliw_path.read_text(encoding="utf-8"))
    tph_probe_data = json.loads(tph_probe_path.read_text(encoding="utf-8"))
    arc3_trainer_data = json.loads(arc3_trainer_path.read_text(encoding="utf-8"))

    # 1. SwarmBridgedModel Stage 3
    s3 = probe_data["stages"]["stage3_unmuted_bridge_and_speech_dialogues"]
    swarm_bridged_streams = {}
    for stream_name, sdata in s3.items():
        swarm_bridged_streams[stream_name] = {
            "emitted_token_ids_16": sdata["emitted_token_ids_16"],
            "unique_tokens_emitted": len(set(sdata["emitted_token_ids_16"])),
            "emitted_lsd_string": sdata["emitted_lsd_string"],
            "emitted_binary_parity": sdata["emitted_binary_parity"],
        }

    # 2. TPH_1667 Stage 4 lineup in probe_data
    tph_lineup = {}
    for bdata in probe_data["stages"]["stage4_tph_1667_brain_lineup"]["all_sampled_brains"]:
        ckpt = bdata["checkpoint"]
        if "error" in bdata:
            tph_lineup[ckpt] = {"error": bdata["error"]}
        else:
            tph_lineup[ckpt] = {
                "entropy_ratio_1000_arc": bdata["entropy_ratio_1000_arc"],
                "entropy_ratio_729_r30": bdata["entropy_ratio_729_r30"],
                "gate_a1_entropy_pass": bdata["gate_a1_entropy_pass"],
                "arc_top1_tokens_first12": bdata["arc_top1_tokens_first12"],
                "unique_arc_tokens_in_first12": len(set(bdata["arc_top1_tokens_first12"])),
                "r30_binary_reply_35bits": bdata["r30_binary_reply_35bits"],
                "unique_bits_in_r30_reply": len(set(bdata["r30_binary_reply_35bits"])),
            }

    # 3. Stage 4 12-turn dialogue in dense_data
    tph_stage4_dialogues = {}
    for dkey, dval in dense_data["stage4_closed_loop_12turn_dialogues"].items():
        turns = dval["turns"]
        turn1 = turns[0]
        turn12 = turns[-1]
        b_replies_all_turns = [t["brain_b_tokens_head12"] for t in turns]
        unique_b_replies_across_12_turns = len({tuple(r) for r in b_replies_all_turns})
        tph_stage4_dialogues[dkey] = {
            "brain_b_checkpoint": dval["brain_b_checkpoint"],
            "turn1_brain_a_trits_head12": turn1["brain_a_trits_head12"],
            "turn12_brain_a_trits_head12": turn12["brain_a_trits_head12"],
            "turn12_brain_a_unique_trits_in_head12": len(set(turn12["brain_a_trits_head12"])),
            "turn12_brain_a_unique_729_states_full64": turn12["brain_a_unique_729_states"],
            "turn12_brain_a_bits_35": turn12["brain_a_bits_35"],
            "turn1_brain_b_tokens_head12": turn1["brain_b_tokens_head12"],
            "turn12_brain_b_tokens_head12": turn12["brain_b_tokens_head12"],
            "turn12_brain_b_unique_1000_tokens_full64": turn12["brain_b_unique_1000_tokens"],
            "unique_brain_b_head12_sequences_across_12_turns": unique_b_replies_across_12_turns,
        }

    # 4. VLIW Gate Swarm Turn 1 vs Turn 4
    vliw_workloads = {}
    for wkey in ["workload1_videoframe_274355_fracture", "workload2_rule30_single_seed_horizon", "workload3_adversarial_forged_command"]:
        wdata = vliw_data["stage2_baiopenclaw_vliw_gate_workloads"][wkey]
        trace = wdata["turn_trace"]
        vliw_workloads[wkey] = {
            "command_name": wdata["command_name"],
            "final_ternary_state": wdata["final_ternary_state"],
            "unlocked_at_turn": wdata["unlocked_at_turn"],
            "turns_evaluated": wdata["turns_evaluated"],
            "turn1_dominant_key729": trace[0]["dominant_key729"],
            "turn1_lyapunov_energy": trace[0]["vliw_5d"]["lyapunov_energy"],
            "last_turn_dominant_key729": trace[-1]["dominant_key729"],
            "last_turn_lyapunov_energy": trace[-1]["vliw_5d"]["lyapunov_energy"],
        }

    # 5. tph_probe_report.json
    tph_probe_games = {}
    for gname, gdata in tph_probe_data["games_summary"].items():
        tph_probe_games[gname] = {
            "events": gdata["events"],
            "dominant_board_lane": gdata["dominant_board_lane"],
            "lane_wins": gdata["lane_wins"],
            "same_winner_fraction": gdata["same_winner_fraction"],
            "cosine_min": gdata["cosine_min"],
            "cosine_max": gdata["cosine_max"],
        }

    # 6. arc3_trainer_report.json
    eeg_trees = arc3_trainer_data["activation"]["eeg_trees"]
    inert_trees = eeg_trees["inert_trees"]
    active_trees = [t["tree"] for t in eeg_trees["per_tree"] if not t["inert"]]

    return {
        "swarm_bridged_model_stage3": swarm_bridged_streams,
        "tph_1667_stage4_checkpoints_in_probe": tph_lineup,
        "tph_1667_stage4_12turn_dialogue_in_dense": tph_stage4_dialogues,
        "vliw_gate_swarm_workloads": vliw_workloads,
        "tph_probe_arc3_games": {
            "checkpoint_static_lanes": tph_probe_data["checkpoint_lanes"],
            "games_summary": tph_probe_games,
        },
        "arc3_trainer_22_eeg_trees": {
            "total_trees": eeg_trees["count"],
            "inert_trees_count": eeg_trees["inert_count"],
            "active_trees_count": len(active_trees),
            "inert_tree_ids": inert_trees,
            "active_tree_ids": active_trees,
            "positive_labels": arc3_trainer_data["activation"]["positive_labels"],
            "train_positive": arc3_trainer_data["label_balance"]["train_positive"],
            "val_positive": arc3_trainer_data["label_balance"]["val_positive"],
        },
    }


def main():
    cpu_audit = audit_physical_energy_reservoir("local_cpu_32ch_cos", n_steps=100)
    gpu_audit = audit_physical_energy_reservoir("modal_t4_64ch_sin", n_steps=100)
    null_audit = audit_coherent_240_and_outliers()
    readout_audit = audit_readout_collapse()

    results = {
        "generated_at_utc": "2026-11-09T18:16:00Z",
        "pinned_files_sha256": {
            "lake-memory/experiments/modal_physical_energy_reservoir.py": sha256_file(LAKE_SCRIPT),
            "experiment/recurrent-d3-gatea1/modal_d3_recurrent_loop.py": sha256_file(EXP_ROOT / "modal_d3_recurrent_loop.py"),
            "experiment/recurrent-d3-gatea1/modal_arc_epoch2_tph1667_binary_probe.py": sha256_file(EXP_ROOT / "modal_arc_epoch2_tph1667_binary_probe.py"),
            "experiment/recurrent-d3-gatea1/modal_baiopenclaw_vliw_gate_swarm.py": sha256_file(EXP_ROOT / "modal_baiopenclaw_vliw_gate_swarm.py"),
            "experiment/recurrent-d3-gatea1/modal_tph1667_dense_cluster_and_dialogue.py": sha256_file(EXP_ROOT / "modal_tph1667_dense_cluster_and_dialogue.py"),
            "experiment/recurrent-d3-gatea1/research/RESERVOIR_ENERGY_AND_ARM_CHRONOLOGY_20261109.ORIGINAL_PRE_AMENDMENT.md": sha256_file(
                EXP_ROOT / "research" / "RESERVOIR_ENERGY_AND_ARM_CHRONOLOGY_20261109.ORIGINAL_PRE_AMENDMENT.md"
            ),
        },
        "priority_1_and_2_energy_balance_closure": {
            "local_cpu_32ch_cos_benchmark": cpu_audit,
            "modal_t4_64ch_sin_benchmark": gpu_audit,
        },
        "priority_3_coherent_240_and_outlier_null_controls": null_audit,
        "priority_4_decoder_readout_collapse": readout_audit,
    }

    OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"[OK] Wrote {OUT_JSON}")
    print(json.dumps({
        "cpu_naive_work": cpu_audit["float32_script_replica"]["cumulative_work_in_naive_unmasked"],
        "cpu_masked_work": cpu_audit["float32_script_replica"]["cumulative_work_in_aperture_masked_endpoint"],
        "cpu_diss": cpu_audit["float32_script_replica"]["cumulative_dissipated_endpoint"],
        "cpu_E_tot": cpu_audit["float32_script_replica"]["total_energy_E"],
        "cpu_exact_closure_residual": cpu_audit["float64_exact_verlet_closure"]["first_law_closure_residual_abs_J"],
        "gpu_naive_work": gpu_audit["float32_script_replica"]["cumulative_work_in_naive_unmasked"],
        "gpu_masked_work": gpu_audit["float32_script_replica"]["cumulative_work_in_aperture_masked_endpoint"],
        "gpu_diss": gpu_audit["float32_script_replica"]["cumulative_dissipated_endpoint"],
        "gpu_E_tot": gpu_audit["float32_script_replica"]["total_energy_E"],
        "gpu_exact_closure_residual": gpu_audit["float64_exact_verlet_closure"]["first_law_closure_residual_abs_J"],
        "null_expected_surviving_coherent_729": null_audit["analytical_gaussian_rms_2_35_null"]["expected_surviving_coherent_out_of_729"],
        "null_expected_cancel_729": null_audit["analytical_gaussian_rms_2_35_null"]["expected_overlap_cancel_out_of_729"],
        "z_score_of_240": null_audit["analytical_gaussian_rms_2_35_null"]["z_score_of_240_under_null"],
    }, indent=2))


if __name__ == "__main__":
    main()
