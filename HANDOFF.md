# Project Handoff: 4x4 Systolic Array

This file is a context handoff for Zainab, Maryam, and any coding agent continuing the CS-339 project. It records the implementation and test results observed in this workspace; re-run the tests before relying on them after any code or environment changes.

## Update 3 (2026-12-15): hardware tiling controller (task B)

New `tiled_matmul.sv` (+ `tiled_matmul_tb.sv`): A/W/C memories, a state machine IDLE -> LOAD -> STREAM -> DRAIN, and a tag pipeline (row, column strip, first-K-tile flag) that travels alongside the array's 7-cycle latency so each result row is written or added into C. One `start` pulse runs a whole multiply. Tests: 4x4x4 (12 cycles), 9x13x6 (80), 3x5x7 (32), 10x784x1 (1968), 64x64x64 (16392), all values PASS; cycles = Python double-buffered model + 1 (writing the last row into C). Three mutation checks fail as expected. `run_all.sh` runs it as a fourth check; exit 0. Nothing committed or pushed.

## Update 2 (2026-12-15): double-buffered weights (task A)

Each PE now has active and shadow weight registers; `load_weights` writes the shadow registers and an `in_swap` flag on the first row of each tile travels with the data so every PE switches at the right moment. Tiles run back to back (minimum tile period 7 cycles). `./run_all.sh` passed (exit 0): 10x784 @ 784x1 now 1967 cycles, 3.99x, 24.91% (single-buffered 3332); 64x64 now 16391 cycles, 15.99x, 99.96%. RTL testbench has 4 tests incl. back-to-back and short tiles; two mutation checks (swap ignored, weights loaded 1 cycle early) both FAIL as expected. `ControlUnit(double_buffer=...)` compares both modes. Next: task B (hardware tiling controller). Nothing committed or pushed.

## Update (2026-12-15): pipelined redesign

The array was rewritten in both Python and SystemVerilog as a real pipelined, skewed-wavefront systolic array (inputs move east, partial sums move south, all 16 PEs can be busy at once, one input row per cycle). `./run_all.sh` was rerun and passed (exit 0). New verified figures: 4x4 in 10 cycles (was 16); 10x784 @ 784x1 in 3332 cycles, 2.35x speed-up, 14.71% utilisation (was 9408 cycles, 0.83x, 5.21%); 64x64 @ 64x64 in 18176 cycles, 14.42x, 90.14%. The RTL is now signed and the testbench has two tests (fixed 4x4, and 12 signed random rows streamed back to back) plus a cycle-count check; a deliberately broken PE was confirmed to make it FAIL. The RTL no longer has `clear_sums`, `active_row` or `valid`; it uses `in_valid`/`a_row_in` and `out_valid`/`c_row_out`. README.md has the current results. Sections below that mention the old numbers or the row-at-a-time schedule describe the previous version. Nothing was committed or pushed.

## Project goal

Build an integer 4x4 systolic-array demonstration for matrix multiplication, with a Python/NumPy model, a controller that handles larger matrices as 4x4 tiles, and a SystemVerilog version with a testbench. This project is for learning and demonstration, not a production accelerator.

## Chat context and work history

The project owner is working on a CS-339 Computer Architecture project and is new to systolic arrays. The original request was to proceed in five steps: (1) implement one Python PE, (2) implement and test the 4x4 Python array, (3) add control/scheduling and tiling, (4) report cycle count and PE utilisation, and (5) provide a SystemVerilog PE/array/testbench that can be run with Icarus Verilog and inspected with GTKWave. The owner initially asked to do only the requested step at a time, provide complete files, and use short plain-language comments that can be explained in a viva.

Work completed in the conversation:

