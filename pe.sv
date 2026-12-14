// One processing element (PE) of a weight-stationary systolic array
// with double-buffered weights.
//
// Every clock edge:
//   psum_out <= psum_in + a_in * weight   (sum moves SOUTH)
//   a_out    <= a_in, swap_out <= swap_in (input and flag move EAST)
//
// Two weight registers:
//   active_w : the weight used for the current tile
//   shadow_w : the next tile's weight, loaded with load_shadow while the
//              current tile is still running
// When swap_in = 1 (first row of a new tile), the PE uses shadow_w for this
// MAC and copies it into active_w for the rest of the tile.
module pe (
    input  logic               clk,
    input  logic               rst,
    input  logic               load_shadow,
    input  logic signed [31:0] weight_in,
    input  logic signed [31:0] a_in,      // from the west neighbour
    input  logic               swap_in,   // from the west neighbour
    input  logic signed [31:0] psum_in,   // from the north neighbour
    output logic signed [31:0] a_out,     // to the east neighbour
    output logic               swap_out,  // to the east neighbour
    output logic signed [31:0] psum_out   // to the south neighbour
);
    logic signed [31:0] active_w;
    logic signed [31:0] shadow_w;
    logic signed [31:0] w_use;

    // Weight for this cycle: the new one if a tile starts right now.
    assign w_use = swap_in ? shadow_w : active_w;

    always_ff @(posedge clk) begin
        if (rst) begin
            active_w <= '0;
            shadow_w <= '0;
            a_out    <= '0;
            swap_out <= 1'b0;
            psum_out <= '0;
        end else begin
            if (load_shadow)
                shadow_w <= weight_in;
            if (swap_in)
                active_w <= shadow_w;
            a_out    <= a_in;
            swap_out <= swap_in;
            psum_out <= psum_in + a_in * w_use;
        end
    end
endmodule
