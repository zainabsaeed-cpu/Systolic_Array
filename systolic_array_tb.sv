`timescale 1ns/1ps

module systolic_array_tb;
    logic clk = 0;
    logic rst = 0;
    logic clear_sums = 0;
    logic load_weights = 0;
    logic [31:0] weights_in [0:15];
    logic valid = 0;
    logic [1:0] active_row = 0;
    logic [31:0] input_in = 0;
    logic [31:0] output_col [0:3];

    integer i;
    integer k;
    integer j;
    integer cycle_count;
    logic [31:0] input_matrix [0:15];
    logic [31:0] expected_matrix [0:15];
    logic [31:0] result [0:15];
    integer mismatch_count;
    integer row_index;
    integer col_index;

    systolic_array dut (
        .clk(clk),
        .rst(rst),
        .clear_sums(clear_sums),
        .load_weights(load_weights),
        .weights_in(weights_in),
        .valid(valid),
        .active_row(active_row),
        .input_in(input_in),
        .output_col(output_col)
    );

    always #5 clk = ~clk;

    initial begin
        weights_in[0]  = 1;  weights_in[1]  = 2;
        weights_in[2]  = 0;  weights_in[3]  = 1;
        weights_in[4]  = 0;  weights_in[5]  = 1;
        weights_in[6]  = 2;  weights_in[7]  = 1;
        weights_in[8]  = 1;  weights_in[9]  = 0;
        weights_in[10] = 1;  weights_in[11] = 2;
        weights_in[12] = 2;  weights_in[13] = 1;
        weights_in[14] = 0;  weights_in[15] = 1;

        input_matrix[0]  = 1;  input_matrix[1]  = 2;
        input_matrix[2]  = 3;  input_matrix[3]  = 4;
        input_matrix[4]  = 2;  input_matrix[5]  = 0;
        input_matrix[6]  = 1;  input_matrix[7]  = 3;
        input_matrix[8]  = 1;  input_matrix[9]  = 1;
        input_matrix[10] = 2;  input_matrix[11] = 0;
        input_matrix[12] = 3;  input_matrix[13] = 2;
        input_matrix[14] = 1;  input_matrix[15] = 1;

        // Expected result of inputs @ weights, matching the Python test.
        expected_matrix[0]  = 12; expected_matrix[1]  = 8;
        expected_matrix[2]  = 7;  expected_matrix[3]  = 13;
        expected_matrix[4]  = 9;  expected_matrix[5]  = 7;
        expected_matrix[6]  = 1;  expected_matrix[7]  = 7;
        expected_matrix[8]  = 3;  expected_matrix[9]  = 3;
        expected_matrix[10] = 4;  expected_matrix[11] = 6;
        expected_matrix[12] = 6;  expected_matrix[13] = 9;
        expected_matrix[14] = 5;  expected_matrix[15] = 8;

        rst = 1;
        repeat (2) @(posedge clk);
        #1 rst = 0;

        load_weights = 1;
        @(posedge clk);
        #1 load_weights = 0;

        cycle_count = 0;
        for (i = 0; i < 4; i = i + 1) begin
            clear_sums = 1;
            @(posedge clk);
            #1 clear_sums = 0;

            for (k = 0; k < 4; k = k + 1) begin
                active_row = k;
                input_in = input_matrix[i * 4 + k];
                valid = 1;
                @(posedge clk);
                #1;
                cycle_count = cycle_count + 1;
                valid = 0;
            end

            for (j = 0; j < 4; j = j + 1)
                result[i * 4 + j] = output_col[j];
        end

        $display("Result:");
        for (i = 0; i < 4; i = i + 1)
            $display("%0d %0d %0d %0d",
                result[i * 4], result[i * 4 + 1],
                result[i * 4 + 2], result[i * 4 + 3]);
        $display("Cycle count: %0d", cycle_count);

        mismatch_count = 0;
        for (i = 0; i < 16; i = i + 1) begin
            if (result[i] !== expected_matrix[i]) begin
                mismatch_count = mismatch_count + 1;
                row_index = i / 4;
                col_index = i % 4;
                $display("Mismatch at [%0d][%0d]: got %0d, expected %0d",
                         row_index, col_index, result[i], expected_matrix[i]);
            end
        end

        if (mismatch_count == 0)
            $display("SystemVerilog 4x4 check: PASS");
        else
            $display("SystemVerilog 4x4 check: FAIL");

        $display("Waveform file: systolic_array.vcd");
        $finish;
    end

    initial begin
        $dumpfile("systolic_array.vcd");
        $dumpvars(0, systolic_array_tb);
    end
endmodule
