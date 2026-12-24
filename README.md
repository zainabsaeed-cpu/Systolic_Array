# 4x4 Systolic-Array Accelerator

## Project overview

A systolic array is a grid of processing elements that repeatedly pass data and partial sums to neighbouring PEs. This project implements a pipelined 4x4 weight-stationary systolic array in Python (cycle-accurate model) and SystemVerilog (RTL). Input rows are skewed so a diagonal wavefront moves through the grid and all 16 PEs can work at the same time; a new input row enters every cycle. The Python implementation checks integer matrix multiplication against NumPy, including a larger tiled example. The hardware testbench uses the same 4x4 input and weight matrices and self-checks the result.

## File guide

- [pe.py](pe.py): defines one Python processing element with a stored weight and MAC step.
- [systolic_array.py](systolic_array.py): creates 16 Python PEs and cycle-accurate pipelined 4x4 model; `python3 systolic_array.py` prints a per-cycle wavefront trace.
- [control_unit.py](control_unit.py): cuts the weight matrix into 4x4 tiles, streams all input rows through each tile, accumulates, and compares with NumPy.
- [metrics.py](metrics.py): calculates PE utilisation, sequential baseline cycles, and speed-up.
- [test_systolic_array.py](test_systolic_array.py): Python tests: 4x4, streaming, negative values, odd shapes, cycle formula.
- [pe.sv](pe.sv): SystemVerilog PE: MAC, active and shadow weight registers, swap flag.
- [systolic_array.sv](systolic_array.sv): pipelined grid with input skew buffers, output deskew buffers and a valid pipeline.
- [systolic_array_tb.sv](systolic_array_tb.sv): four self-checking tests (including back-to-back tiles with different weights), cycle-count checks, waveform dump.
- [tiled_matmul.sv](tiled_matmul.sv): hardware tiling controller (task B): A, W and C memories, a state machine (IDLE, LOAD, STREAM, DRAIN) and a tag pipeline; runs a whole matrix multiply of any size after one `start` pulse.
- [tiled_matmul_tb.sv](tiled_matmul_tb.sv): five self-checking whole-multiply tests, including 10x784x1 and 64x64x64, with cycle-count checks against the Python model.
- [digits/train_digits.py](digits/train_digits.py): trains the small digit network (64-32-10, scikit-learn digits) and saves it as whole numbers in `digits/digits_model.npz`.
- [digit_classifier.py](digit_classifier.py): runs the 360 test images through a sequential loop and through the array model, compares every score, and reports accuracy and cycles.
- [digit_classifier_tb.sv](digit_classifier_tb.sv): runs both layers of the same network on `tiled_matmul`. Bias, ReLU and picking the largest score are done in the testbench, not in the hardware.
- [demo.py](demo.py) and [demo/index.html](demo/index.html): live demo page. Type a message (the array scrambles it and recovers it) or a number (the array reads handwritten pictures of it). All multiplications run on `ControlUnit` and `SystolicArray`; the page draws the recorded PE values.
- [synth/run_yosys.sh](synth/run_yosys.sh): task C. Converts the RTL with sv2v, synthesises it with Yosys and writes the circuit-size table [synth/size_table.md](synth/size_table.md) (via [synth/size_table.py](synth/size_table.py)). [synth/EXPLAINED.md](synth/EXPLAINED.md) explains the numbers.
- [waveforms.py](waveforms.py): opens the array testbench waveforms in the browser with the signals already added. Needs the Surfer extension for VS Code.
- [docs/figures/](docs/figures/): task D. Labelled Surfer waveform figures of the array testbench and how to recreate them.
- [docs/project_explainer.html](docs/project_explainer.html): beginner's explainer page with an animation of the array.

## Requirements and setup

- Python 3
- NumPy
- Icarus Verilog:

```bash
brew install icarus-verilog
```

- scikit-learn, only to train the digit network again (the trained network is already saved)
- For circuit size only (task C): Yosys and sv2v:

```bash
brew install yosys sv2v
```

From the project folder, verify the tools:

```bash
python3 --version
python3 -c "import numpy; print(numpy.__version__)"
iverilog -V
vvp -V
```

## How to run

Run every Python and SystemVerilog check with one command:

```bash
./run_all.sh
```

Open the live demo in your browser (Ctrl-C stops it):

```bash
python3 demo.py
```

Individual commands:

```bash
python3 test_systolic_array.py
python3 systolic_array.py
python3 control_unit.py
python3 metrics.py
python3 digit_classifier.py
iverilog -g2012 -s systolic_array_tb -o systolic_array_tb.out pe.sv systolic_array.sv systolic_array_tb.sv
vvp systolic_array_tb.out
iverilog -g2012 -s tiled_matmul_tb -o tiled_matmul_tb.out pe.sv systolic_array.sv tiled_matmul.sv tiled_matmul_tb.sv
vvp tiled_matmul_tb.out
# after python3 digit_classifier.py, which writes the data files:
iverilog -g2012 -s digit_classifier_tb -o digit_classifier_tb.out pe.sv systolic_array.sv tiled_matmul.sv digit_classifier_tb.sv
vvp digit_classifier_tb.out
```

