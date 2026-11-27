module pe (
    input  logic        clk,
    input  logic        rst,
    input  logic        clear_sums,
    input  logic        enable,
    input  logic        load_weight,
    input  logic [31:0] weight_in,
    input  logic [31:0] input_in,
    input  logic [31:0] partial_sum_in,
    output logic [31:0] input_out,
    output logic [31:0] partial_sum_out
);
    logic [31:0] stored_weight;

    always_ff @(posedge clk) begin
        if (rst) begin
            stored_weight  <= 32'b0;
            input_out      <= 32'b0;
            partial_sum_out <= 32'b0;
        end else if (clear_sums) begin
            input_out       <= 32'b0;
            partial_sum_out <= 32'b0;
        end else if (load_weight) begin
            stored_weight <= weight_in;
        end else if (enable) begin
            input_out       <= input_in;
            partial_sum_out <= partial_sum_in + (input_in * stored_weight);
        end
    end
endmodule
