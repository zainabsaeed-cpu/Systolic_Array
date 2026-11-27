module systolic_array (
    input  logic        clk,
    input  logic        rst,
    input  logic        clear_sums,
    input  logic        load_weights,
    input  logic [31:0] weights_in [0:15],
    input  logic        valid,
    input  logic [1:0]  active_row,
    input  logic [31:0] input_in,
    output logic [31:0] output_col [0:3]
);
    logic [31:0] pe_input [0:15];
    logic [31:0] pe_partial_in [0:15];
    logic [31:0] pe_input_out [0:15];
    logic [31:0] pe_partial_out [0:15];
    logic pe_enable [0:15];

    genvar r;
    genvar c;
    generate
        for (r = 0; r < 4; r = r + 1) begin : rows
            for (c = 0; c < 4; c = c + 1) begin : cols
                always_comb begin
                    pe_enable[r * 4 + c] = valid && (active_row == r);
                    pe_input[r * 4 + c] =
                        valid && (active_row == r) ? input_in : 32'b0;
                    if (r == 0)
                        pe_partial_in[r * 4 + c] = 32'b0;
                    else
                        pe_partial_in[r * 4 + c] =
                            pe_partial_out[(r - 1) * 4 + c];
                end

                pe pe_inst (
                    .clk(clk),
                    .rst(rst),
                    .clear_sums(clear_sums),
                    .enable(pe_enable[r * 4 + c]),
                    .load_weight(load_weights),
                    .weight_in(weights_in[r * 4 + c]),
                    .input_in(pe_input[r * 4 + c]),
                    .partial_sum_in(pe_partial_in[r * 4 + c]),
                    .input_out(pe_input_out[r * 4 + c]),
                    .partial_sum_out(pe_partial_out[r * 4 + c])
                );
            end
        end
    endgenerate

    always_comb begin
        output_col[0] = pe_partial_out[12];
        output_col[1] = pe_partial_out[13];
        output_col[2] = pe_partial_out[14];
        output_col[3] = pe_partial_out[15];
    end
endmodule
