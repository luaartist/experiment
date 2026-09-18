# Experiment: recurrent-d3-gatea1

This directory contains the `modal_d3_recurrent_loop.py` script and its Gate A.1 tests for review before execution.

## Changes made to satisfy Gate A.1 criteria:

1. **Volume mount**: Set to `156_epoch2` where the TPH checkpoint resides.
2. **Checkpoint loading**: Uses `strict=False` with weight tying for `output_projection` and zero-init bias to handle missing keys gracefully. Missing keys are logged and reported.
3. **Import fix**: Added `import sys` to avoid `NameError`.
4. **Local file paths**: Removed erroneous `springboard/` prefix from `.add_local_file`/`.add_local_dir` calls.
5. **TPHConfig instantiation**: Corrected to use `num_folder_layers=num_layers` and removed unsupported `consciousness_dims`.
6. **Cache-busting**: Added a cache-busting run command during image build.
7. **Gate A.1 checks**: Entropy (<0.90 normalized), RMS (0.5-3.0), finite-state verification, and atomic logging to `result.json` remain implemented.
8. **Unit tests**: The existing unit tests pass (16/16).

## Gate A.1 tests

The file `test_gatea1.py` contains tests for the Gate A.1 criteria:
- `test_stats_function`: Verifies the entropy, RMS, and finiteness calculations.
- `test_experiment_with_mocks`: Tests the experiment logic with mocked heavy components (model loading, weights, tree bridge, mesh forward) and checks that the experiment runs for 2 steps, passes the entropy and RMS checks, and writes the report.json correctly.

## To run the tests

```bash
cd /home/ai-conceptions/workspace/experiment/recurrent-d3-gatea1
python -m pytest test_gatea1.py -v
```

Note: The tests mock the Modal execution to run locally for fast feedback.

## Next steps

After review, the script can be executed on Modal with:

```bash
modal run modal_d3_recurrent_loop.py
```

Ensure that the volume `156_epoch2` contains the expected checkpoint (e.g., `model-001.safetensors`).
