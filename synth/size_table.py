"""Build the circuit-size table from the JSON files written by run_yosys.sh.

Every number printed here is read from Yosys's own `stat -json` output.
The only arithmetic is adding counts together (and 16 x PE for the array).

Words used in the table:
  Flip-flops : 1-bit memory cells (Yosys types with DFF in the name).
               A 32-bit register is 32 flip-flops.
  Multipliers, adders : word-level $mul and $add/$sub cells, counted before
               Yosys breaks them into gates.
  Logic cells: every other gate after synthesis (AND, OR, XOR, MUX, ...).
"""

import json
import sys
from pathlib import Path

BUILD = Path(sys.argv[1])
MEM = sys.argv[2]


def load(name):
    with open(BUILD / f"{name}.json") as f:
        return json.load(f)


def is_ff(cell_type):
    return "DFF" in cell_type.upper()


def split_counts(by_type, module_names=()):
    """Return (flip-flops, logic cells) from a num_cells_by_type dict.

    $scopeinfo is only a name tag for debugging, not hardware, so it is
    skipped. Instances of our own modules (e.g. 16 x pe) are skipped too.
    """
    ff = logic = 0
    for cell_type, count in by_type.items():
        if cell_type == "$scopeinfo" or cell_type.lstrip("\\") in module_names:
            continue
        if is_ff(cell_type):
            ff += count
        else:
            logic += count
    return ff, logic


def word_counts(name):
    by_type = load(f"{name}_word")["design"]["num_cells_by_type"]
    muls = by_type.get("$mul", 0)
    adds = by_type.get("$add", 0) + by_type.get("$sub", 0)
    return muls, adds


def gate_counts(name):
    by_type = load(f"{name}_gate")["design"]["num_cells_by_type"]
    return split_counts(by_type)


def fmt(n):
    return f"{n:,}"


def module_name(full):
    """'$paramod\\systolic_array\\N=...' -> 'systolic_array', '\\pe' -> 'pe'."""
    name = full.lstrip("\\")
    if name.startswith("$paramod"):
        name = name.split("\\")[1]
    return name


def modules_by_name(data):
    return {module_name(k): v for k, v in data["modules"].items()}


def instance_count(module, child):
    for cell_type, count in module["num_cells_by_type"].items():
        if module_name(cell_type) == child:
            return count
    return 0


creator = load("pe_current_gate")["creator"].split(" (")[0]
print(f"Circuit size measured with {creator}, generic gates (`synth`), no FPGA library.")
print(f"tiled_matmul uses MAX_M = MAX_K = MAX_N = {MEM}.")
print()

# ---------------- Table 1: whole designs ----------------
print("### Whole designs (flattened)")
print()
print("| Design | Version | Flip-flops (bits) | Multipliers | Adders/subtractors | Logic cells | Total cells |")
print("|---|---|---:|---:|---:|---:|---:|")
rows = [
    ("Reference: one 32-bit multiplier alone", "-", "mul32_reference"),
    ("pe (one PE)", "original (2c99224)", "pe_original"),
    ("pe (one PE)", "current, double-buffered", "pe_current"),
    ("systolic_array (4x4)", "original (2c99224)", "array_original"),
    ("systolic_array (4x4)", "current, pipelined + double-buffered", "array_current"),
    ("tiled_matmul (whole accelerator)", "current", "tiled_matmul_current"),
]
for design, version, name in rows:
    muls, adds = word_counts(name)
    ff, logic = gate_counts(name)
    print(f"| {design} | {version} | {fmt(ff)} | {muls} | {adds} | {fmt(logic)} | {fmt(ff + logic)} |")
print()

# ---------------- Table 2: inside the array ----------------
arr = load("array_split_gate")
mods = modules_by_name(arr)
names = set(mods)
pe = mods["pe"]
array_local = mods["systolic_array"]
n_pe = instance_count(array_local, "pe")
pe_ff, pe_logic = split_counts(pe["num_cells_by_type"], names)
glue_ff, glue_logic = split_counts(array_local["num_cells_by_type"], names)
print("### Inside the current 4x4 array (PEs kept as separate modules)")
print()
print("| Part | Flip-flops (bits) | Logic cells |")
print("|---|---:|---:|")
print(f"| {n_pe} PEs ({fmt(pe_ff)} flip-flops + {fmt(pe_logic)} logic cells each) "
      f"| {fmt(n_pe * pe_ff)} | {fmt(n_pe * pe_logic)} |")
print(f"| Input skew, output deskew and valid pipeline | {fmt(glue_ff)} | {fmt(glue_logic)} |")
print(f"| **Total** | {fmt(n_pe * pe_ff + glue_ff)} | {fmt(n_pe * pe_logic + glue_logic)} |")
print()

# ---------------- Table 3: inside tiled_matmul ----------------
tm = load("tiled_matmul_split_gate")
mods = modules_by_name(tm)
names = set(mods)
mem_ff, mem_logic = split_counts(mods["tiled_matmul_memories"]["num_cells_by_type"], names)
ctl_ff, ctl_logic = split_counts(mods["tiled_matmul"]["num_cells_by_type"], names)
n_pe = instance_count(mods["systolic_array"], "pe")
pe_ff, pe_logic = split_counts(mods["pe"]["num_cells_by_type"], names)
glue_ff, glue_logic = split_counts(mods["systolic_array"]["num_cells_by_type"], names)
arr_ff, arr_logic = n_pe * pe_ff + glue_ff, n_pe * pe_logic + glue_logic
total_ff = mem_ff + ctl_ff + arr_ff
total_logic = mem_logic + ctl_logic + arr_logic
flat_ff, flat_logic = gate_counts("tiled_matmul_current")

print(f"### Inside tiled_matmul, memories reported separately (MAX = {MEM})")
print()
print("| Part | Flip-flops (bits) | Logic cells | Share of cells |")
print("|---|---:|---:|---:|")
for part, ff, logic in [
    (f"Memories a_mem, w_mem, c_mem (3 x {MEM}x{MEM} words of 32 bits, with read muxes)", mem_ff, mem_logic),
    ("Controller (state machine, counters, address and tag logic)", ctl_ff, ctl_logic),
    ("Systolic array (16 PEs + skew/deskew)", arr_ff, arr_logic),
]:
    share = 100 * (ff + logic) / (total_ff + total_logic)
    print(f"| {part} | {fmt(ff)} | {fmt(logic)} | {share:.1f}% |")
print(f"| **Total (split run)** | {fmt(total_ff)} | {fmt(total_logic)} | 100% |")
print()
print(f"The flattened run (table 1) gives {fmt(flat_ff + flat_logic)} cells; the split run gives "
      f"{fmt(total_ff + total_logic)}. The split run is larger because Yosys cannot optimise "
      f"across the extra module borders, so use table 1 for the total and this table for the "
      f"proportions.")
