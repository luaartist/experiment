"""The active system: every component wired and running as one loop.

Sources (behavior kept verbatim, slimmed to the essential machinery):
- DSP features:   ``simplified_monitor_pure.py`` (5-feature signal analysis:
                   shannon/spectral/sample entropy, theta/beta, alpha peak)
- Mesh:           ``scrap_yard/eeg_cli_alpha_pi/quantum_mesh_launcher_729.py``
                   (729 nodes, 9x9x9 toroidal, 26 neighbors, chain injection,
                   0.729 coupling, kappa = -6847.56)
- Flux tick:      ``DynamicFluxSystem/DynamicFluxConsole/Program.cs``
                   (G'(t) = S - alpha*G + DeltaM + U - F, threshold barrier,
                   F-stop regulator, 3-period safe recovery)
- Observer:       ``scrap_yard/eeg_cli_alpha_pi/quantum_flow_trainer_sql.py``
                   (observer threshold, buffered observations, epoch collapse)
- Quant stack:    ``quant_core`` (QuantPipeline, byte_mover, ledger)
- Readout:        ``arc_reservoir_agent.py`` spatial-argmax pattern

Nothing here is a solver claim. It is the wiring that makes every piece active
simultaneously, with every step recorded, so "what does the system do when it
runs" becomes an empirical question with data behind the answer.

Offline-safe: numpy + stdlib only. The mesh accepts real ``state_dict`` weights
when torch/model files are available and falls back to deterministic synthetic
weights (flagged ``synthetic`` in every record) so the loop runs everywhere.
"""
from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .byte_mover import diff_bytes
from .ledger import Ledger, sha256_bytes
from .stack import QuantPipeline

MESH_DIM = 9          # 9x9x9 toroidal grid
MESH_NODES = MESH_DIM ** 3          # 729
CHAIN_COUPLING = 0.729              # quantum coupling constant from the launcher
YANG_MILLS_KAPPA = -6847.56        # binding constant from the launcher
MESH_LAYERS = 5                     # folder_layers.0..4
NODE_WIDTH = 256                    # connection_weights are [256, 256]
FLUX_VERSION = 1


# ---------------------------------------------------------------------------
# 1. DSP features (from simplified_monitor_pure.py:2630-2751, numpy path)
# ---------------------------------------------------------------------------
def dsp_features(signal: np.ndarray, sampling_rate: float = 128.0) -> dict[str, float]:
    """The 5-feature extraction: shannon, spectral, sample entropy, tbr, alpha peak.

    Pure numpy (the scipy path in the original adds Welch PSD; the numpy path
    is the built-in fallback and is what runs here)."""
    data = np.asarray(signal, dtype=np.float64).ravel()
    if data.size < 8:
        raise ValueError(f"signal too short for DSP features: {data.size} samples")

    hist, edges = np.histogram(data, bins=256, density=True)
    hist = hist + 1e-15
    width = edges[1] - edges[0]
    probs = hist * width
    shannon = float(-np.sum(probs * np.log(probs)))

    fft = np.fft.rfft(data)
    freqs = np.fft.rfftfreq(data.size, d=1.0 / sampling_rate)
    psd = np.abs(fft) ** 2
    psd_norm = psd / (np.sum(psd) + 1e-15)
    spectral = float(-np.sum(psd_norm * np.log(psd_norm + 1e-15)))

    theta = psd[(freqs >= 4) & (freqs <= 8)]
    beta = psd[(freqs >= 13) & (freqs <= 30)]
    tbr = float(np.sum(theta) / (np.sum(beta) + 1e-10))

    alpha_mask = (freqs >= 8) & (freqs <= 12)
    if np.any(alpha_mask):
        alpha_peak = float(freqs[alpha_mask][np.argmax(psd[alpha_mask])])
    else:
        alpha_peak = 10.0

    sample_ent = float(np.log1p(np.var(data)))
    return {
        "shannon_entropy": shannon,
        "spectral_entropy": spectral,
        "sample_entropy": sample_ent,
        "theta_beta_ratio": tbr,
        "alpha_peak_freq": alpha_peak,
    }


