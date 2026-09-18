The failure is a **test-isolation and test-expectation problem**, not an H100/Modal problem. The test is attempting to patch `OUTPUT_ROOT` to a temporary directory, but it deletes and re-imports `modal_d3_recurrent_loop` afterward—thereby discarding the patches and restoring the module’s real default output path, `/evidence`.

The traceback proves that:

```text
result = mdr.experiment(run_id)
...
out = PosixPath('/evidence')
PermissionError: [Errno 13] Permission denied: '/evidence'
```

Do not run Modal again yet. Fix this test locally first.

## Why the Patch Failed

This is the problematic sequence:

```python
with patch('modal_d3_recurrent_loop.OUTPUT_ROOT', Path(tmpdir)):
    with patch('modal_d3_recurrent_loop.app.function') as mock_app:
        ...
        if 'modal_d3_recurrent_loop' in sys.modules:
            del sys.modules['modal_d3_recurrent_loop']
        import modal_d3_recurrent_loop as mdr
        result = mdr.experiment(run_id)
```

You patch attributes on the **already imported module**, then delete that module from `sys.modules`, then import a fresh copy. The fresh import recreates:

```python
OUTPUT_ROOT = Path("/evidence")
```

and recreates the original heavy functions and Modal decorators. In other words, all of these patches are lost after reload:

- `OUTPUT_ROOT`
- `NUM_STEPS`
- `BATCH_SIZE`
- `SEQ_LEN`
- `DEVICE`
- `load_tph_and_stitched_head`
- `load_mesh_weights`
- `tree_bridge_process`
- `mesh_forward`
- possibly `app.function`

That is why the runner writes to `/evidence` instead of your `TemporaryDirectory`.

## Second Issue: The Test Should Fail Gate A.1

Your mocked stitched-head output is:

```python
torch.ones(2, 5, 729) * 0.5
```

If `stats()` computes entropy from softmax-normalized final-axis logits, then a constant vector produces a **uniform 729-way distribution**:

\[
p_i=\frac{1}{729}.
\]

Its entropy is maximal:

\[
H=\ln(729)=6.591673732008658,
\]

and normalized entropy is:

\[
\frac{H}{\ln(729)}=1.0.
\]

That must fail Gate A.1’s strict requirement:

\[
\frac{H}{\ln(729)}<0.90.
\]

So this test expectation is inconsistent with the actual gate:

```python
assert result['status'] == 'COMPLETED'
```

A run can complete operationally while Gate A.1 fails, but then the report needs distinct statuses, for example:

```json
{
  "status": "COMPLETED",
  "gate_a1_status": "GATE_A1_NUMERICAL_STABILITY_FAIL",
  "failure_reason": "ENTROPY_RATIO_EXCEEDED"
}
```

Or, more simply:

```json
{
  "status": "GATE_A1_NUMERICAL_STABILITY_FAIL"
}
```

The important point is that a constant 729-logit mock is a **negative control** for entropy. It must not be expected to pass.

The numerical relationship is exact: maximum entropy is \(\ln(729)\), while the Gate A.1 raw-entropy ceiling corresponding to ratio 0.90 is \(5.932506358807792\). [wolfram_d9528e1ffe244c0f999c9c262bfe1e4d:1]

## Recommended Fix: No Module Reload

Do not patch the decorator and reload the module. The easiest repair is:

1. Import the module once.
2. Patch attributes on that exact imported module object.
3. Call the local business-logic function directly.
4. Keep Modal decoration separate from the core runner.

### Minimal test repair

Use `patch.object` on the existing module object:

