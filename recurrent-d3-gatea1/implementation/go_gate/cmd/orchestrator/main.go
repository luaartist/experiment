package main

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"path/filepath"
	"sync"
	"time"
)

type DynamicFluxRiskEngine struct {
	S                    float64 `json:"s"`
	Alpha                float64 `json:"alpha"`
	CurrentFlux          float64 `json:"current_flux"`
	ThresholdBarrier     float64 `json:"threshold_barrier"`
	SafeAlertThreshold   float64 `json:"safe_alert_threshold"`
	RequiredSafePeriods  int     `json:"required_safe_periods"`
	CurrentSafePeriodCnt int     `json:"current_safe_period_count"`
	RegulatorActive      bool    `json:"regulator_active"`
	TripCount            int     `json:"trip_count"`
}

func NewDynamicFluxRiskEngine() *DynamicFluxRiskEngine {
	return &DynamicFluxRiskEngine{
		S:                   2.0,
		Alpha:               0.1,
		CurrentFlux:         5.0,
		ThresholdBarrier:    50.0,
		SafeAlertThreshold:  30.0,
		RequiredSafePeriods: 3,
		RegulatorActive:     false,
	}
}

func (e *DynamicFluxRiskEngine) EvaluateTick(stepLoss, deltaM, u float64) (float64, bool) {
	alertLevel := stepLoss * 100.0
	wasActive := e.RegulatorActive
	if alertLevel > e.ThresholdBarrier {
		e.RegulatorActive = true
		if !wasActive {
			e.TripCount++
			e.CurrentSafePeriodCnt = 0
		}
	} else if e.RegulatorActive {
		if alertLevel < e.SafeAlertThreshold {
			e.CurrentSafePeriodCnt++
			if e.CurrentSafePeriodCnt >= e.RequiredSafePeriods {
				e.RegulatorActive = false
				e.CurrentSafePeriodCnt = 0
			}
		} else {
			e.CurrentSafePeriodCnt = 0
		}
	}

	f := 0.0
	if e.RegulatorActive {
		f = 1.0
	}
	prime := e.S - (e.Alpha * e.CurrentFlux) + deltaM + u - f
	if e.RegulatorActive {
		prime = 0.0
	}
	prev := e.CurrentFlux
	e.CurrentFlux += prime
	if e.CurrentFlux > e.ThresholdBarrier {
		e.CurrentFlux = prev
		e.RegulatorActive = true
	}
	return e.CurrentFlux, e.RegulatorActive
}

type VliwSlotMetrics struct {
	InstructionSlotID      int                    `json:"instruction_slot_id"`
	InstructionOpcode      int                    `json:"instruction_opcode"`
	VliwArchitectureMap    string                 `json:"vliw_architecture_map"`
	ReferenceChannelGround float64                `json:"reference_channel_ground"`
	Coord5D                []float64              `json:"coord_5d"`
	SlotOccupancy          float64                `json:"slot_occupancy"`
	TelemetryTags          map[string]interface{} `json:"telemetry_tags,omitempty"`
}

type TickPayload struct {
	TickID          int                `json:"tick_id"`
	Timestamp       float64            `json:"timestamp"`
	ModelID         string             `json:"model_id"`
	StepLoss        float64            `json:"step_loss"`
	EntropyShannon  float64            `json:"entropy_shannon"`
	SpectralGap     float64            `json:"spectral_gap"`
	ActivationsNorm float64            `json:"activations_norm"`
	CandidateScores map[string]float64 `json:"candidate_scores"`
	DeltaM          float64            `json:"delta_m"`
	UNovelty        float64            `json:"u_novelty"`
	VliwSlots       []VliwSlotMetrics  `json:"vliw_slots,omitempty"`
	SystemMetrics   map[string]float64 `json:"system_metrics,omitempty"`
	RawPayloadHash  string             `json:"raw_payload_hash,omitempty"`
}