# ---------------------------------------------------------------------------
# 2. The 729-node toroidal mesh (from quantum_mesh_launcher_729.py)
# ---------------------------------------------------------------------------
@dataclass
class MeshConfig:
    """Everything the mesh needs; every field is a tunable variable."""

    dim: int = MESH_DIM               # grid side (9 -> 729 nodes)
    coupling: float = CHAIN_COUPLING  # 0.729 from the launcher
    kappa: float = YANG_MILLS_KAPPA   # binding constant
    layers: int = MESH_LAYERS         # folder_layers.0..4
    width: int = NODE_WIDTH           # [256, 256] connection weights
    chain_iterations: int = 3         # recursive chain-injection passes
    seed: int = 42
    weights_source: str = "synthetic"  # "synthetic" | "state_dict"

    def resolve(self) -> "MeshConfig":
        return MeshConfig(
            dim=int(self.dim), coupling=float(self.coupling), kappa=float(self.kappa),
            layers=int(self.layers), width=int(self.width),
            chain_iterations=int(self.chain_iterations), seed=int(self.seed),
            weights_source=str(self.weights_source),
        )


class ToroidalMesh:
    """729 TPH nodes on a 9x9x9 torus, chain-injecting neighbor states.

    Verbatim behavior from the launcher: each node holds per-layer weight
    matrices, ``process`` pushes a 256-dim vector through the folder layers,
    neighbors' outputs are mean-combined into the input buffer, the external
    input is added with the 0.729 quantum coupling, and chain injection repeats.
    """

    def __init__(self, config: MeshConfig, state_dict: dict | None = None) -> None:
        self.config = config.resolve()
        rng = np.random.default_rng(self.config.seed)
        dim, width, layers = self.config.dim, self.config.width, self.config.layers

        self.neighbors: list[list[int]] = []
        positions = [(x, y, z) for x in range(dim) for y in range(dim) for z in range(dim)]
        index = {pos: i for i, pos in enumerate(positions)}

        if state_dict is not None:
            # real checkpoint weights: pull the 5 connection_weights layers
            self.layer_weights = [
                np.asarray(state_dict[f"folder_layers.{i}.connection_weights.weight"],
                           dtype=np.float64)
                for i in range(layers)
            ]
            self.weights_source = "state_dict"
        else:
            # deterministic synthetic weights with the same [256, 256] shapes,
            # scaled like the launcher's torch defaults
            self.layer_weights = [
                (rng.standard_normal((width, width)) / np.sqrt(width)).astype(np.float64)
                for _ in range(layers)
            ]
            self.weights_source = "synthetic"

        # toroidal neighbor lists (26 neighbors in 3D)
        for (x, y, z) in positions:
            ids = []
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for dz in (-1, 0, 1):
                        if dx == dy == dz == 0:
                            continue
                        ids.append(index[((x + dx) % dim, (y + dy) % dim, (z + dz) % dim)])
            self.neighbors.append(ids)

        n = dim ** 3
        self.input_buffers = np.zeros((n, width), dtype=np.float64)
        self.output_buffers = np.zeros((n, width), dtype=np.float64)

    def _process_node(self, node_id: int, external: np.ndarray | None) -> np.ndarray:
        """One node's forward pass through the folder layers (launcher lines 38-51)."""
        if external is not None:
            x = external + self.input_buffers[node_id] * self.config.coupling
        else:
            x = self.input_buffers[node_id]
        for weight in self.layer_weights:
            x = x @ weight.T
        return x

    def chain_inject(self, drive: np.ndarray) -> np.ndarray:
        """Recursive chain injection across the mesh (launcher lines 102-132).

        ``drive`` is a [n, width] matrix (the same input broadcast to nodes, or
        per-node drives). Returns the final stacked output state [n, width]."""
        n = len(self.neighbors)
        drive = np.asarray(drive, dtype=np.float64)
        if drive.shape == (self.config.width,):
            external = np.tile(drive, (n, 1))
        elif drive.shape == (n, self.config.width):
            external = drive
        else:
            raise ValueError(f"drive must be [width] or [n, width]; got {drive.shape}")

        for _ in range(self.config.chain_iterations):
            outputs = np.stack([
                self._process_node(i, external[i]) for i in range(n)
            ])
            for i in range(n):
                neighbor_outputs = outputs[self.neighbors[i]]
                self.input_buffers[i] = neighbor_outputs.mean(axis=0)

        self.output_buffers = np.stack([
            self._process_node(i, external[i]) for i in range(n)
        ])
        return self.output_buffers