1. **Step 1:** Added `pe.py`. The `PE` stores an integer weight, accepts integer input and partial-sum registers, multiplies input by weight, adds the partial sum, and returns the forwarded input and new sum. Its standalone example was run and printed input `5` and partial sum `25`.
2. **Steps 2–5:** When asked to finish the other steps, added the Python 4x4 array, the tiled control unit, metrics, a focused NumPy test, SystemVerilog modules, and a testbench. A later request asked for a self-checking HDL testbench, a one-command runner, baseline/speed-up metrics, and `README.md`; those were added.
3. **Hardware self-check:** Updated `systolic_array_tb.sv` to compare all 16 hardware outputs against a fixed expected matrix matching the Python test. The testbench prints `SystemVerilog 4x4 check: PASS` only when there are no mismatches; it reports individual mismatches and prints FAIL otherwise.
4. **Runner and dependency troubleshooting:** The first `./run_all.sh` run failed because Python could not import NumPy in the shell-launched process, although NumPy was installed and direct execution worked. Inspection found the user's Python site-package directory; the runner now obtains Python's user-site directory with `site.getusersitepackages()` and adds it to `PYTHONPATH`. The rerun passed. Earlier in the conversation Icarus was reported unavailable and a Homebrew installation attempt was blocked; during the later complete verification both `iverilog` and `vvp` were found, and the actual compile/run passed. For a different computer, verify the tools there rather than assuming either earlier environment state.
5. **Handoff:** This `HANDOFF.md` was created after the owner requested context for Maryam and her agent. The owner explicitly said not to push anything to GitHub.

The owner's later requests expanded the scope beyond the initial one-step-at-a-time constraint. For further work, follow the newest request; preserve the preference for clear, viva-friendly explanations and complete file changes when implementing code.

## Current files

- `pe.py`: Python PE storing a weight and calculating `partial_sum + input * weight`.
- `systolic_array.py`: Python 4x4 array model and small matrix-multiply example.
- `control_unit.py`: pads edge tiles, runs 4x4 tiles, accumulates tile results, and checks the 10x784 by 784x1 example against NumPy.
- `metrics.py`: calculates PE utilisation, sequential MAC-cycle baseline, and speed-up.
- `test_systolic_array.py`: assertion-based 4x4 Python/NumPy check.
- `pe.sv`: clocked SystemVerilog PE.
- `systolic_array.sv`: SystemVerilog 4x4 PE grid.
- `systolic_array_tb.sv`: drives the same 4x4 matrices as the Python test, compares all 16 outputs with expected values, prints PASS/FAIL, and dumps a VCD.
- `run_all.sh`: runs the Python checks and Icarus Verilog test, then prints a summary.
- `README.md`: setup, usage, results, and project checklist.
- `systolic_array.vcd`: waveform generated by the last passing HDL run.

## Design and execution notes

- Matrix convention: Python computes `input_matrix @ weight_matrix`; shared inner dimensions must match. Calculations use integers, with NumPy's object arrays used by the tiled controller to avoid silently narrowing accumulated integer values.
- Python PE: weight is held stationary in the PE; each `step()` uses the current input and partial-sum registers. `output_input` forwards input and `output_partial_sum` holds the new accumulated sum.
- Python array: weight tile is 4x4. For one output row, the four reduction inputs are applied in sequence to the four PE rows; partial sums are read from the PE above. The implementation resets registers between output rows and counts 4 reduction steps for each of 4 output rows.
- Controller: iterates tiles over output rows, output columns, and the shared/reduction dimension. Partial edge tiles are padded with zeros, and each tile result is added into the final output.
- RTL interface: the testbench loads all 16 weights, clears accumulators between output rows, then selects the active PE row for each reduction input. It dumps `systolic_array.vcd` in the project working directory.
- Runner: `run_all.sh` runs the focused 4x4 Python test, the `control_unit.py` large tiled example, and the Icarus compile/testbench. Its final status is PASS only if all three checks pass.

## Verified state from this chat

The latest `./run_all.sh` completed with exit code 0 and printed:

```text
Python 4x4 NumPy test: PASS
Python 10x784 by 784x1 test: PASS
SystemVerilog 4x4 self-check: PASS
Tiled 10x784 array cycles: 9408
PE utilisation: 5.21%
Sequential baseline: 7840 cycles
Speed-up: 0.8333x
```

The SystemVerilog result matrix was:

```text
12 8 7 13
9 7 1 7
3 3 4 6
6 9 5 8
```

The generated `systolic_array.vcd` exists. A screenshot was not taken or verified. The final report and viva preparation were not completed or verified.

## Running the project

Required tools: Python 3, NumPy, Icarus Verilog (`iverilog` and `vvp`).

From this directory, run:

```bash
./run_all.sh
```

