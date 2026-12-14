// Pipelined N x N weight-stationary systolic array (N = 4 by default)
// with double-buffered weights.
//
// Usage:
//   1. Raise load_weights for one cycle with all N*N weights on weights_in.
//      They go into the SHADOW registers (the "waiting" weights).
//   2. Every cycle, put one row of the input matrix on a_row_in and raise
//      in_valid. Raise in_swap with the FIRST row of every tile: each PE
//      then switches to its shadow weights when that row reaches it.
//      Rows can be sent back to back (one per cycle), across tiles too.
//   3. 2N-1 cycles later the matching output row appears on c_row_out with
//      out_valid = 1.
//   4. The next tile's weights may be loaded 2N-2 cycles after the previous
//      in_swap (when the last PE has swapped) and before the next in_swap.
//      So a tile must last at least 2N-1 cycles; send bubbles if shorter.
//
// Inside:
//   input skew   : row r of the array gets its input r cycles late, so the
//                  data meets the partial sums at the right PE.
//   PE grid      : inputs move east, partial sums move south.
//   output deskew: column c is delayed N-1-c cycles so a whole result row
//                  comes out in the same cycle.
module systolic_array #(
    parameter int N = 4
) (
    input  logic               clk,
    input  logic               rst,
    input  logic               load_weights,
    input  logic signed [31:0] weights_in [0:N*N-1],  // weights_in[r*N+c] = W[r][c]
    input  logic               in_valid,
    input  logic               in_swap,                // first row of a new tile
    input  logic signed [31:0] a_row_in   [0:N-1],    // one row of A
    output logic               out_valid,
    output logic signed [31:0] c_row_out  [0:N-1]     // one row of C = A @ W
);
    // A bubble (no valid row) is fed in as zeros.
    logic signed [31:0] a_gated [0:N-1];
    always_comb begin
        for (int r = 0; r < N; r++)
            a_gated[r] = in_valid ? a_row_in[r] : '0;
    end
    wire swap_gated = in_valid & in_swap;

    genvar r, c;
    generate
        // ---------------- Input skew: delay row r by r cycles ----------------
        // g_skew[r].a_west / swap_west enter PE(r,0) from the west.
        // The swap flag is delayed exactly like the data it travels with.
        for (r = 0; r < N; r++) begin : g_skew
            wire signed [31:0] a_west;
            wire               swap_west;
            if (r == 0) begin : g_nodelay
                assign a_west    = a_gated[0];
                assign swap_west = swap_gated;
            end else begin : g_delay
                logic signed [31:0] dly  [0:r-1];
                logic               sdly [0:r-1];
                always_ff @(posedge clk) begin
                    if (rst) begin
                        for (int d = 0; d < r; d++) begin
                            dly[d]  <= '0;
                            sdly[d] <= 1'b0;
                        end
                    end else begin
                        dly[0]  <= a_gated[r];
                        sdly[0] <= swap_gated;
                        for (int d = 1; d < r; d++) begin
                            dly[d]  <= dly[d-1];
                            sdly[d] <= sdly[d-1];
                        end
                    end
                end
                assign a_west    = dly[r-1];
                assign swap_west = sdly[r-1];
            end
        end

        // ---------------- PE grid ----------------
        // g_row[r].g_col[c].a_out    : input leaving PE(r,c) to the east
        // g_row[r].g_col[c].psum_out : partial sum leaving PE(r,c) to the south
        for (r = 0; r < N; r++) begin : g_row
            for (c = 0; c < N; c++) begin : g_col
                wire signed [31:0] a_in, psum_in, a_out, psum_out;
                wire               swap_in, swap_out;

                // Input and swap flag come from the west neighbour
                // (or from the skew buffer on the left edge).
                if (c == 0) begin : g_west_edge
                    assign a_in    = g_skew[r].a_west;
                    assign swap_in = g_skew[r].swap_west;
                end else begin : g_west_pe
                    assign a_in    = g_row[r].g_col[c-1].a_out;
                    assign swap_in = g_row[r].g_col[c-1].swap_out;
                end

                // Partial sum comes from the north neighbour (0 on the top row).
                if (r == 0) begin : g_top_edge
                    assign psum_in = '0;
                end else begin : g_north_pe
                    assign psum_in = g_row[r-1].g_col[c].psum_out;
                end

                pe pe_inst (
                    .clk        (clk),
                    .rst        (rst),
                    .load_shadow(load_weights),
                    .weight_in  (weights_in[r*N + c]),
                    .a_in       (a_in),
                    .swap_in    (swap_in),
                    .psum_in    (psum_in),
                    .a_out      (a_out),
                    .swap_out   (swap_out),
                    .psum_out   (psum_out)
                );
            end
        end

        // ---------------- Output deskew: delay column c by N-1-c ----------------
        for (c = 0; c < N; c++) begin : g_deskew
            wire signed [31:0] bottom = g_row[N-1].g_col[c].psum_out;
            if (c == N - 1) begin : g_nodelay
                always_comb c_row_out[c] = bottom;
            end else begin : g_delay
                localparam int D = N - 1 - c;
                logic signed [31:0] dly [0:D-1];
                always_ff @(posedge clk) begin
                    if (rst) begin
                        for (int d = 0; d < D; d++) dly[d] <= '0;
                    end else begin
                        dly[0] <= bottom;
                        for (int d = 1; d < D; d++) dly[d] <= dly[d-1];
                    end
                end
                always_comb c_row_out[c] = dly[D-1];
            end
        end
    endgenerate

    // ---------------- Valid pipeline: 2N-1 cycles of latency ----------------
    localparam int LATENCY = 2 * N - 1;
    logic [LATENCY-1:0] valid_pipe;
    always_ff @(posedge clk) begin
        if (rst)
            valid_pipe <= '0;
        else
            valid_pipe <= {valid_pipe[LATENCY-2:0], in_valid};
    end
    assign out_valid = valid_pipe[LATENCY-1];
endmodule
