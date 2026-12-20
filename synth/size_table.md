Circuit size measured with Yosys 0.72+post, generic gates (`synth`), no FPGA library.
tiled_matmul uses MAX_M = MAX_K = MAX_N = 8.

### Whole designs (flattened)

| Design | Version | Flip-flops (bits) | Multipliers | Adders/subtractors | Logic cells | Total cells |
|---|---|---:|---:|---:|---:|---:|
| Reference: one 32-bit multiplier alone | - | 0 | 1 | 0 | 2,959 | 2,959 |
| pe (one PE) | original (2c99224) | 96 | 1 | 1 | 3,115 | 3,211 |
| pe (one PE) | current, double-buffered | 129 | 1 | 1 | 3,145 | 3,274 |
| systolic_array (4x4) | original (2c99224) | 1,024 | 16 | 12 | 49,498 | 50,522 |
| systolic_array (4x4) | current, pipelined + double-buffered | 2,317 | 16 | 12 | 49,873 | 52,190 |
| tiled_matmul (whole accelerator) | current | 8,714 | 18 | 65 | 68,086 | 76,800 |

### Inside the current 4x4 array (PEs kept as separate modules)

| Part | Flip-flops (bits) | Logic cells |
|---|---:|---:|
| 16 PEs (129 flip-flops + 3,145 logic cells each) | 2,064 | 50,320 |
| Input skew, output deskew and valid pipeline | 394 | 34 |
| **Total** | 2,458 | 50,354 |

### Inside tiled_matmul, memories reported separately (MAX = 8)

| Part | Flip-flops (bits) | Logic cells | Share of cells |
|---|---:|---:|---:|
| Memories a_mem, w_mem, c_mem (3 x 8x8 words of 32 bits, with read muxes) | 6,144 | 15,456 | 26.5% |
| Controller (state machine, counters, address and tag logic) | 253 | 6,790 | 8.6% |
| Systolic array (16 PEs + skew/deskew) | 2,458 | 50,354 | 64.8% |
| **Total (split run)** | 8,855 | 72,600 | 100% |

The flattened run (table 1) gives 76,800 cells; the split run gives 81,455. The split run is larger because Yosys cannot optimise across the extra module borders, so use table 1 for the total and this table for the proportions.