Measure circuit size (about 80 seconds):

```bash
./synth/run_yosys.sh
```

## How to view waveforms

Quickest way, after a run of `./run_all.sh`: `python3 waveforms.py` shows Test 1 and `python3 waveforms.py 2` shows Test 2.

Or open `systolic_array.vcd` in VS Code with the **Surfer** extension. The labelled figures are in [docs/figures/](docs/figures/):

- [fig1_test1_first_result.png](docs/figures/fig1_test1_first_result.png): Test 1, the 7-cycle latency and the first result row 12 8 7 13.
- [fig2_test2_fill_stream_drain.png](docs/figures/fig2_test2_fill_stream_drain.png): Test 2 (12 rows), fill, stream and drain.

[docs/figures/README.md](docs/figures/README.md) lists the Surfer commands to make the same view.

## How the pipeline works

- PE(r, c) holds weight `W[r][c]`. Inputs move **east**, partial sums move **south**, one PE per clock.
- Row `m` of `A` enters at cycle `m`; element `A[m][r]` is delayed `r` cycles (input skew), so PE(r, c) works on row `m = t - r - c` at cycle `t`.
- The bottom of column `c` produces `C[m][c]`; column `c` is delayed `3 - c` cycles (output deskew) so a full output row appears together with `out_valid`.
- Latency is `2N - 1 = 7` cycles; throughput is one output row per cycle. `M` rows take `M + 2N - 2 = M + 6` cycles: 6 cycles of fill (rows go in, no result yet), `M - 6` of stream (a row in and a result out every cycle, all 16 PEs busy) and 6 of drain. With 6 rows or fewer there is no stream phase.
- **Double-buffered weights:** every PE has an active weight and a shadow weight. The next tile's weights are loaded into the shadow registers while the current tile runs. The first row of each tile carries a `swap` flag that travels with the data, so each PE switches to the new weight exactly when that tile's first row reaches it.
- The next weights can be loaded once the bottom-right PE has swapped (6 cycles after a tile starts), so a tile must last at least `2N - 1 = 7` cycles; shorter tiles get bubble cycles.
- Single-buffered cycles = `tiles x (1 + M + 6)`. Double-buffered cycles = `1 + (tiles - 1) x max(M, 7) + M + 6`.

## Results

Verified by running `./run_all.sh`:

| Workload | Version | Array cycles | Speed-up vs 1 MAC/cycle | PE utilisation |
|---|---|---|---|---|
| 4x4 @ 4x4 (Python and RTL) | pipelined | 10 | 6.4x | 40.0% |
| 10x784 @ 784x1 | old, not pipelined | 9408 | 0.83x | 5.21% |
| 10x784 @ 784x1 | pipelined, single-buffered | 3332 | 2.35x | 14.71% |
| 10x784 @ 784x1 | pipelined, double-buffered | 1967 | 3.99x | 24.91% |
| 64x64 @ 64x64 | pipelined, single-buffered | 18176 | 14.42x | 90.14% |
| 64x64 @ 64x64 | pipelined, double-buffered | 16391 | 15.99x | 99.96% |

The RTL testbench runs 4 tests: fixed 4x4 (10 cycles), 12 signed rows (18), 3 tiles x 8 rows back to back (30), and 3 tiles x 4 rows that need bubbles (24). Each checks every value and the exact cycle count. Mutation checks: a PE that ignores the swap flag, and loading the next weights one cycle too early, both make the testbench FAIL.

The hardware tiling controller (`tiled_matmul.sv`) runs the whole multiply by itself. Its tests: 4x4x4 (12 cycles), 9x13x6 with padding (80), 3x5x7 with bubbles (32), 10x784x1 (1968) and 64x64x64 (16392). Every value of C is checked. The cycle counts equal the Python double-buffered model plus 1 cycle, the cycle in which the last result row is written into C memory. Mutation checks: always adding into C (never writing the first K tile), loading the next weights one cycle early, and not zero-padding A all make it FAIL.

Utilisation = useful MACs / (cycles x 16). The 10x784 @ 784x1 case is capped at 25% because `N = 1`: only one of the four PE columns has a real weight. Double buffering removes the per-tile load and drain, so it reaches 10/10 x 25% = about 24.9%. With a square 64x64 workload the double-buffered array is busy almost 100% of the time, close to the 16x maximum.

## Handwritten digits

Network: 64 pixels -> 32 hidden values (ReLU) -> 10 scores. Dataset: scikit-learn digits (1,797 images of 8x8 pixels), 1,437 for training and 360 only for testing. Weights are rounded to whole numbers from -127 to 127.

