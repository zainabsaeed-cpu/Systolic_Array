# 4x4 Systolic-Array Accelerator

## Project overview

A systolic array is a grid of processing elements that repeatedly pass data and partial sums to neighbouring PEs. This project implements a 4x4 weight-stationary-style array and its simple scheduling model in Python and SystemVerilog. The Python implementation checks integer matrix multiplication against NumPy, including a larger tiled example. The hardware testbench uses the same 4x4 input and weight matrices and self-checks the result.

## File guide

- [pe.py](pe.py): defines one Python processing element with a stored weight and MAC step.
- [systolic_array.py](systolic_array.py): creates 16 Python PEs and runs cycle-accurate 4x4 model tests.
- [control_unit.py](control_unit.py): loads 4x4 tiles, accumulates tiled results, and compares with NumPy.
- [metrics.py](metrics.py): calculates PE utilisation, sequential baseline cycles, and speed-up.
- [test_systolic_array.py](test_systolic_array.py): compares a small 4x4 Python result with NumPy.
- [pe.sv](pe.sv): defines the SystemVerilog processing-element register and MAC.
- [systolic_array.sv](systolic_array.sv): defines the 4x4 SystemVerilog grid.
- [systolic_array_tb.sv](systolic_array_tb.sv): provides inputs, expected values, a PASS/FAIL comparison, and waveform dump.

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
```

## How to view waveforms

Open `systolic_array.vcd` in VS Code and install/use the **Surfer** extension.

## Results

Verified by running the project:

- Small 4x4 Python/NumPy test: PASS
- Small 4x4 array cycle count: 16
- `10x784 × 784x1` NumPy comparison: PASS
- Tiled array cycle count: 9408
- PE utilisation: 5.21%
- Sequential baseline: 7840 MAC cycles
- Speed-up: 7840 / 9408 = 0.8333x

For utilisation, the control unit counts useful MAC operations and divides them by all available PE slots across all cycle counts. A 4x4 array has 16 PE slots per cycle. The tiled example needs 7840 useful MAC operations, while the model has 9408 total array cycles x 16 slots = 150528 available slots, giving `7840 / 150528 x 100 = 5.21%`. Most slots are unused because the model currently counts 16 cycles for every 4x4 tile, including padded and small edge tiles.

The 7840-cycle baseline is simply `10 x 784 x 1`; one MAC is counted per multiplication and addition pair. A speed-up below 1.0000x means this Python scheduling model is slower than a sequential count, not faster.

## Status checklist

- [DONE] PE
- [DONE] 4x4 array
- [DONE] Control unit and tiling
- [DONE] Metrics
- [DONE] NumPy verification
- [DONE] SystemVerilog PE/array/testbench
- [DONE] SV self-check
- [NOT DONE] Waveform screenshot
- [NOT DONE] Report
- [NOT DONE] Viva prep

## Known limitations and anything not verified

- The Python array model is a functional cycle model, not a transistor-level or RTL timing model.
- The `run_all.sh` script reports actual pass/fail results and requires Icarus Verilog.
- I have not taken or committed a waveform screenshot.
- I have not written the final report or prepared the viva orally.

## Remaining work for each teammate

### Zainab

- Review the verified implementation and run `./run_all.sh`.
- Complete the final report and viva preparation.
- Capture a waveform screenshot from `systolic_array.vcd` and add it to the report.

### Maryam

- Open [systolic_array_tb.sv](systolic_array_tb.sv) and explain the expected values and PASS/FAIL loop.
- Review the tile and utilization calculations.
- Review the final report and prepare the viva explanation.
