"""Brain Paper Monitor & DynamicFlux Risk Aggregator.

Adapts the high-frequency paper-trading monitor (from Coinbase L2 / TPH L3 sniper)
into a model-evaluation, spectral-monitoring, and dynamic-flux regulator harness
for reservoir computing and head surgery models.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np


@dataclass
class VliwSlotMetrics:
    """Extensible metrics corresponding to VLIW instruction slots / 5D coordinates."""
    instruction_slot_id: int = 0
    instruction_opcode: int = -1  # Default ternary/neutral
    vliw_architecture_map: str = "729-Flavor-Taxonomy"
    reference_channel_ground: float = 0.82
    # 5D coordinates (x, y, z, r, theta/flux)
    coord_5d: List[float] = field(default_factory=lambda: [0.0, 0.0, 0.0, 0.0, 0.0])
    slot_occupancy: float = 0.0
    telemetry_tags: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ModelTickEvent:
    """A single tick event representing model/brain metrics across candidates."""
    tick_id: int
    timestamp: float
    model_id: str
    step_loss: float
    entropy_shannon: float
    spectral_gap: float
    activations_norm: float
    candidate_scores: Dict[str, float]
    # DynamicFlux risk metrics
    delta_m: float = 0.0
    u_novelty: float = 0.0
    # Optional / verbose extensible slots
    vliw_slots: List[VliwSlotMetrics] = field(default_factory=list)
    system_metrics: Dict[str, float] = field(default_factory=dict)
    raw_payload_hash: Optional[str] = None


class DynamicFluxRiskEngine:
    """Port of the DynamicFluxAlgorithm risk manager.
    
    Formula: G'(t) = S - alpha*(G(t)) + DeltaM + U - F
    """
    def __init__(
        self,
        initial_flux: float = 5.0,
        s: float = 2.0,
        alpha: float = 0.1,
        threshold_barrier: float = 50.0,
        safe_alert_threshold: float = 30.0,
        required_safe_periods: int = 3,
    ):
        self.s = s
        self.alpha = alpha
        self.current_flux = initial_flux
        self.threshold_barrier = threshold_barrier
        self.safe_alert_threshold = safe_alert_threshold
        self.required_safe_periods = required_safe_periods
        
        self.regulator_active = False  # False = 0 (RUN), True = 1 (HALT)
        self.current_safe_period_count = 0
        self.trip_count = 0

    def evaluate_alert(self, confidence_alert_level: float, verbose: bool = False) -> bool:
        was_active = self.regulator_active
        self.regulator_active = confidence_alert_level > self.threshold_barrier
        
        if self.regulator_active and not was_active:
            self.trip_count += 1
            if verbose:
                print(f"[DYNAMIC_FLUX] ALERT: Alert level {confidence_alert_level:.2f} exceeded barrier {self.threshold_barrier}. Regulator set to HALT (1)")
            self.current_safe_period_count = 0
        return self.regulator_active

    def check_safe_recovery(self, current_alert_level: float, verbose: bool = False) -> bool:
        if self.regulator_active:
            if current_alert_level < self.safe_alert_threshold:
                self.current_safe_period_count += 1
                if verbose:
                    print(f"[DYNAMIC_FLUX] SAFETY: Safe conditions detected ({self.current_safe_period_count}/{self.required_safe_periods})")
                if self.current_safe_period_count >= self.required_safe_periods:
                    self.regulator_active = False
                    self.current_safe_period_count = 0
                    if verbose:
                        print("[DYNAMIC_FLUX] SAFETY: F-stop regulator reset to RUN (0) after sustained safe conditions")
            else:
                if self.current_safe_period_count > 0:
                    self.current_safe_period_count = 0
        return self.regulator_active

    def update_flux(self, delta_m: float, u: float, verbose: bool = False) -> float:
        previous_flux = self.current_flux
        f = 1.0 if self.regulator_active else 0.0
        
        dynamic_flux_prime = self.s - (self.alpha * self.current_flux) + delta_m + u - f
        
        if self.regulator_active:
            dynamic_flux_prime = 0.0
            
        self.current_flux += dynamic_flux_prime
        
        if self.current_flux > self.threshold_barrier:
            if verbose:
                print(f"[DYNAMIC_FLUX] ALERT: Barrier ({self.threshold_barrier}) exceeded! Rolling back to {previous_flux:.2f}")
            self.current_flux = previous_flux
            self.regulator_active = True
        
        return self.current_flux


class BrainPaperMonitor:
    """Manages evaluation, risk checks, and audit logging of model candidate outputs.
    
    Acts as the insulation barrier and metric aggregator between parallel reservoir states
    and downstream decision or arithmetic heads.
    """
    def __init__(
        self,
        audit_log_path: Optional[str] = None,
        verbose: bool = True,
        risk_engine: Optional[DynamicFluxRiskEngine] = None,
    ):
        self.verbose = verbose
        self.audit_log_path = Path(audit_log_path) if audit_log_path else None
        if self.audit_log_path:
            self.audit_log_path.parent.mkdir(parents=True, exist_ok=True)
            
        self.risk_engine = risk_engine or DynamicFluxRiskEngine()
        self.tick_history: List[ModelTickEvent] = []
        self.candidate_stats: Dict[str, Dict[str, float]] = {}

    def log_tick(self, event: ModelTickEvent) -> Dict[str, Any]:
        """Ingest a tick event, run risk assessment, update statistics, and persist."""
        # 1. Update DynamicFlux Risk
        self.risk_engine.evaluate_alert(event.step_loss * 100.0, verbose=self.verbose)
        self.risk_engine.check_safe_recovery(event.step_loss * 100.0, verbose=self.verbose)
        current_flux = self.risk_engine.update_flux(event.delta_m, event.u_novelty, verbose=self.verbose)
        regulator_halt = self.risk_engine.regulator_active

        # 2. Update Candidate Accrued Scores
        for cand_name, score in event.candidate_scores.items():
            if cand_name not in self.candidate_stats:
                self.candidate_stats[cand_name] = {"total_score": 0.0, "ticks": 0, "penalized_ticks": 0}
            
            # If regulator is halted, apply risk suppression penalty
            effective_score = score * (0.1 if regulator_halt else 1.0)
            self.candidate_stats[cand_name]["total_score"] += effective_score
            self.candidate_stats[cand_name]["ticks"] += 1
            if regulator_halt:
                self.candidate_stats[cand_name]["penalized_ticks"] += 1

        # 3. Store event
        self.tick_history.append(event)

        audit_entry = {
            "tick_id": event.tick_id,
            "timestamp": event.timestamp,
            "model_id": event.model_id,
            "current_flux": current_flux,
            "regulator_halt": regulator_halt,
            "candidate_scores": event.candidate_scores,
            "vliw_slot_count": len(event.vliw_slots),
            "system_metrics": event.system_metrics,
        }

        # 4. Optional JSONL write
        if self.audit_log_path:
            with open(self.audit_log_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(audit_entry) + "\n")

        if self.verbose:
            status = "HALT" if regulator_halt else "RUN"
            print(f"[TICK {event.tick_id:04d}] Model: {event.model_id} | Flux: {current_flux:.2f} | Status: {status} | Candidates: {len(event.candidate_scores)}")

        return audit_entry

    def get_leaderboard(self) -> List[Dict[str, Any]]:
        """Return candidates ranked by cumulative performance across monitored ticks."""
        ranking = []
        for cand, stats in self.candidate_stats.items():
            avg_score = stats["total_score"] / max(1, stats["ticks"])
            ranking.append({
                "candidate": cand,
                "average_score": avg_score,
                "ticks": stats["ticks"],
                "penalized_ticks": stats["penalized_ticks"],
            })
        ranking.sort(key=lambda x: x["average_score"], reverse=True)
        return ranking