# ---------------------------------------------------------------------------
# 3. DynamicFlux tick (from DynamicFluxConsole/Program.cs:28-175)
# ---------------------------------------------------------------------------
@dataclass
class FluxConfig:
    """Every DynamicFlux variable, exposed as a tunable.

    Defaults are the DLL's own: S=2.0, alpha=0.1, threshold=50, safe<30,
    3 consecutive safe periods to reset the regulator.
    """

    S: float = 2.0                    # baseline growth
    alpha: float = 0.1                 # decay factor
    initial_flux: float = 5.0          # G(0)
    delta_m: float = 0.5               # growth rate (overridden per step by mesh)
    usage: float = 1.0                 # U (overridden per step by a DSP feature)
    threshold_barrier: float = 50.0    # rollback if G exceeds this
    alert_trigger: float = 50.0        # alert level that activates F
    safe_alert_threshold: float = 30.0 # below this counts as a safe period
    required_safe_periods: int = 3     # consecutive safe periods to reset F

    def resolve(self) -> "FluxConfig":
        return FluxConfig(
            S=float(self.S), alpha=float(self.alpha), initial_flux=float(self.initial_flux),
            delta_m=float(self.delta_m), usage=float(self.usage),
            threshold_barrier=float(self.threshold_barrier),
            alert_trigger=float(self.alert_trigger),
            safe_alert_threshold=float(self.safe_alert_threshold),
            required_safe_periods=int(self.required_safe_periods),
        )


class FluxTick:
    """G'(t) = S - alpha*G(t) + DeltaM + U - F, with barrier + F-stop + recovery.

    Verbatim from DynamicFluxConsole/Program.cs: UpdateDynamicFlux stores the
    previous flux, zeroes the increment when the regulator is active, rolls
    back on threshold breach; EvaluateAlertLevel sets F when alert > 50;
    CheckForSafeRecovery resets F only after 3 consecutive safe periods.
    """

    def __init__(self, config: FluxConfig | None = None) -> None:
        self.config = (config or FluxConfig()).resolve()
        self.G = float(self.config.initial_flux)
        self._previous = self.G
        self.regulator_active = False
        self.current_alert = 0.0
        self._safe_count = 0
        self.halted_count = 0
        self.rollbacks = 0

    def flux_prime(self, delta_m: float, usage: float) -> float:
        """G'(t) with the regulator term (Program.cs:63-68)."""
        F = 1.0 if self.regulator_active else 0.0
        return self.config.S - self.config.alpha * self.G + delta_m + usage - F

    def evaluate_alert(self, alert_level: float) -> None:
        """F-stop activation when alert exceeds the trigger (Program.cs:102-117)."""
        self.current_alert = float(alert_level)
        was = self.regulator_active
        self.regulator_active = alert_level > self.config.alert_trigger
        if self.regulator_active and not was:
            self._safe_count = 0
            self.halted_count += 1

    def safe_recovery_tick(self) -> None:
        """3 consecutive sub-threshold periods reset the F-stop (Program.cs:123-155)."""
        if not self.regulator_active:
            return
        if self.current_alert < self.config.safe_alert_threshold:
            self._safe_count += 1
            if self._safe_count >= self.config.required_safe_periods:
                self.regulator_active = False
                self._safe_count = 0
        elif self._safe_count > 0:
            self._safe_count = 0

    def update(self, delta_m: float, usage: float) -> float:
        """One tick (Program.cs:73-96): halt under F, barrier rollback."""
        self._previous = self.G
        prime = self.flux_prime(delta_m, usage)
        if self.regulator_active:
            prime = 0.0
        self.G += prime
        if self.G > self.config.threshold_barrier:
            self.G = self._previous
            self.rollbacks += 1
        return self.G

    def state(self) -> dict[str, Any]:
        return {
            "G": round(self.G, 6),
            "regulator_active": bool(self.regulator_active),
            "current_alert": round(self.current_alert, 4),
            "safe_periods": self._safe_count,
            "halts": self.halted_count,
            "rollbacks": self.rollbacks,
        }


