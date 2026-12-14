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

## Requirements and setup

- Python 3
- NumPy
- Icarus Verilog:

```bash
brew install icarus-verilog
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

Individual commands:

```bash
python3 test_systolic_array.py
python3 systolic_array.py
python3 control_unit.py
python3 metrics.py
iverilog -g2012 -s systolic_array_tb -o systolic_array_tb.out pe.sv systolic_array.sv systolic_array_tb.sv
vvp systolic_array_tb.out
iverilog -g2012 -s tiled_matmul_tb -o tiled_matmul_tb.out pe.sv systolic_array.sv tiled_matmul.sv tiled_matmul_tb.sv
vvp tiled_matmul_tb.out
```

## How to view waveforms

Open `systolic_array.vcd` in VS Code and install/use the **Surfer** extension.

## How the pipeline works

- PE(r, c) holds weight `W[r][c]`. Inputs move **east**, partial sums move **south**, one PE per clock.
- Row `m` of `A` enters at cycle `m`; element `A[m][r]` is delayed `r` cycles (input skew), so PE(r, c) works on row `m = t - r - c` at cycle `t`.
- The bottom of column `c` produces `C[m][c]`; column `c` is delayed `3 - c` cycles (output deskew) so a full output row appears together with `out_valid`.
- Latency is `2N - 1 = 7` cycles; throughput is one output row per cycle. `M` rows take `M + 2N - 2 = M + 6` cycles.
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
- [NOT DONE] Yosys synthesis numbers (task C)
- [NOT DONE] Waveform screenshot
- [NOT DONE] Report
- [NOT DONE] Viva prep

## Known limitations and anything not verified

- The hardware controller's memories are plain register arrays sized by parameters (the testbench uses 64 x 784 x 64). A real chip would use SRAM blocks; this is not modelled.
- A and W are written into the controller one word per cycle by the testbench; that loading time is not counted in `cycle_count`.
- Tiles shorter than 7 rows need bubble cycles before the next tile's weights can be loaded.
- RTL data paths are signed 32-bit; products and sums wrap on overflow (not saturated). Python uses unbounded integers.
- Only simulated in Icarus Verilog; not synthesised for an FPGA, so no clock frequency or area numbers.
- No waveform screenshot, final report or viva preparation yet.

## Remaining work for each teammate

### Zainab

- Review the verified implementation and run `./run_all.sh`.
- Complete the final report and viva preparation.
- Capture a waveform screenshot from `systolic_array.vcd` and add it to the report.

### Maryam

- Open [systolic_array_tb.sv](systolic_array_tb.sv) and explain the expected values and PASS/FAIL loop.
- Review the tile and utilization calculations.
- Review the final report and prepare the viva explanation.
