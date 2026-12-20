#!/usr/bin/env bash
# Task C: measure circuit size with Yosys (no FPGA, no chip).
#
# What it does:
#   1. sv2v translates our SystemVerilog into plain Verilog, because Yosys's
#      own reader rejects array ports like  weights_in [0:N*N-1].
#      The .sv files are not changed; the translation goes into synth/build/.
#   2. Yosys turns each design into generic gates and counts them:
#        - word level : multipliers ($mul) and adders ($add, $sub)
#        - gate level : flip-flops (1 per bit) and logic gates
#   3. synth/size_table.py reads Yosys's JSON counts and prints the table.
#
# Designs measured:
#   current  = this folder (pipelined, double-buffered)
#   original = commit 2c99224 (first version, not pipelined)
#   tiled_matmul is synthesised with MAX_M = MAX_K = MAX_N = 8 (memories of
#   8x8 words), because its memories are made of flip-flops and grow fast.
#
# Usage:  ./synth/run_yosys.sh

set -eu

SYNTH_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(dirname "$SYNTH_DIR")"
BUILD="$SYNTH_DIR/build"
MEM=8   # MAX_M, MAX_K and MAX_N for tiled_matmul

for tool in sv2v yosys python3 git; do
    command -v "$tool" >/dev/null 2>&1 || { echo "FAIL: $tool is not installed"; exit 1; }
done

rm -rf "$BUILD"
mkdir -p "$BUILD"
cd "$PROJECT_DIR"

echo "=== 1. Translating SystemVerilog to Verilog with sv2v ==="
sv2v pe.sv systolic_array.sv tiled_matmul.sv > "$BUILD/current.v"
git show 2c99224:pe.sv             > "$BUILD/original_pe.sv"
git show 2c99224:systolic_array.sv > "$BUILD/original_systolic_array.sv"
sv2v "$BUILD/original_pe.sv" "$BUILD/original_systolic_array.sv" > "$BUILD/original.v"
# Reference: one 32-bit multiplier on its own (same width as in the PE),
# to see how much of a PE is just the multiplier.
cat > "$BUILD/mul32.v" <<'VERILOG'
module mul32 (input signed [31:0] a, input signed [31:0] b, output signed [31:0] y);
    assign y = a * b;
endmodule
VERILOG
echo "current.v and original.v written to synth/build/"

# run_yosys <name> <verilog file> <top module> [extra commands before synthesis]
#   <name>_word.json : word-level counts (whole design flattened)
#   <name>_gate.json : gate-level counts (whole design flattened)
run_yosys() {
    name="$1"; file="$2"; top="$3"; extra="${4:-}"
    echo "--- $name (top module: $top) ---"
    yosys -q -l "$BUILD/${name}.log" -p "
        read_verilog $file
        $extra
        hierarchy -check -top $top
        proc; flatten; opt; wreduce; opt_clean
        tee -q -o $BUILD/${name}_word.json stat -json
        synth -flatten -top $top
        tee -q -o $BUILD/${name}_gate.json stat -json
    " >/dev/null 2>>"$BUILD/warnings.txt" || { echo "FAIL: see synth/build/${name}.log"; exit 1; }
}

echo
echo "=== 2. Synthesising with Yosys (this takes about a minute) ==="
echo "(Yosys warnings go to synth/build/warnings.txt. The expected ones only say"
echo " that small arrays such as the skew buffers are built from registers.)"
run_yosys mul32_reference      "$BUILD/mul32.v"    mul32
run_yosys pe_current           "$BUILD/current.v"  pe
run_yosys pe_original          "$BUILD/original.v" pe
run_yosys array_current        "$BUILD/current.v"  systolic_array
run_yosys array_original       "$BUILD/original.v" systolic_array
run_yosys tiled_matmul_current "$BUILD/current.v"  tiled_matmul \
    "chparam -set MAX_M $MEM -set MAX_K $MEM -set MAX_N $MEM tiled_matmul"

# Breakdown of tiled_matmul into memories / controller / array.
# Memories are turned into flip-flops and read multiplexers first (memory_map),
# then everything that came from a_mem, w_mem or c_mem is moved into its own
# module "tiled_matmul_memories". The array and PEs stay separate modules.
# Yosys cannot optimise across these module borders, so this total is a bit
# larger than the flattened total above: the breakdown is approximate.
echo "--- tiled_matmul breakdown (memories split out) ---"
yosys -q -l "$BUILD/tiled_matmul_split.log" -p "
    read_verilog $BUILD/current.v
    chparam -set MAX_M $MEM -set MAX_K $MEM -set MAX_N $MEM tiled_matmul
    synth -top tiled_matmul -run :fine
    opt -fast -full
    memory_map
    opt -full
    select -set memcells tiled_matmul/c:\$memory* tiled_matmul/c:\$memory* %co2 tiled_matmul/t:\$*dff* %i %u
    setattr -set submod \"memories\" @memcells
    submod
    synth -top tiled_matmul -run fine:
    tee -q -o $BUILD/tiled_matmul_split_gate.json stat -json
" >/dev/null 2>>"$BUILD/warnings.txt" || { echo "FAIL: see synth/build/tiled_matmul_split.log"; exit 1; }

# Same for the array: keep each PE as its own module, so the skew, deskew and
# valid registers around the PEs can be counted on their own.
echo "--- systolic_array breakdown (PEs kept separate) ---"
yosys -q -l "$BUILD/array_split.log" -p "
    read_verilog $BUILD/current.v
    hierarchy -check -top systolic_array
    synth -top systolic_array
    tee -q -o $BUILD/array_split_gate.json stat -json
" >/dev/null 2>>"$BUILD/warnings.txt" || { echo "FAIL: see synth/build/array_split.log"; exit 1; }

echo
echo "=== 3. Size table ==="
python3 "$SYNTH_DIR/size_table.py" "$BUILD" "$MEM" | tee "$SYNTH_DIR/size_table.md"
echo
echo "Table saved to synth/size_table.md; Yosys logs are in synth/build/."