# ---------------------------------------------------------------------------
# 4. Observer threshold + SQL coordination (quantum_flow_trainer_sql.py)
# ---------------------------------------------------------------------------
class ObserverThreshold:
    """Buffered observation: do not measure every step.

    Verbatim semantics from quantum_flow_trainer_sql.py: observations accumulate
    in a buffer; a collapse (measurement) fires at epoch boundaries, when the
    coherence window expires, or when the buffer is full.
    """

    def __init__(self, observation_epoch: int = 8, coherence_window: int = 40,
                 max_buffer: int = 64) -> None:
        self.observation_epoch = int(observation_epoch)
        self.coherence_window = int(coherence_window)
        self.max_buffer = int(max_buffer)
        self.steps_seen = 0
        self.buffer_count = 0
        self.collapses = 0

    def should_observe(self) -> bool:
        if self.buffer_count >= self.max_buffer:
            return True
        if self.steps_seen and self.steps_seen % self.observation_epoch == 0:
            return True
        return False

    def record(self, collapsed: bool) -> None:
        self.steps_seen += 1
        if collapsed:
            self.buffer_count = 0
            self.collapses += 1
        else:
            self.buffer_count += 1


class SQLCoordination:
    """The SQL training-state coordinator (in-memory sqlite by default).

    Verbatim schema from quantum_flow_trainer_sql.py: ``training_state`` holds
    per-flavor epoch/sample counters; ``observation_buffer`` holds the buffered
    (unmeasured) samples between collapses. 'flavor' is the active loop's lane
    id so several loops can run side by side without clobbering each other.
    """

    def __init__(self, db_path: str = ":memory:") -> None:
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS training_state (
                flavor_id INTEGER PRIMARY KEY,
                current_epoch INTEGER NOT NULL DEFAULT 0,
                total_samples_processed INTEGER NOT NULL DEFAULT 0,
                last_checkpoint_epoch INTEGER NOT NULL DEFAULT 0,
                coherence_buffer_size INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'initialized'
            );
            CREATE TABLE IF NOT EXISTS observation_buffer (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                flavor_id INTEGER NOT NULL,
                step INTEGER NOT NULL,
                record TEXT NOT NULL,
                FOREIGN KEY (flavor_id) REFERENCES training_state(flavor_id)
            );
            """
        )
        self.conn.commit()

    def register(self, flavor_id: int) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO training_state (flavor_id) VALUES (?)", (flavor_id,)
        )
        self.conn.commit()

    def buffer(self, flavor_id: int, step: int, record: dict) -> None:
        self.conn.execute(
            "INSERT INTO observation_buffer (flavor_id, step, record) VALUES (?, ?, ?)",
            (flavor_id, step, json.dumps(record, sort_keys=True, default=str)),
        )
        self.conn.execute(
            "UPDATE training_state SET total_samples_processed = total_samples_processed + 1,"
            " coherence_buffer_size = coherence_buffer_size + 1 WHERE flavor_id = ?",
            (flavor_id,),
        )
        self.conn.commit()

    def collapse(self, flavor_id: int) -> list[dict]:
        """Read out and clear the buffered observations (the measurement)."""
        rows = self.conn.execute(
            "SELECT step, record FROM observation_buffer WHERE flavor_id = ? ORDER BY id",
            (flavor_id,),
        ).fetchall()
        self.conn.execute("DELETE FROM observation_buffer WHERE flavor_id = ?", (flavor_id,))
        self.conn.execute(
            "UPDATE training_state SET current_epoch = current_epoch + 1,"
            " last_checkpoint_epoch = current_epoch, coherence_buffer_size = 0"
            " WHERE flavor_id = ?",
            (flavor_id,),
        )
        self.conn.commit()
        return [{"step": int(r[0]), **json.loads(r[1])} for r in rows]

    def state(self, flavor_id: int) -> dict:
        row = self.conn.execute(
            "SELECT current_epoch, total_samples_processed, last_checkpoint_epoch,"
            " coherence_buffer_size, status FROM training_state WHERE flavor_id = ?",
            (flavor_id,),
        ).fetchone()
        if row is None:
            return {"registered": False}
        return {
            "registered": True, "current_epoch": int(row[0]),
            "total_samples_processed": int(row[1]),
            "last_checkpoint_epoch": int(row[2]),
            "coherence_buffer_size": int(row[3]), "status": str(row[4]),
        }


# ---------------------------------------------------------------------------
# 5. The orchestrator: every component active in one step
# ---------------------------------------------------------------------------
@dataclass
class ActiveSystemConfig:
    """All the knobs of the wired system in one place.

    Alert mapping: shannon entropy is the raw alert signal; it is scaled by
    ``alert_scale`` because raw shannon over a 256-bin histogram can exceed the
    DLL's alert trigger of 50 on its own.
    """

    mesh: MeshConfig = field(default_factory=MeshConfig)
    flux: FluxConfig = field(default_factory=FluxConfig)
    observation_epoch: int = 8      # observer: steps between measurements
    max_buffer: int = 64             # observer: forced collapse size
    reservoir_size: int = 729        # reservoir width (matches mesh node count)
    reservoir_leak: float = 0.35     # LEAK_LAMBDA from active_reservoir_params.json
    reservoir_carry: float = 0.50    # CARRY_BETA
    reservoir_gain: float = 0.60     # INPUT_GAIN
    alert_scale: float = 10.0        # shannon -> alert level scaling
    usage_scale: float = 0.05        # theta/beta -> U scaling
    delta_m_scale: float = 0.01      # mesh-response change -> DeltaM scaling
    flavor_id: int = 0               # SQL coordination lane
    seed: int = 42

    def resolve(self) -> "ActiveSystemConfig":
        return ActiveSystemConfig(
            mesh=self.mesh.resolve(), flux=self.flux.resolve(),
            observation_epoch=int(self.observation_epoch), max_buffer=int(self.max_buffer),
            reservoir_size=int(self.reservoir_size),
            reservoir_leak=float(self.reservoir_leak),
            reservoir_carry=float(self.reservoir_carry),
            reservoir_gain=float(self.reservoir_gain),
            alert_scale=float(self.alert_scale), usage_scale=float(self.usage_scale),
            delta_m_scale=float(self.delta_m_scale), flavor_id=int(self.flavor_id),
            seed=int(self.seed),
        )


class ActiveSystem:
    """One loop, every component active per step:

    signal -> DSP features -> mesh chain-inject -> byte delta through the
    quant stack -> DynamicFlux tick -> reservoir carry -> observer/SQL buffer
    -> spatial-argmax readout -> ledger append.
    """

    def __init__(self, config: ActiveSystemConfig | None = None,
                 pipeline: QuantPipeline | None = None,
                 ledger: Ledger | None = None,
                 db_path: str = ":memory:") -> None:
        self.config = (config or ActiveSystemConfig()).resolve()
        rng = np.random.default_rng(self.config.seed)

        self.mesh = ToroidalMesh(self.config.mesh)
        self.flux = FluxTick(self.config.flux)
        self.observer = ObserverThreshold(
            observation_epoch=self.config.observation_epoch,
            max_buffer=self.config.max_buffer,
        )
        self.sql = SQLCoordination(db_path)
        self.sql.register(self.config.flavor_id)
        self.pipeline = pipeline
        self.ledger = ledger

        # reservoir: leaky carry state, the agent's frozen-random style
        width = self.mesh.config.width
        self.W_in = rng.standard_normal((self.config.reservoir_size, width)) / np.sqrt(width)
        self.x = np.zeros(self.config.reservoir_size, dtype=np.float64)

        self.step_index = 0
        self._previous_mesh_bytes: bytes | None = None
        self._previous_response: float | None = None
        self.readout = ReadoutMonitor()  # THE result slot, live

    def step_with_label(self, signal: np.ndarray, label: int,
                        sampling_rate: float = 128.0) -> dict[str, Any]:
        """One tick that also records (state, label) into the readout monitor.

        This is the ARC entry point: the label (did this step advance game
        progress?) flows to the result slot alongside every other component.
        """
        record = self.step(signal, sampling_rate)
        self.readout.record(self.x, int(label))
        record["readout"] = self.readout.summary()
        return record

    def result_report(self) -> dict[str, Any]:
        """All the result slots in one report: readout accuracy, memory
        capacity, echo state. This is where reservoir-computing success is
        supposed to show."""
        states = np.asarray(self.readout.states) if self.readout.states else None
        inputs = None
        if states is not None and states.shape[0] > 22:
            inputs = states[:, 0]  # first reservoir channel as the drive proxy
        return {
            "readout": self.readout.summary(),
            "memory_capacity": (
                memory_capacity(states, inputs, max_delay=20)
                if states is not None and states.shape[0] > 22 else None
            ),
            "steps": self.step_index,
            "chance_level": 0.5,
            "verdict": (
                "result slot empty: label stream single-class or too short"
                if self.readout.balanced_accuracy() is None
                else "result slot filled: compare balanced_accuracy to 0.5"
            ),
        }

    def _quant_stack_delta(self, mesh_state: np.ndarray) -> dict[str, Any] | None:
        """Push the byte delta of the mesh state through the quant prototypes."""
        if self.pipeline is None:
            return None
        raw = np.ascontiguousarray(mesh_state, dtype=np.float64).tobytes()
        previous, self._previous_mesh_bytes = self._previous_mesh_bytes, raw
        if previous is None:
            return {"changed_count": 0, "syndrome": None, "vertex": None, "moved": False}
        payload = diff_bytes(previous, raw)
        if payload.changed_count == 0:
            return {"changed_count": 0, "syndrome": None, "vertex": None, "moved": False}
        from .byte_mover import move_through_stack

        result = move_through_stack(payload, self.pipeline, index=self.step_index)
        return {
            "changed_count": payload.changed_count,
            "syndrome": result["syndrome"], "vertex": result["vertex"],
            "moved": bool(result["moved_ok"]),
            "round_trip_error": result["round_trip_error"],
        }

    def _spatial_argmax(self) -> tuple[int, int]:
        """The agent's readout pattern: argmax over the state, split to (u, v)."""
        idx = int(np.argmax(self.x))
        side = int(np.sqrt(self.x.size))
        return idx % side, idx // side

    def step(self, signal: np.ndarray, sampling_rate: float = 128.0) -> dict[str, Any]:
        """One tick of the whole system. Returns the full per-step record."""
        # 1. DSP features
        features = dsp_features(signal, sampling_rate)

        # 2. mesh chain injection (the 5 features tiled as the node drive)
        drive = np.zeros(self.mesh.config.width, dtype=np.float64)
        drive[:5] = [
            features["shannon_entropy"], features["spectral_entropy"],
            features["sample_entropy"], features["theta_beta_ratio"],
            features["alpha_peak_freq"],
        ]
        mesh_state = self.mesh.chain_inject(drive)
        response = float(np.mean(np.abs(mesh_state)))

        # 3. byte delta through the quant stack
        quant_record = self._quant_stack_delta(mesh_state)

        # 4. DynamicFlux tick: DeltaM from the mesh response change,
        #    U from theta/beta, alert from shannon entropy
        if self._previous_response is None:
            delta_m = self.config.delta_m_scale
        else:
            delta_m = abs(response - self._previous_response) * self.config.delta_m_scale * 10.0
        usage = features["theta_beta_ratio"] * self.config.usage_scale
        alert = features["shannon_entropy"] * self.config.alert_scale
        self.flux.evaluate_alert(alert)
        self.flux.update(delta_m, usage)
        self.flux.safe_recovery_tick()
        self._previous_response = response

        # 5. reservoir carry (working memory over the mesh state)
        mesh_mean = mesh_state.mean(axis=0)
        pre = (
            self.config.reservoir_carry * self.x
            + self.config.reservoir_gain * (self.W_in @ mesh_mean)
        )
        self.x = (1.0 - self.config.reservoir_leak) * self.x \
            + self.config.reservoir_leak * np.tanh(pre)

        # 6. readout
        u, v = self._spatial_argmax()

        # 7. observer + SQL coordination
        record = {
            "features": {k: round(float(val), 6) for k, val in features.items()},
            "mesh_response": round(response, 6),
            "mesh_source": self.mesh.weights_source,
            "quant": quant_record,
            "flux": self.flux.state(),
            "reservoir_digest": sha256_bytes(np.ascontiguousarray(self.x).tobytes()),
            "argmax": [u, v],
        }
        collapsed = self.observer.should_observe()
        if collapsed:
            record["collapsed_epoch"] = (
                self.sql.state(self.config.flavor_id).get("current_epoch", 0) + 1
            )
            self.sql.collapse(self.config.flavor_id)
        else:
            self.sql.buffer(self.config.flavor_id, self.step_index, record)
        self.observer.record(collapsed)

        if self.ledger is not None:
            self.ledger.append("active_step", record)

        self.step_index += 1
        record["step"] = self.step_index - 1
        record["observed"] = collapsed
        return record

    def system_state(self) -> dict[str, Any]:
        return {
            "steps": self.step_index,
            "flux": self.flux.state(),
            "sql": self.sql.state(self.config.flavor_id),
            "observer": {
                "collapses": self.observer.collapses,
                "buffered": self.observer.buffer_count,
            },
            "mesh": {
                "nodes": len(self.mesh.neighbors),
                "source": self.mesh.weights_source,
                "coupling": self.mesh.config.coupling,
                "kappa": self.mesh.config.kappa,
            },
            "reservoir_norm": round(float(np.linalg.norm(self.x)), 6),
        }