The runner adds Python's user-site directory to `PYTHONPATH` because NumPy was not visible from a login shell in the environment where the check was performed. It compiles and runs HDL using:

```bash
iverilog -g2012 -s systolic_array_tb -o systolic_array_tb.out pe.sv systolic_array.sv systolic_array_tb.sv
vvp systolic_array_tb.out
```

Useful individual checks:

```bash
python3 test_systolic_array.py
python3 systolic_array.py
python3 control_unit.py
python3 metrics.py
```

If running in a fresh environment, first check `python3 -c "import numpy"` and ensure `iverilog` and `vvp` are on `PATH`. Install dependencies as needed; on macOS, Icarus can be installed with `brew install icarus-verilog`. Do not assume the previous machine's Python package setup exists on another computer.

To inspect waveforms, open `systolic_array.vcd` in VS Code using the Surfer extension. Only the VCD generation was verified here; opening it in Surfer and taking a screenshot remain unverified.

## Metrics and interpretation

For the example, the sequential baseline is one MAC per output contribution: `10 * 784 * 1 = 7840` MAC cycles. The Python controller reports 9408 array cycles and computes speed-up as `7840 / 9408 = 0.8333x`; under this baseline, the model is slower, not faster.

The utilisation calculation is:

```text
useful MACs / available PE MAC slots * 100
7840 / (9408 * 16) * 100 = 5.21%
```

There are 16 PEs, so the model counts 16 potential MAC slots per array cycle. The low utilisation reflects the controller's current per-tile scheduling and padding approach; do not describe the 0.8333x figure as an accelerator speed-up.

## Important implementation caveats

- The Python and SystemVerilog models pass the included matrices, but their reported cycle counts are model-specific counts, not a measured hardware clock latency or a validated performance comparison.
- `SystolicArray.run()` loops over output rows and reduction terms and counts 16 cycles for a 4x4 result; it is not a detailed, globally synchronized wavefront simulation with realistic fill and drain.
- The RTL testbench serially selects one PE row per cycle and clears sums between output rows. Treat the verified test as functional evidence for this workload, not proof of a fully overlapped production systolic schedule.
- SystemVerilog datapaths use unsigned 32-bit `logic` values; negative inputs and overflow behavior have not been tested or verified.
- NumPy checks cover the small positive-integer example and the generated 10x784 by 784x1 example only.
- No waveform screenshot, final written report, or completed viva preparation has been produced.

## Conversation-specific instructions and repository state

- Do not push this document or any project changes to GitHub; the owner explicitly repeated this request. No push was performed in the conversation.
- Be honest about tests: say DONE/PASS only when the check was actually run and its output inspected. The figures above are the last verified results in this conversation and should be rerun before a submission.
- The previous status check showed `HANDOFF.md` and an empty `PROJECT_HANDOFF.md` as untracked. `PROJECT_HANDOFF.md` was not edited; inspect it before using it, and do not assume it contains this handoff.
- The prior checks generated `systolic_array.vcd` and `systolic_array_tb.out`, and Python may generate `__pycache__`. These are generated outputs, not source files.

## Suggested next tasks

### Zainab

- Review and run `./run_all.sh` in the intended submission environment.
- Confirm the course requirements for signed data, overflow, and whether a fully skewed/overlapped schedule is expected; update the implementation and tests if required.
- Prepare the report and viva explanation based on verified behavior, preserving the limitations above.

### Maryam

- Run the same command and independently inspect the printed matrix and `SystemVerilog 4x4 check: PASS`.
- Explain the PE MAC, tile padding/accumulation, expected-value comparison, and utilisation formula.
- Open the VCD in Surfer and capture a waveform screenshot if required by the submission.

## Handoff agent instructions

1. Read `README.md` and this handoff before editing.
2. Do not mark checklist items complete unless the corresponding artifact or test has actually been run and checked.
3. Keep reported metrics tied to the formulas and schedule currently implemented; avoid implying a real speed-up when the current ratio is below 1.
4. Re-run `./run_all.sh` after code changes and report the command's actual output.
5. Keep explanations beginner-friendly and appropriate for a viva; distinguish a functional result check from a realistic hardware schedule/performance measurement.
6. The handoff file is local workspace documentation. The user explicitly requested that nothing be pushed to GitHub; do not push it or other changes.