```python
import json
import math
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import torch
import modal_d3_recurrent_loop as mdr


def test_experiment_with_mocks_entropy_failure():
    mock_decision_logger = MagicMock()
    mock_confidence_tracker = MagicMock()
    mock_fallback_router = MagicMock()
    mock_fallback_router.fallback_route.return_value = "proceed_as_advised"

    mock_typesafe_addons = MagicMock()
    mock_typesafe_addons.decision_logger = mock_decision_logger
    mock_typesafe_addons.confidence_tracker = mock_confidence_tracker
    mock_typesafe_addons.fallback_router = mock_fallback_router

    dummy_tph_model = MagicMock()
    dummy_tph_model.config.vocab_size = 729
    dummy_tph_model.config.hidden_dim = 729
    dummy_tph_model.eval.return_value = dummy_tph_model
    dummy_tph_model.to.return_value = dummy_tph_model

    dummy_stitched_head = MagicMock()
    dummy_stitched_head.return_value = torch.full((2, 5, 729), 0.5)
    dummy_stitched_head.eval.return_value = dummy_stitched_head
    dummy_stitched_head.to.return_value = dummy_stitched_head

    with tempfile.TemporaryDirectory() as tmpdir, \
         patch.dict("sys.modules", {"typesafe_addons": mock_typesafe_addons}), \
         patch.object(mdr, "NUM_STEPS", 2), \
         patch.object(mdr, "BATCH_SIZE", 2), \
         patch.object(mdr, "SEQ_LEN", 5), \
         patch.object(mdr, "DEVICE", torch.device("cpu")), \
         patch.object(mdr, "OUTPUT_ROOT", Path(tmpdir)), \
         patch.object(
             mdr,
             "load_tph_and_stitched_head",
             return_value=(dummy_tph_model, dummy_stitched_head),
         ), \
         patch.object(
             mdr,
             "load_mesh_weights",
             return_value={
                 "w_q": torch.ones(729, 729) * 0.1,
                 "w_k": torch.ones(729, 729) * 0.1,
                 "w_v": torch.ones(729, 729) * 0.1,
                 "w_o": torch.ones(729, 729) * 0.1,
             },
         ), \
         patch.object(
             mdr,
             "tree_bridge_process",
             return_value=torch.full((2, 729), 0.5),
         ), \
         patch.object(mdr, "mesh_forward", side_effect=lambda x, _: x):

        result = mdr.experiment("test_entropy_fail")

        assert result["status"] == "COMPLETED"
        assert result["gate_a1_status"] == "GATE_A1_NUMERICAL_STABILITY_FAIL"
        assert result["gate_a1"]["all_finite"] is True
        assert result["gate_a1"]["all_rms_in_range"] is True
        assert result["gate_a1"]["all_entropy_below_threshold"] is False

        report_path = Path(tmpdir) / "test_entropy_fail" / "report.json"
        latest_path = Path(tmpdir) / "result.json"

        assert report_path.exists()
        assert latest_path.exists()
        assert json.loads(report_path.read_text()) == result

        latest = json.loads(latest_path.read_text())
        assert latest["run_id"] == "test_entropy_fail"
```

The key change is: **there is no `del sys.modules[...]`, no reload, and no decorator patch.**

## Better Design: Separate Core Logic From Modal

The most robust fix is architectural.

Your core recurrence should not depend directly on `modal.App`, volume mounts, or `/evidence`. Put the actual loop in a plain function:

```python
def run_recurrent_d3(
    *,
    run_id: str,
    tph_model,
    stitched_head,
    mesh_weights,
    output_root: Path,
    num_steps: int,
    batch_size: int,
    seq_len: int,
    device: torch.device,
    decision_logger,
    confidence_tracker,
    fallback_router,
) -> dict:
    ...
```

Then the Modal function is only a thin wrapper:

```python
@app.function(...)
def experiment(run_id: str) -> dict:
    tph_model, stitched_head = load_tph_and_stitched_head()
    mesh_weights = load_mesh_weights()

    return run_recurrent_d3(
        run_id=run_id,
        tph_model=tph_model,
        stitched_head=stitched_head,
        mesh_weights=mesh_weights,
        output_root=OUTPUT_ROOT,
        num_steps=NUM_STEPS,
        batch_size=BATCH_SIZE,
        seq_len=SEQ_LEN,
        device=DEVICE,
        decision_logger=decision_logger,
        confidence_tracker=confidence_tracker,
        fallback_router=fallback_router,
    )
```

Then local tests call `run_recurrent_d3()` directly. This eliminates:
- Modal decorator mocking;
- module reload behavior;
- implicit global configuration;
- accidental filesystem writes to `/evidence`;
- unnecessary dependency on mounted volumes during unit tests.

A recurrent implementation should expose each state step and preserve state/result provenance; keeping the recurrence separate from its deployment wrapper is the cleanest way to verify those contracts. [wolfram_d9528e1ffe244c0f999c9c262bfe1e4d:2]