# ---------------------------------------------------------------------------
# 6. The result slots (where reservoir-computing success is supposed to show)
# ---------------------------------------------------------------------------
def memory_capacity(states: np.ndarray, inputs: np.ndarray, max_delay: int = 20) -> dict:
    """Delay-line memory capacity (Jaeger 2001): the reservoir-computing result.

    For each delay k, fit a linear readout that predicts u(t-k) from x(t) and
    take the squared correlation. MC = sum over k of that correlation. Theory:
    MC <= N (reservoir size), near N at the edge of chaos.

    TODO option A: per-lane MC (which of the 5 lanes carries the most memory)
    TODO option B: quadratic readout features (x, x^2) for nonlinear capacity
    """
    states = np.asarray(states, dtype=np.float64)
    inputs = np.asarray(inputs, dtype=np.float64).ravel()
    n = states.shape[0]
    if n <= max_delay + 2:
        raise ValueError(f"need more than {max_delay + 2} steps; have {n}")

    correlations = []
    for k in range(1, min(max_delay, n - 2) + 1):
        target = inputs[: n - k]          # u(t) aligned so x(t+k) predicts it
        features = states[k:]             # x(t+k)
        # linear readout via ridge fit, then squared correlation
        design = np.column_stack([features, np.ones(len(features))])
        ridge = 1e-6 * np.eye(design.shape[1])
        weights = np.linalg.solve(design.T @ design + ridge, design.T @ target)
        predicted = design @ weights
        if np.std(target) == 0 or np.std(predicted) == 0:
            correlations.append(0.0)
            continue
        r = float(np.corrcoef(predicted, target)[0, 1])
        correlations.append(r * r)
    return {
        "memory_capacity": round(float(np.sum(correlations)), 6),
        "max_delay_tested": len(correlations),
        "per_delay": [round(float(c), 6) for c in correlations],
        "reservoir_size": int(states.shape[1]),
        "theory_bound": int(states.shape[1]),
    }


