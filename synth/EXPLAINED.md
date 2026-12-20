# Task C explained: how big is our circuit?

For Maryam (and Zainab). Every number here comes from running `./synth/run_yosys.sh`
on 20 Dec 2026 with Yosys 0.72. The full table is in [size_table.md](size_table.md).

## 1. The idea in Grading Hall words

Until now we only **timed** the hall: how many whistles a job takes.
Task C **counts the furniture**: how much equipment the hall needs.

- **Yosys is the architect.** It reads our written rules for the hall (the RTL)
  and draws the floor plan: a list of every basic part needed.
- **Flip-flops are slots that remember a value from one whistle to the next.**
  Each slot holds 1 bit, so one 32-bit number needs 32 flip-flops.
  The clerk's sticky notes, the mark card being passed right and the total sheet
  being passed down are all stored in flip-flops.
- **Multipliers and adders are the clerk's calculator.**
- **Logic cells are the small decision gates** (AND, OR, XOR, MUX). A MUX is a
  switch, for example "use the shadow note if the switch-now flag is up".
  The calculators are made of thousands of these gates.
- **Memories are the manager's filing cabinets** (A, W and C). In our design they
  are made of flip-flops too, so they get big very fast.

| Story | Real term |
|---|---|
| Architect drawing the floor plan | Synthesis with Yosys |
| Slot that remembers between whistles | Flip-flop (DFF), 1 bit each |
| Calculator | Multiplier (`$mul`), adder (`$add`) |
| Decision gates | Logic cells (`$_AND_`, `$_XOR_`, `$_MUX_`, ...) |
| Filing cabinets | `a_mem`, `w_mem`, `c_mem` register arrays |

## 2. How the script works

```bash
./synth/run_yosys.sh
```

1. **sv2v** translates our `.sv` files into plain Verilog. Yosys's own reader
   rejects ports like `weights_in [0:N*N-1]` (a stack of 16 numbers on one port).
   sv2v rewrites that as one 512-bit bundle. The design does exactly the same
   thing: we ran both testbenches on the translated code and all 9 tests passed
   with the same cycle counts.
2. **Yosys** synthesises each design twice:
   - *word level*: counts whole multipliers and adders;
   - *gate level*: breaks everything into flip-flops and basic gates and counts them.
3. **size_table.py** reads Yosys's JSON output and prints the tables.

We also synthesise the **original version** (commit 2c99224) to compare.
The pipelined single-buffered version was never saved separately, so it is
not in the table.

## 3. What the numbers say

### One clerk (PE)

| | Original | Current (double-buffered) |
|---|---:|---:|
| Flip-flops | 96 | 129 |
| Total cells | 3,211 | 3,274 |

- Original: 3 registers x 32 bits = 96 (weight, input passed on, partial sum).
- Current: 4 x 32 + 1 = 129 (active weight, **shadow weight**, input passed on,
  partial sum, plus the 1-bit **swap flag**).
- So double buffering costs **33 flip-flops and 63 cells per PE, only 2.0% more.**
- **The multiplier is almost the whole PE.** A 32-bit multiplier alone is
  2,959 cells, which is 90.4% of the PE's 3,274.

### The 4x4 array

| | Original | Current |
|---|---:|---:|
| Multipliers | 16 | 16 |
| Adders | 12 | 12 |
| Flip-flops | 1,024 | 2,317 |
| Total cells | 50,522 | 52,190 |

- **16 multipliers**, one per clerk.
- **12 adders, not 16**: the top row always adds 0 (nothing comes from above),
  so Yosys removes those 4 adders.
- The current array has 2.26x more flip-flops. The extra slots are the shadow
  weights, the skew buffers (staggered starts), the deskew buffers (collection
  desk) and the valid pipeline. But the **total grows only 3.3%** (1,668 cells),
  because the multipliers dominate. For that we got 0.83x -> 3.99x speed-up on
  10x784 and 15.99x on 64x64.
- Skew, deskew and valid together are only 394 flip-flops and 34 logic cells.
- Why 2,317 here but 2,458 in the second table? When the design is flattened
  (all in one piece), Yosys deletes flip-flops nobody reads, such as the
  "pass the mark card right" register of the 4 right-hand PEs, and merges copies
  that always hold the same value (the swap flag delayed by the same amount).

### The whole accelerator (tiled_matmul), MAX_M = MAX_K = MAX_N = 8

Total: **76,800 cells, 8,714 flip-flops, 18 multipliers.**

| Part | Share of cells |
|---|---:|
| Memories (A, W, C: 3 x 64 words x 32 bits = 6,144 flip-flops + read switches) | 26.5% |
| Controller (manager: states, counters, addresses, tags) | 8.6% |
| Systolic array (16 PEs) | 64.8% |

- The 2 extra multipliers are in one line of the controller:
  `total_rows = m_dim * k_tiles * n_tiles`, used only to know when DRAIN ends.
  A counter could replace them (possible future work).
- **The memories here are tiny (8x8).** The testbench uses much bigger ones
  (64 x 784 x 64). Made of flip-flops, those would dwarf everything else.
  A real chip would use SRAM blocks, which are much denser.
- The share table comes from a second run where the memories are cut out into
  their own module. Yosys cannot optimise across that cut, so that run is
  81,455 cells instead of 76,800. Use 76,800 as the total and the table only
  for the shares.

## 4. What this does NOT tell us (say this in the viva)

- **Cells are not area.** Yosys used generic gates, not a real chip or FPGA
  library, so we have no mm², LUT count, clock speed or power figure.
- Memories are flip-flops, not SRAM, so the memory cost is much higher than on
  a real chip.
- Cell counts are a fair way to **compare versions** of our own design, which is
  how we use them.

## 5. Likely viva questions

- *What does Yosys do?* It turns our RTL into a netlist of basic gates and
  flip-flops and counts them. It does not run the design.
- *Why sv2v?* Yosys's own reader doesn't support unpacked array ports. sv2v
  changes only the spelling, not the behaviour, and the tests still pass.
- *What did double buffering cost?* 33 flip-flops per PE (shadow weight + swap
  flag), 2.0% more cells per PE. For the whole array, pipelining and double
  buffering together cost 3.3% more cells than the original, and cut the
  10x784 job from 9408 to 1967 cycles.
- *What is the biggest part?* The 16 multipliers: one is 90% of a PE.