type GateState struct {
	mu           sync.Mutex
	riskEngine   *DynamicFluxRiskEngine
	totalTicks   int
	auditLogPath string
	leaderboard  map[string]float64
}

var state *GateState

func computeHash(data []byte) string {
	h := sha256.Sum256(data)
	return hex.EncodeToString(h[:])
}

func handleHealth(w http.ResponseWriter, r *http.Request) {
	state.mu.Lock()
	defer state.mu.Unlock()

	resp := map[string]interface{}{
		"status":          "online",
		"service":         "go_gate_orchestrator",
		"regulator_state": state.riskEngine.RegulatorActive,
		"total_ticks":     state.totalTicks,
		"current_flux":    state.riskEngine.CurrentFlux,
		"trip_count":      state.riskEngine.TripCount,
		"leaderboard":     state.leaderboard,
	}
	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(resp)
}

func handleTick(w http.ResponseWriter, r *http.Request) {
	if r.Method != http.MethodPost {
		http.Error(w, "Method not allowed", http.StatusMethodNotAllowed)
		return
	}
	body, err := io.ReadAll(r.Body)
	if err != nil {
		http.Error(w, "Failed to read body", http.StatusBadRequest)
		return
	}
	var payload TickPayload
	if err := json.Unmarshal(body, &payload); err != nil {
		http.Error(w, fmt.Sprintf("Invalid JSON: %v", err), http.StatusBadRequest)
		return
	}
	if payload.RawPayloadHash == "" {
		payload.RawPayloadHash = computeHash(body)
	}

	state.mu.Lock()
	defer state.mu.Unlock()

	state.totalTicks++
	flux, isHalt := state.riskEngine.EvaluateTick(payload.StepLoss, payload.DeltaM, payload.UNovelty)

	penalty := 1.0
	if isHalt {
		penalty = 0.1
	}
	for cand, score := range payload.CandidateScores {
		state.leaderboard[cand] += score * penalty
	}

	entry := map[string]interface{}{
		"tick_id":          payload.TickID,
		"model_id":         payload.ModelID,
		"timestamp":        time.Now().UnixNano(),
		"current_flux":     flux,
		"regulator_halt":   isHalt,
		"candidate_scores": payload.CandidateScores,
		"vliw_slots_cnt":   len(payload.VliwSlots),
		"system_metrics":   payload.SystemMetrics,
		"hash":             payload.RawPayloadHash,
	}

	if state.auditLogPath != "" {
		f, err := os.OpenFile(state.auditLogPath, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0644)
		if err == nil {
			line, _ := json.Marshal(entry)
			f.Write(append(line, byte('\n')))
			f.Close()
		}
	}

	w.Header().Set("Content-Type", "application/json")
	json.NewEncoder(w).Encode(map[string]interface{}{
		"status":         "ok",
		"regulator_halt": isHalt,
		"current_flux":   flux,
		"tick_id":        payload.TickID,
	})
}

func main() {
	port := flag.Int("port", 8444, "HTTP port for Go Gate Orchestrator")
	auditLog := flag.String("audit_log", "gate_audit.jsonl", "Path to append-only audit JSONL")
	flag.Parse()

	logDir := filepath.Dir(*auditLog)
	if logDir != "." && logDir != "" {
		os.MkdirAll(logDir, 0755)
	}

	state = &GateState{
		riskEngine:   NewDynamicFluxRiskEngine(),
		auditLogPath: *auditLog,
		leaderboard:  make(map[string]float64),
	}

	http.HandleFunc("/health", handleHealth)
	http.HandleFunc("/v1/tick", handleTick)

	addr := fmt.Sprintf(":%d", *port)
	log.Printf("[GO_GATE] Starting Go Gate Orchestrator on %s (audit_log: %s)", addr, *auditLog)
	if err := http.ListenAndServe(addr, nil); err != nil {
		log.Fatalf("[GO_GATE] Server failed: %v", err)
	}
}