def echo_state_check(system_a: "ActiveSystem", system_b: "ActiveSystem",
                     signals: list[np.ndarray]) -> dict:
    """The echo state property: two different initial states, driven by the
    same input, must converge to the same state trajectory.

    Theory: without this the reservoir is not a valid fading-memory filter —
    the present state must depend only on the input history, not the initial
    condition.

    TODO option: report the step index where the gap first drops below tol.
    """
    if system_a.config.seed == system_b.config.seed:
        # force different initial conditions on b
        system_b.x = np.full(system_b.x.shape, 0.5)
    gaps = []
    for signal in signals:
        system_a.step(signal)
        system_b.step(signal)
        gaps.append(float(np.linalg.norm(system_a.x - system_b.x)))
    return {
        "final_gap": round(gaps[-1], 8) if gaps else None,
        "gap_sequence": [round(g, 6) for g in gaps],
        "echo_state_holds": bool(gaps and gaps[-1] < 1e-3),
    }


# ---------------------------------------------------------------------------
# 7. ARC frame adapter: boards -> signals + labels (the ARC data enters here)
# ---------------------------------------------------------------------------
def arc_frame_to_signal(frame_values: np.ndarray) -> np.ndarray:
    """Convert an ARC board (any 2-D grid) to a 1-D signal for the DSP layer.

    The DSP features (FFT, PSD, band powers) need a 1-D series. A board is
    flattened row-major — the time axis IS the spatial scan of the board, so
    'alpha peak' means the dominant spatial frequency of the grid.

    TODO option A: feed the 132-column bridge vector instead (arc3_features)
    TODO option B: feed the board delta (current - previous) so features see
                   motion, not absolute state
    TODO option C: 2-D FFT features (keeps both spatial axes)
    """
    flat = np.asarray(frame_values, dtype=np.float64).ravel()
    if flat.size < 8:
        flat = np.pad(flat, (0, 8 - flat.size))
    return flat


