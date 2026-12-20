# Waveform figures (task D)

| File | What it shows |
|---|---|
| [fig1_test1_first_result.png](fig1_test1_first_result.png) | Test 1: 4 rows go in (35-65 ns edges), results come out 95-125 ns. Latency 7 cycles; first result row **12 8 7 13** boxed. |
| [fig2_test2_fill_stream_drain.png](fig2_test2_fill_stream_drain.png) | Test 2: 12 signed rows. **Fill** (rows in, no result yet), **stream** (a row in and a result out every edge, all 16 PEs busy), **drain** (no new rows, last results leave). 18 cycles. |
| `raw/` | The same two views exactly as Surfer drew them, without labels. |

Both come from `systolic_array.vcd`, written by `./run_all.sh` (the array testbench).
The labels were added by `python3 docs/figures/label_figures.py`, which finds the
clock edges in each picture so every label sits at the right time.

## Grading Hall words for the figures

- `clk` is the **whistle**. Data is taken in on each rising edge.
- `in_valid` + `view_a0..3` = a student's **mark card** being handed in (one row of A).
- `out_valid` + `view_c0..3` = the **collection desk** handing out one finished
  **total sheet** (one row of C), all four columns at once thanks to the deskew.
- The gap between them is the time a card needs to pass all clerks: the
  **latency** of 2N - 1 = 7 whistles.

## How to make the same view yourself in VS Code (Surfer extension)

1. Run `./run_all.sh` so `systolic_array.vcd` is fresh.
2. In VS Code, open `systolic_array.vcd`. It opens in Surfer.
3. Press **Space** to open the command prompt and run these one by one:

   ```text
   variable_add systolic_array_tb.clk
   variable_add systolic_array_tb.in_valid
   variable_add systolic_array_tb.view_a0
   variable_add systolic_array_tb.view_a1
   variable_add systolic_array_tb.view_a2
   variable_add systolic_array_tb.view_a3
   variable_add systolic_array_tb.out_valid
   variable_add systolic_array_tb.view_c0
   variable_add systolic_array_tb.view_c1
   variable_add systolic_array_tb.view_c2
   variable_add systolic_array_tb.view_c3
   zoom_to 20000 140000
   ```

   (`zoom_to` takes picoseconds: 20000 to 140000 is 20 to 140 ns, Test 1.
   Use `zoom_to 150000 350000` for Test 2.)
4. To see signed decimal numbers instead of hex, run these two commands for each
   `view_` signal. Surfer names the signals a, b, c, ... in the order you added
   them, so `c` = view_a0 ... `f` = view_a3 and `h` = view_c0 ... `k` = view_c3:

   ```text
   item_focus c
   item_set_format Signed
   ```
5. To change the time axis to ns, use the unit drop-down in the toolbar.
