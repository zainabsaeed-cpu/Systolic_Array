`timescale 1ns/1ps

// Self-checking testbench for the hardware tiling controller (tiled_matmul).
// The testbench only writes A and W into memory, pulses start and waits for
// done. The controller does all the tiling, streaming and accumulation.
//
//   Test 1: 4x4 @ 4x4, the fixed matrices from the Python test
//   Test 2: 9x13 @ 13x6  (K and N not multiples of 4 -> zero padding)
//   Test 3: 3x5 @ 5x7    (M < 7 -> bubbles between tiles)
//   Test 4: 10x784 @ 784x1, same data as Python Example 1
//   Test 5: 64x64 @ 64x64, random signed values
//
// Each test checks every value of C against a reference computed here, and
// checks the cycle count against the Python model's formula
//   1 + (tiles - 1) * max(M, 7) + M + 6
// plus 1 cycle for writing the last result row into C memory.
module tiled_matmul_tb;
    localparam int N     = 4;
    localparam int MAX_M = 64;
    localparam int MAX_K = 784;
    localparam int MAX_N = 64;

    logic clk = 0;
    logic rst = 0;
    logic wr_en = 0;
    logic wr_sel = 0;
    logic [31:0] wr_addr = 0;
    logic signed [31:0] wr_data = 0;
    logic [31:0] rd_addr = 0;
    logic signed [31:0] rd_data;
    logic [15:0] m_dim = 0, k_dim = 0, n_dim = 0;
    logic start = 0;
    logic busy, done;
    logic [31:0] cycle_count;

    // Test matrices and reference answer (same addressing as the DUT)
    logic signed [31:0] A   [0:MAX_M*MAX_K-1];
    logic signed [31:0] W   [0:MAX_K*MAX_N-1];
    logic signed [31:0] ref_c [0:MAX_M*MAX_N-1];

    integer total_errors = 0;
    logic [31:0] lcg = 32'd339;

    tiled_matmul #(.N(N), .MAX_M(MAX_M), .MAX_K(MAX_K), .MAX_N(MAX_N)) dut (
        .clk(clk), .rst(rst),
        .wr_en(wr_en), .wr_sel(wr_sel), .wr_addr(wr_addr), .wr_data(wr_data),
        .rd_addr(rd_addr), .rd_data(rd_data),
        .m_dim(m_dim), .k_dim(k_dim), .n_dim(n_dim),
        .start(start), .busy(busy), .done(done), .cycle_count(cycle_count)
    );

    always #5 clk = ~clk;

    // Returns a value in -8..7
    function automatic logic signed [31:0] next_rand();
        lcg = lcg * 32'd1103515245 + 32'd12345;
        return $signed({28'b0, lcg[19:16]}) - 8;
    endfunction

    task automatic fill_random(input int m, input int k, input int n);
        for (int i = 0; i < m; i++)
            for (int j = 0; j < k; j++)
                A[i*MAX_K + j] = next_rand();
        for (int i = 0; i < k; i++)
            for (int j = 0; j < n; j++)
                W[i*MAX_N + j] = next_rand();
    endtask

    // Write A and W into the DUT's memories, one word per cycle.
    task automatic write_memories(input int m, input int k, input int n);
        for (int i = 0; i < m; i++)
            for (int j = 0; j < k; j++) begin
                @(negedge clk);
                wr_en = 1; wr_sel = 0; wr_addr = i*MAX_K + j; wr_data = A[i*MAX_K + j];
            end
        for (int i = 0; i < k; i++)
            for (int j = 0; j < n; j++) begin
                @(negedge clk);
                wr_en = 1; wr_sel = 1; wr_addr = i*MAX_N + j; wr_data = W[i*MAX_N + j];
            end
        @(negedge clk);
        wr_en = 0;
    endtask

    task automatic run_test(input string name, input int m, input int k, input int n);
        integer errors;
        integer tiles;
        integer period;
        integer want_cycles;
        integer timeout;
        logic signed [31:0] sum;

        // Reference answer
        for (int i = 0; i < m; i++)
            for (int j = 0; j < n; j++) begin
                sum = 0;
                for (int x = 0; x < k; x++)
                    sum += A[i*MAX_K + x] * W[x*MAX_N + j];
                ref_c[i*MAX_N + j] = sum;
            end

        write_memories(m, k, n);

        // Start the job
        @(negedge clk);
        m_dim = m; k_dim = k; n_dim = n;
        start = 1;
        @(negedge clk);
        start = 0;

        timeout = 0;
        while (!done && timeout < 100000) begin
            @(negedge clk);
            timeout = timeout + 1;
        end

        // Compare every value of C
        errors = 0;
        if (!done) begin
            errors = errors + 1;
            $display("  Timed out waiting for done");
        end
        for (int i = 0; i < m; i++)
            for (int j = 0; j < n; j++) begin
                rd_addr = i*MAX_N + j;
                #1;
                if (rd_data !== ref_c[i*MAX_N + j]) begin
                    errors = errors + 1;
                    if (errors <= 5)
                        $display("  Mismatch C[%0d][%0d]: got %0d, expected %0d",
                                 i, j, rd_data, ref_c[i*MAX_N + j]);
                end
            end

        // Compare the cycle count with the Python model (+1 for the C write)
        tiles  = ((k + N - 1) / N) * ((n + N - 1) / N);
        period = (m > 2*N - 1) ? m : 2*N - 1;
        want_cycles = 1 + (tiles - 1) * period + m + 2*N - 2 + 1;
        if (cycle_count != want_cycles) begin
            errors = errors + 1;
            $display("  Cycle count %0d, expected %0d", cycle_count, want_cycles);
        end

        $display("%s: %0dx%0d @ %0dx%0d, %0d tiles, %0d cycles -> %s",
                 name, m, k, k, n, tiles, cycle_count, errors == 0 ? "PASS" : "FAIL");
        total_errors = total_errors + errors;
    endtask

    initial begin
        $dumpfile("tiled_matmul.vcd");
        $dumpvars(1, tiled_matmul_tb);   // top level only: the big tests are long
        $dumpvars(1, dut);

        rst = 1;
        repeat (2) @(posedge clk);
        #1 rst = 0;

        // ---------------- Test 1: fixed 4x4 ----------------
        A[0*MAX_K+0]=1; A[0*MAX_K+1]=2; A[0*MAX_K+2]=3; A[0*MAX_K+3]=4;
        A[1*MAX_K+0]=2; A[1*MAX_K+1]=0; A[1*MAX_K+2]=1; A[1*MAX_K+3]=3;
        A[2*MAX_K+0]=1; A[2*MAX_K+1]=1; A[2*MAX_K+2]=2; A[2*MAX_K+3]=0;
        A[3*MAX_K+0]=3; A[3*MAX_K+1]=2; A[3*MAX_K+2]=1; A[3*MAX_K+3]=1;
        W[0*MAX_N+0]=1; W[0*MAX_N+1]=2; W[0*MAX_N+2]=0; W[0*MAX_N+3]=1;
        W[1*MAX_N+0]=0; W[1*MAX_N+1]=1; W[1*MAX_N+2]=2; W[1*MAX_N+3]=1;
        W[2*MAX_N+0]=1; W[2*MAX_N+1]=0; W[2*MAX_N+2]=1; W[2*MAX_N+3]=2;
        W[3*MAX_N+0]=2; W[3*MAX_N+1]=1; W[3*MAX_N+2]=0; W[3*MAX_N+3]=1;
        run_test("Test 1 (fixed 4x4)", 4, 4, 4);
        // Hard-coded answer, independent of the reference loop above
        rd_addr = 0*MAX_N + 3; #1;
        if (rd_data !== 13) begin
            total_errors = total_errors + 1;
            $display("  C[0][3] should be 13, got %0d", rd_data);
        end
        rd_addr = 3*MAX_N + 1; #1;
        if (rd_data !== 9) begin
            total_errors = total_errors + 1;
            $display("  C[3][1] should be 9, got %0d", rd_data);
        end

        // ---------------- Test 2: odd shapes, zero padding ----------------
        fill_random(9, 13, 6);
        run_test("Test 2 (padding)", 9, 13, 6);

        // ---------------- Test 3: few rows, bubbles ----------------
        fill_random(3, 5, 7);
        run_test("Test 3 (bubbles)", 3, 5, 7);

        // ---------------- Test 4: Python Example 1 ----------------
        for (int i = 0; i < 10; i++)
            for (int j = 0; j < 784; j++)
                A[i*MAX_K + j] = (i*784 + j) % 7;
        for (int i = 0; i < 784; i++)
            W[i*MAX_N + 0] = i % 5;
        run_test("Test 4 (10x784x1)", 10, 784, 1);

        // ---------------- Test 5: 64x64 random ----------------
        fill_random(64, 64, 64);
        run_test("Test 5 (64x64x64)", 64, 64, 64);

        if (total_errors == 0)
            $display("SystemVerilog tiled controller check: PASS");
        else
            $display("SystemVerilog tiled controller check: FAIL (%0d errors)", total_errors);
        $finish;
    end
endmodule