| Version | Correct | Accuracy |
|---|---:|---:|
| Trained network, decimal weights | 350/360 | 97.22% |
| Whole numbers, sequential loop (reference) | 350/360 | 97.22% |
| Whole numbers, Python array model | 350/360 | 97.22% |
| Whole numbers, SystemVerilog design | 350/360 | 97.22% |

| All 360 images | Loop cycles | Array cycles | Speed-up | Utilisation |
|---|---:|---:|---:|---:|
| Layer 1 (64x32) | 737,280 | 46,087 | 16.00x | 99.98% |
| Layer 2 (32x10) | 115,200 | 8,647 | 13.32x | 83.27% |
| Total | 852,480 | 54,734 | 15.58x | 97.34% |

Every score is identical in the loop, the array model and the RTL. The RTL takes 54,736 cycles (1 extra per layer). Sending one image at a time gives only 2.22x, because a tile lasts at least 7 cycles. Cycles cover the two matrix multiplies only.

## Circuit size (Yosys)

Measured by `./synth/run_yosys.sh` with Yosys 0.72, generic gates (no FPGA or chip library). `tiled_matmul` is synthesised with `MAX_M = MAX_K = MAX_N = 8`. Original = commit 2c99224.

| Design | Version | Flip-flops (bits) | Multipliers | Adders/subtractors | Logic cells | Total cells |
|---|---|---:|---:|---:|---:|---:|
| One 32-bit multiplier alone | reference | 0 | 1 | 0 | 2,959 | 2,959 |
| pe | original | 96 | 1 | 1 | 3,115 | 3,211 |
| pe | double-buffered | 129 | 1 | 1 | 3,145 | 3,274 |
| systolic_array (4x4) | original | 1,024 | 16 | 12 | 49,498 | 50,522 |
| systolic_array (4x4) | pipelined + double-buffered | 2,317 | 16 | 12 | 49,873 | 52,190 |
| tiled_matmul | current | 8,714 | 18 | 65 | 68,086 | 76,800 |

- The multiplier is 90.4% of a PE. Double buffering adds 33 flip-flops per PE (shadow weight + swap flag), 2.0% more cells.
- Inside `tiled_matmul`, with the memories split into their own module: memories 26.5% of cells, controller 8.6%, array 64.8%. That split run is 5.8% larger than the flattened total because Yosys cannot optimise across the split, so it is used only for the shares. Full tables: [synth/size_table.md](synth/size_table.md).
- Yosys's own reader rejects the unpacked array ports, so sv2v converts the RTL first. Both testbenches were run on the converted Verilog and all 9 tests passed with the same cycle counts.

## Status checklist

- [DONE] PE
- [DONE] 4x4 array
- [DONE] Control unit and tiling
- [DONE] Metrics
- [DONE] NumPy verification
- [DONE] SystemVerilog PE/array/testbench
- [DONE] SV self-check
- [DONE] Pipelined (skewed wavefront) schedule in Python and RTL
- [DONE] Double-buffered weights in Python and RTL (task A)
- [DONE] Tiling controller in hardware (task B)
- [DONE] Yosys synthesis numbers (task C)
- [DONE] Labelled waveform figures (task D)
- [DONE] Explainer page updated
- [DONE] Digit classifier from the proposal, in Python and on the RTL
- [DRAFT] Report: all 8 chapters written in [docs/report/Systolic_Array_Report.docx](docs/report/Systolic_Array_Report.docx) (also as PDF). Only the submission date is still to fill in.
- [NOT DONE] Viva prep

## Known limitations and anything not verified

- The hardware controller's memories are plain register arrays sized by parameters (the testbench uses 64 x 784 x 64). A real chip would use SRAM blocks; this is not modelled.
- A and W are written into the controller one word per cycle by the testbench; that loading time is not counted in `cycle_count`.
- Tiles shorter than 7 rows need bubble cycles before the next tile's weights can be loaded.
- RTL data paths are signed 32-bit; products and sums wrap on overflow (not saturated). Python uses unbounded integers.
- Only simulated in Icarus Verilog, and synthesised only to generic gates with Yosys. Nothing runs on an FPGA or chip, so there is no clock frequency, area or power figure; cell counts are used only to compare versions.
- The pipelined single-buffered RTL was never committed separately, so the size table compares the original version with the current one.
- Digit classifier: bias, ReLU and picking the largest score are not in the hardware. One train/test split of a small 8x8 dataset was used.
- No viva preparation yet.

## Remaining work for both teammates

- Read the whole report in [docs/report/](docs/report/), add the submission date, and hand it in.
- Viva practice. [synth/EXPLAINED.md](synth/EXPLAINED.md), [docs/figures/README.md](docs/figures/README.md) and the explainer page help with the circuit size, waveforms and design.
