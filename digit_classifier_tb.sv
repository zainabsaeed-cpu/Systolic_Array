`timescale 1ns/1ps

// Runs the digit network on the hardware design (tiled_matmul).
// First run  python3 digit_classifier.py  to write the files in digits/build.
//
// Both matrix multiplies run on the hardware:
//   layer 1: 360 images x 64 pixels  @  64 x 32 weights
//   layer 2: 360 x 32 hidden values  @  32 x 10 weights
// Adding the bias, ReLU and picking the largest score are done here in the
// testbench; they are not part of the hardware.
//
// Checks every score and every predicted digit against the sequential Python
// loop, both cycle counts against the formula, and counts correct digits.
module digit_classifier_tb;
    localparam int N = 4;
    localparam int IMAGES = 360;
    localparam int PIXELS = 64;
    localparam int HIDDEN = 32;
    localparam int DIGITS = 10;

    logic clk = 0, rst = 0;
    logic wr_en = 0, wr_sel = 0;
    logic [31:0] wr_addr = 0, rd_addr = 0;
    logic signed [31:0] wr_data = 0, rd_data;
    logic [15:0] m_dim = 0, k_dim = 0, n_dim = 0;
    logic start = 0, busy, done;
    logic [31:0] cycle_count;

    logic signed [31:0] images    [0:IMAGES*PIXELS-1];
    logic signed [31:0] labels    [0:IMAGES-1];
    logic signed [31:0] w1        [0:PIXELS*HIDDEN-1];
    logic signed [31:0] b1        [0:HIDDEN-1];
    logic signed [31:0] w2        [0:HIDDEN*DIGITS-1];
    logic signed [31:0] b2        [0:DIGITS-1];
    logic signed [31:0] scores    [0:IMAGES*DIGITS-1];  // expected
    logic signed [31:0] predicted [0:IMAGES-1];         // expected
    logic signed [31:0] hidden    [0:IMAGES*HIDDEN-1];

    integer errors = 0;
    integer correct = 0;
    integer total_cycles = 0;

    tiled_matmul #(.N(N), .MAX_M(IMAGES), .MAX_K(PIXELS), .MAX_N(HIDDEN)) dut (
        .clk(clk), .rst(rst),
        .wr_en(wr_en), .wr_sel(wr_sel), .wr_addr(wr_addr), .wr_data(wr_data),
        .rd_addr(rd_addr), .rd_data(rd_data),
        .m_dim(m_dim), .k_dim(k_dim), .n_dim(n_dim),
        .start(start), .busy(busy), .done(done), .cycle_count(cycle_count)
    );

    always #5 clk = ~clk;

    task automatic write_word(input logic sel, input int addr, input logic signed [31:0] value);
        @(negedge clk);
        wr_en = 1; wr_sel = sel; wr_addr = addr; wr_data = value;
    endtask

    // Start the hardware, wait for done, check the cycle count.
    task automatic run_layer(input int number, input int k, input int n);
        integer tiles, want, timeout;
        @(negedge clk);
        wr_en = 0;
        m_dim = IMAGES; k_dim = k; n_dim = n;
        start = 1;
        @(negedge clk);
        start = 0;
        timeout = 0;
        while (!done && timeout < 200000) begin
            @(negedge clk);
            timeout = timeout + 1;
        end
        tiles = ((k + N - 1) / N) * ((n + N - 1) / N);
        want = 1 + (tiles - 1) * IMAGES + IMAGES + 2*N - 2 + 1;
        if (!done || cycle_count != want) begin
            errors = errors + 1;
            $display("  Layer %0d: done=%0d, %0d cycles, expected %0d", number, done, cycle_count, want);
        end
        total_cycles = total_cycles + cycle_count;
        $display("Layer %0d: %0dx%0d @ %0dx%0d, %0d tiles, %0d cycles",
                 number, IMAGES, k, k, n, tiles, cycle_count);
    endtask

    initial begin
        logic signed [31:0] value, best;
        integer digit;

        $readmemh("digits/build/images.hex", images);
        $readmemh("digits/build/labels.hex", labels);
        $readmemh("digits/build/w1.hex", w1);
        $readmemh("digits/build/b1.hex", b1);
        $readmemh("digits/build/w2.hex", w2);
        $readmemh("digits/build/b2.hex", b2);
        $readmemh("digits/build/scores.hex", scores);
        $readmemh("digits/build/predicted.hex", predicted);

        rst = 1;
        repeat (2) @(posedge clk);
        #1 rst = 0;

        // ---------------- Layer 1: pixels -> hidden values ----------------
        for (int i = 0; i < IMAGES*PIXELS; i++) write_word(0, i, images[i]);
        for (int i = 0; i < PIXELS*HIDDEN; i++) write_word(1, i, w1[i]);
        run_layer(1, PIXELS, HIDDEN);
        for (int m = 0; m < IMAGES; m++)
            for (int h = 0; h < HIDDEN; h++) begin
                rd_addr = m*HIDDEN + h; #1;
                value = rd_data + b1[h];
                hidden[m*HIDDEN + h] = (value < 0) ? 0 : value;   // ReLU
                if ($isunknown(value)) hidden[m*HIDDEN + h] = 'x;
            end

        // ---------------- Layer 2: hidden values -> 10 scores ----------------
        for (int m = 0; m < IMAGES; m++)
            for (int h = 0; h < HIDDEN; h++)
                write_word(0, m*PIXELS + h, hidden[m*HIDDEN + h]);
        for (int h = 0; h < HIDDEN; h++)
            for (int d = 0; d < DIGITS; d++)
                write_word(1, h*HIDDEN + d, w2[h*DIGITS + d]);
        run_layer(2, HIDDEN, DIGITS);

        // ---------------- Compare scores and pick the largest ----------------
        for (int m = 0; m < IMAGES; m++) begin
            for (int d = 0; d < DIGITS; d++) begin
                rd_addr = m*HIDDEN + d; #1;
                value = rd_data + b2[d];
                if (value !== scores[m*DIGITS + d]) begin
                    errors = errors + 1;
                    if (errors <= 5)
                        $display("  Image %0d score %0d: got %0d, expected %0d",
                                 m, d, value, scores[m*DIGITS + d]);
                end
                if (d == 0 || value > best) begin
                    best = value;
                    digit = d;
                end
            end
            if (digit !== predicted[m]) errors = errors + 1;
            if (digit === labels[m]) correct = correct + 1;
        end

        $display("Hardware digits: %0d/%0d correct, %0d cycles in total",
                 correct, IMAGES, total_cycles);
        if (errors == 0) $display("SystemVerilog digit classifier check: PASS");
        else             $display("SystemVerilog digit classifier check: FAIL (%0d errors)", errors);
        $finish;
    end
endmodule
