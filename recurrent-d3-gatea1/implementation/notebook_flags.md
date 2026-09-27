# Notebook Flags

Load `track_registry.json` at the start of a notebook session.

## Required display

For every component, print:

```text
track_id
component
status
evidence
deliberately_not_current
description
```

## Status meanings

- `verified`: a result or implementation has a recorded source and run evidence.
- `existing_not_current`: code exists in the repository but is not part of the current solver path.
- `existing_standalone`: code exists as a separate experiment and must not be silently joined to the solver.
- `implemented_but_unvalidated`: code exists but no complete held-out evidence exists.
- `todo`: planned work with no implementation claim.
- `not_a_claim`: an idea, analogy, or unsupported interpretation that must never be reported as an empirical result.

## Rules

1. Do not hide `todo` or `deliberately_not_current` components in notebook summaries.
2. Do not convert an IBM smoke result into an IBM ARC-solver result.
3. Do not convert a TPH checkpoint sweep into a TPH ARC policy result.
4. Do not convert game-level scores into classic-ARC exact-grid scores.
5. Report the full run denominator and every failure.
6. If a notebook needs a compact view, group by status but preserve all components.