class ArcStepSource:
    """Feeds ARC-3 board steps + progress labels into the active system.

    Each observed board becomes one signal step; the label (did the action
    advance progress?) is carried through to the readout monitor.
    """

    def __init__(self) -> None:
        self.steps: list[tuple[np.ndarray, int]] = []

    def add(self, board: np.ndarray, label: int) -> None:
        self.steps.append((arc_frame_to_signal(board), int(label)))

    def add_events(self, events: list[dict]) -> int:
        """Bulk-load from tph_probe / arc3 event dicts (grid/board + label)."""
        added = 0
        for event in events:
            board = event.get("grid", event.get("board"))
            if board is None:
                continue
            self.add(np.asarray(board), int(event.get("label", 0)))
            added += 1
        return added

    def signals(self) -> list[np.ndarray]:
        return [signal for signal, _ in self.steps]

    def labels(self) -> np.ndarray:
        return np.asarray([label for _, label in self.steps], dtype=np.int64)


# ---------------------------------------------------------------------------
# 8. Readout monitor: the trained readout + balanced accuracy (THE result slot)
# ---------------------------------------------------------------------------
class ReadoutMonitor:
    """Collects (reservoir state, label) pairs and fits the ridge readout.

    This is where the reservoir-computing result is supposed to show:
    ``balanced_accuracy > 0.5`` means the reservoir state carries task-relevant
    information about progress. ``None`` means the label stream is single-class
    (the current state of the ARC random-play data — an honest null, not zero).

    TODO option A: fit only at observer collapses (the trainer's
                   'measure at epoch boundaries' discipline)
    TODO option B: online readout (recursive least squares, every step)
    TODO option C: quadratic readout features for nonlinear tasks
    """

    def __init__(self, ridge: float = 1e-3) -> None:
        self.ridge = float(ridge)
        self.states: list[np.ndarray] = []
        self.labels: list[int] = []

    def record(self, state: np.ndarray, label: int) -> None:
        self.states.append(np.asarray(state, dtype=np.float64).copy())
        self.labels.append(int(label))

    def balanced_accuracy(self) -> float | None:
        """Fit on the first half, score on the second half (temporal split)."""
        if len(self.states) < 8:
            return None
        X = np.asarray(self.states)
        y = np.asarray(self.labels, dtype=np.int64)
        if (y == 1).sum() < 2 or (y == 0).sum() < 2:
            return None  # single-class stream: the result is uncomputable
        split = len(y) // 2
        train_X, train_y = X[:split], y[:split]
        val_X, val_y = X[split:], y[split:]
        if (train_y == 1).sum() < 1 or (train_y == 0).sum() < 1:
            return None
        design = np.column_stack([train_X, np.ones(len(train_X))])
        eye = np.eye(design.shape[1]) * self.ridge
        weights = np.linalg.solve(design.T @ design + eye, design.T @ train_y)
        val_design = np.column_stack([val_X, np.ones(len(val_X))])
        predicted = (val_design @ weights) > np.mean(train_y)
        tpr = float(np.mean(predicted[val_y == 1]))
        tnr = float(np.mean(~predicted[val_y == 0]))
        return round(0.5 * (tpr + tnr), 6)

    def summary(self) -> dict[str, Any]:
        y = (np.asarray(self.labels, dtype=np.int64) if self.labels
             else np.array([], dtype=np.int64))
        single_class = (y == 1).sum() < 2 or (y == 0).sum() < 2
        return {
            "samples": len(self.states),
            "positive_labels": int((y == 1).sum()),
            "negative_labels": int((y == 0).sum()),
            "balanced_accuracy": self.balanced_accuracy(),
            "chance_level": 0.5,
            "verdict": (
                "uncomputable: single-class label stream"
                if single_class
                else "computable: compare against 0.5"
            ),
        }










