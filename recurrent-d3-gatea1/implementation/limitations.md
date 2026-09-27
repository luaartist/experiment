# Limitations and Claim Boundaries

## Current repository limitations

- No strict classic-ARC JSON harness exists yet.
- No typed operator DSL exists yet.
- No exact candidate-program evaluator exists yet.
- No learned candidate ranker exists yet.
- The current 729-dimensional reservoir is coupled to an ARC-AGI-3 game loop.
- The current game agent uses heuristics, bridges, orphan logic, and action budgets.
- Game-level scores cannot be used as classic-ARC exact-grid results.
- TPH/156/1667 spectral and clone research is a separate track.
- Qwen is not part of the first solver implementation.
- IBM hardware is not required for the first solver experiment.
- The downloaded transition traces are useful features/labels but do not by themselves provide a classic task-format train/evaluation split.

## Explicit non-claims

The project will not claim that:

- the reservoir proves general intelligence;
- a reservoir independently performs abstract reasoning;
- ARC success proves a cognitive or neural mechanism;
- an EEG feature model is a clinical diagnostic;
- a nearest PDG-mass match is a physical particle detection;
- a successful game trace is an exact ARC task solution;
- a lower candidate count alone proves better generalization.

## Technical risks

- Variable grid dimensions may make fixed-size reservoir encoders lossy.
- Multi-frame ARC-AGI-3 states differ from single-grid classic ARC tasks.
- Program search can become combinatorially large.
- Ranker leakage can occur if task-level identities or test-family information enter features.
- A fixed lag may be inappropriate for some tasks; it must be preregistered and ablated, not selected after test inspection.
- Exact grid matching can produce many plausible programs; the report must distinguish solution correctness from program uniqueness.
