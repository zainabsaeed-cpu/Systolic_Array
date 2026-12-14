`timescale 1ns/1ps

// Self-checking testbench for the pipelined, double-buffered systolic array.
//   Test 1: the same 4x4 matrices as the Python test (hard-coded answer).
//   Test 2: 12 rows of signed pseudo-random values in one tile.
//   Test 3: 3 tiles x 8 rows with different weights, back to back with no
//           gaps (the next weights load while the current tile runs).
//   Test 4: 3 tiles x 4 rows: tiles shorter than 2N-1 = 7 rows need bubbles.
// Each test also checks the exact cycle count from first input to last
// output:  (tiles - 1) * max(rows, 2N-1) + rows + 2N - 2.
module systolic_array_tb;
    localparam int N = 4;
    localparam int MAX_TILES = 3;
    localparam int MAX_ROWS = 16;
    localparam int MIN_PERIOD = 2 * N - 1;   // 7

    logic clk = 0;
    logic rst = 0;
    logic load_weights = 0;
    logic in_valid = 0;
    logic in_swap = 0;
    logic out_valid;
    logic signed [31:0] weights_in [0:N*N-1];
    logic signed [31:0] a_row_in   [0:N-1];
    logic signed [31:0] c_row_out  [0:N-1];

    // Test data, per tile
    logic signed [31:0] A        [0:MAX_TILES-1][0:MAX_ROWS-1][0:N-1];
    logic signed [31:0] W        [0:MAX_TILES-1][0:N-1][0:N-1];
    logic signed [31:0] expected [0:MAX_TILES-1][0:MAX_ROWS-1][0:N-1];
    // Output rows in the order they come out
    logic signed [31:0] result   [0:MAX_TILES*MAX_ROWS-1][0:N-1];

    integer tiles;
    integer rows;
    integer cycle = 0;
    integer first_cycle;
    integer last_cycle;
    integer out_count;
    integer total_errors = 0;
    logic [31:0] lcg = 32'd339;   // simple deterministic random generator

    systolic_array #(.N(N)) dut (
        .clk(clk),
        .rst(rst),
        .load_weights(load_weights),
        .weights_in(weights_in),
        .in_valid(in_valid),
        .in_swap(in_swap),
        .a_row_in(a_row_in),
        .out_valid(out_valid),
        .c_row_out(c_row_out)
    );

    always #5 clk = ~clk;

    // Plain copies of the input and output rows, only for the waveform
    // viewer (the simulator does not record array signals in the VCD).
    wire signed [31:0] view_a0 = a_row_in[0];
    wire signed [31:0] view_a1 = a_row_in[1];
    wire signed [31:0] view_a2 = a_row_in[2];
    wire signed [31:0] view_a3 = a_row_in[3];
    wire signed [31:0] view_c0 = c_row_out[0];
    wire signed [31:0] view_c1 = c_row_out[1];
    wire signed [31:0] view_c2 = c_row_out[2];
    wire signed [31:0] view_c3 = c_row_out[3];

    // Output monitor: store a result row whenever out_valid is high.
    always @(posedge clk) begin
        if (out_valid && out_count < MAX_TILES*MAX_ROWS) begin
            for (int j = 0; j < N; j++)
                result[out_count][j] = c_row_out[j];
            out_count = out_count + 1;
            last_cycle = cycle;
        end
        cycle = cycle + 1;
    end

    // Returns a value in -8..7
    function automatic logic signed [31:0] next_rand();
        lcg = lcg * 32'd1103515245 + 32'd12345;
        return $signed({28'b0, lcg[19:16]}) - 8;
    endfunction

    // Helpers to fill one row of the test matrices of tile 0.
    task automatic set_row_W(input int r, input int v0, v1, v2, v3);
        W[0][r][0] = v0; W[0][r][1] = v1; W[0][r][2] = v2; W[0][r][3] = v3;
    endtask
    task automatic set_row_A(input int r, input int v0, v1, v2, v3);
        A[0][r][0] = v0; A[0][r][1] = v1; A[0][r][2] = v2; A[0][r][3] = v3;
    endtask
    task automatic set_row_expected(input int r, input int v0, v1, v2, v3);
        expected[0][r][0] = v0; expected[0][r][1] = v1;
        expected[0][r][2] = v2; expected[0][r][3] = v3;
    endtask

    // Fill every tile with random weights and inputs.
    task automatic fill_random();
        for (int t = 0; t < tiles; t++) begin
            for (int r = 0; r < N; r++)
                for (int c = 0; c < N; c++)
                    W[t][r][c] = next_rand();
            for (int m = 0; m < rows; m++)
                for (int k = 0; k < N; k++)
                    A[t][m][k] = next_rand();
        end
    endtask

    // Reference model: expected[t] = A[t] @ W[t]
    task automatic compute_expected();
        for (int t = 0; t < tiles; t++)
            for (int m = 0; m < rows; m++)
                for (int n = 0; n < N; n++) begin
                    expected[t][m][n] = 0;
                    for (int k = 0; k < N; k++)
                        expected[t][m][n] += A[t][m][k] * W[t][k][n];
                end
    endtask

    task automatic put_weights(input int t);
        for (int r = 0; r < N; r++)
            for (int c = 0; c < N; c++)
                weights_in[r*N + c] = W[t][r][c];
    endtask

    // Load the first tile's weights, then stream every tile back to back.
    task automatic run_test(input string name);
        integer errors;
        integer timeout;
        integer cycles_used;
        integer period;
        integer slots;
        integer t;
        integer m;
        integer want;

        period = (rows > MIN_PERIOD) ? rows : MIN_PERIOD;
        slots  = (tiles - 1) * period + rows;

        // 1) Load tile 0's weights into the shadow registers.
        @(negedge clk);
        put_weights(0);
        load_weights = 1;
        @(negedge clk);
        load_weights = 0;
        out_count = 0;

        // 2) One input slot per cycle. Slot s belongs to tile s / period,
        //    row s % period; rows past the end of a short tile are bubbles.
        first_cycle = cycle;
        for (int s = 0; s < slots; s++) begin
            t = s / period;
            m = s % period;
            if (m < rows) begin
                for (int k = 0; k < N; k++)
                    a_row_in[k] = A[t][m][k];
                in_valid = 1;
                in_swap  = (m == 0);
            end else begin
                for (int k = 0; k < N; k++)
                    a_row_in[k] = 0;
                in_valid = 0;
                in_swap  = 0;
            end

            // Next tile's weights: once the last PE has swapped (2N-2 later).
            if (t + 1 < tiles && m == 2*N - 2) begin
                put_weights(t + 1);
                load_weights = 1;
            end else begin
                load_weights = 0;
            end
            @(negedge clk);
        end
        in_valid = 0;
        in_swap = 0;
        load_weights = 0;
        for (int k = 0; k < N; k++)
            a_row_in[k] = 0;

        // 3) Wait for every output row.
        timeout = 0;
        while (out_count < tiles * rows && timeout < 200) begin
            @(negedge clk);
            timeout = timeout + 1;
        end

        // 4) Compare, in output order.
        errors = 0;
        for (int q = 0; q < tiles * rows; q++)
            for (int n = 0; n < N; n++)
                if (result[q][n] !== expected[q / rows][q % rows][n]) begin
                    errors = errors + 1;
                    $display("  Mismatch tile %0d row %0d col %0d: got %0d, expected %0d",
                             q / rows, q % rows, n, result[q][n],
                             expected[q / rows][q % rows][n]);
                end

        if (out_count != tiles * rows) begin
            errors = errors + 1;
            $display("  Only %0d of %0d output rows arrived", out_count, tiles * rows);
        end

        cycles_used = last_cycle - first_cycle;
        want = slots + 2*N - 2;
        if (cycles_used != want) begin
            errors = errors + 1;
            $display("  Cycle count %0d, expected %0d", cycles_used, want);
        end

        $display("%s: %0d tile(s) x %0d rows in %0d cycles -> %s",
                 name, tiles, rows, cycles_used, errors == 0 ? "PASS" : "FAIL");
        total_errors = total_errors + errors;
    endtask

    initial begin
        $dumpfile("systolic_array.vcd");
        $dumpvars(0, systolic_array_tb);

        for (int k = 0; k < N; k++) a_row_in[k] = 0;
        for (int i = 0; i < N*N; i++) weights_in[i] = 0;

        rst = 1;
        repeat (2) @(posedge clk);
        #1 rst = 0;

        // ---------------- Test 1: same matrices as the Python test ----------------
        tiles = 1;
        rows = 4;
        set_row_W(0, 1, 2, 0, 1);
        set_row_W(1, 0, 1, 2, 1);
        set_row_W(2, 1, 0, 1, 2);
        set_row_W(3, 2, 1, 0, 1);
        set_row_A(0, 1, 2, 3, 4);
        set_row_A(1, 2, 0, 1, 3);
        set_row_A(2, 1, 1, 2, 0);
        set_row_A(3, 3, 2, 1, 1);
        // Hard-coded answer (independent of the reference model).
        set_row_expected(0, 12, 8, 7, 13);
        set_row_expected(1, 9, 7, 1, 7);
        set_row_expected(2, 3, 3, 4, 6);
        set_row_expected(3, 6, 9, 5, 8);
        run_test("Test 1 (4x4 fixed)");

        $display("Result:");
        for (int r = 0; r < rows; r++)
            $display("%0d %0d %0d %0d",
                     result[r][0], result[r][1], result[r][2], result[r][3]);

        // ---------------- Test 2: one tile, 12 signed random rows ----------------
        tiles = 1;
        rows = 12;
        fill_random();
        compute_expected();
        run_test("Test 2 (12 signed rows)");

        // ---------------- Test 3: 3 tiles back to back, no gaps ----------------
        tiles = 3;
        rows = 8;
        fill_random();
        compute_expected();
        run_test("Test 3 (double-buffered, back to back)");

        // ---------------- Test 4: short tiles need bubbles ----------------
        tiles = 3;
        rows = 4;
        fill_random();
        compute_expected();
        run_test("Test 4 (short tiles with bubbles)");

        if (total_errors == 0)
            $display("SystemVerilog pipelined check: PASS");
        else
            $display("SystemVerilog pipelined check: FAIL (%0d errors)", total_errors);

        $display("Waveform file: systolic_array.vcd");
        $finish;
    end
endmodule
