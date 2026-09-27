# Glossary

**ARC task**: A set of input/output grid examples plus test inputs.

**Exact match**: Equality of grid shape and every cell value.

**Candidate program**: A typed sequence of symbolic operators proposed to explain a task.

**Verifier**: Deterministic code that applies a candidate to all training examples and checks exact output equality.

**Search budget**: Maximum depth, nodes, candidates, and verifier calls.

**Reservoir**: A fixed recurrent state layer updated from task/candidate features. It is not automatically a reasoning model.

**Trace**: The ordered feature sequence fed to the reservoir.

**Observation lag**: A configured number of prior trace states exposed to a feature extractor. It must never access future states.

**Ranker**: The small trained component that scores candidates or next operators.

**Sieve**: The process of generating, ranking, verifying, pruning, and logging candidate programs.

**Behavior cloning**: Predicting recorded actions or transitions. It is not the same as exact task solving.

**Game score**: A performance score from an interactive environment. It is not exact ARC grid accuracy.

**Task-family split**: A split by transformation/rule family rather than by random task row.

**Composition split**: A split by operator sequence/composition rather than random examples from the same family.

**False physical interpretation**: Treating a numerically derived label, nearest-mass match, or heuristic feature as proof of a real-world physical construct.