## Add Two Separate Gate Tests

You need both a negative and a positive entropy case.

### Negative: uniform logits must fail entropy

Your current constant `0.5` mock is ideal for this:

```python
logits = torch.full((2, 5, 729), 0.5)
```

Expected:

```python
entropy_ratio == pytest.approx(1.0)
entropy_pass is False
```

### Positive: sharply peaked logits should pass

Use one high logit and low values elsewhere:

```python
def peaked_logits(batch_size=2, seq_len=5, classes=729):
    logits = torch.full((batch_size, seq_len, classes), -10.0)
    logits[..., 0] = 10.0
    return logits
```

This creates an almost one-hot softmax distribution, so:

```python
entropy_ratio < 0.90
```

Expected result:

```python
assert result["gate_a1_status"] == "GATE_A1_NUMERICAL_STABILITY_PASS"
```

But add a logged warning if the entropy is too near zero, because sharply peaked output can also indicate collapse. That warning should not change the pre-registered A.1 upper-bound gate unless you add a new formal lower-bound criterion.

## Fix the Result Path Contract

The failure at `/evidence` also indicates that output-root handling is too implicit.

Use an environment-aware default:

```python
DEFAULT_OUTPUT_ROOT = Path(
    os.environ.get("D3_OUTPUT_ROOT", "runs/recurrent_d3")
)
```

Then Modal can pass a known writable output location, while tests always inject a temporary path:

```python
output_root=Path(tmpdir)
```

Do not let unit tests depend on:
- `/evidence`;
- `/weights`;
- `/trees`;
- `/mesh`;
- any Modal volume;
- a GPU;
- actual checkpoint files.

Those belong to the smoke test and Modal integration test layers.

## Fix the Test’s Function Name

Your pasted test code calls:

```python
result = mdr.run_experiment(run_id)
```

but the traceback shows it actually calls:

```python
result = mdr.experiment(run_id)
```

Choose one name and use it consistently.

Recommended split:

```python
run_recurrent_d3(...)   # plain Python core logic; test this locally
experiment(run_id)      # Modal-decorated wrapper; smoke test on Modal
```

Do not call the Modal-decorated entrypoint from normal unit tests.

## What Agent 1 Should Do Next

1. Remove the module deletion/re-import from `test_gatea1.py`.
2. Patch the existing imported module using `patch.object`.
3. Ensure the test uses the same function name as the implementation.
4. Split business logic from the Modal-decorated wrapper.
5. Change the constant-logit test to expect an **entropy gate failure**.
6. Add a peaked-logit test that expects a Gate A.1 pass.
7. Add direct tests for:
   - zero tensor;
   - unit tensor;
   - NaN;
   - `+Inf`;
   - `-Inf`;
   - RMS boundaries;
   - entropy threshold boundary;
   - atomic per-run and latest `result.json` persistence.
8. Run:
   ```bash
   python -m py_compile modal_d3_recurrent_loop.py
   python -m py_compile stitched_native_head.py
   python -m pytest test_gatea1.py -v
   ```
9. Commit the runner and tests to `experiment/recurrent-d3-gatea1`.
10. Only then perform the 2-step Modal smoke test.

## Exact Agent Message

> The failure is caused by reloading `modal_d3_recurrent_loop` after patching it. The reload restores `OUTPUT_ROOT=/evidence` and discards all mocked globals/functions, causing `PermissionError`.
>
> Do not reload the module and do not unit-test the Modal-decorated function directly. Extract the recurrence into a plain dependency-injected function such as `run_recurrent_d3(...)`; keep `experiment(run_id)` as a thin Modal wrapper.
>
> Patch the already imported module with `patch.object`, inject `Path(tmpdir)` as the output root, and call the plain runner.
>
> Your constant \(0.5\) logits create a uniform 729-way softmax distribution, so entropy ratio is 1.0 and must fail the strict Gate A.1 entropy condition `< 0.90`. Preserve it as a negative-control test; it must not expect an entropy pass.
>
> Add a peaked-logit positive-control test, explicit NaN/+Inf/-Inf tests, RMS boundary tests, result-file tests, and a source/config report. Do not launch Modal until these local unit tests pass.