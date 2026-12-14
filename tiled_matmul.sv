// Hardware tiling controller: computes C = A @ W for ANY size up to
// MAX_M x MAX_K times MAX_K x MAX_N, using the 4x4 systolic array.
// This is the hardware version of control_unit.py.
//
// What is inside:
//   a_mem, w_mem, c_mem : on-chip memories holding A, W and the result C
//   state machine       : IDLE -> LOAD -> STREAM -> DRAIN -> IDLE (done)
//   systolic_array      : the pipelined, double-buffered 4x4 array
//   tag pipeline        : remembers which row / output columns each result
//                         row belongs to, so it can be added into C
//
// How to use it:
//   1. Write A and W into memory with wr_en (wr_sel 0 = A, 1 = W).
//        A[i][k] is at address i*MAX_K + k
//        W[k][n] is at address k*MAX_N + n
//   2. Set m_dim, k_dim, n_dim and pulse start for one cycle.
//   3. Wait for done. Read C[i][n] at rd_addr = i*MAX_N + n.
//      cycle_count tells how many cycles the multiply took.
//
// Schedule (same as the Python model):
//   W is cut into 4x4 tiles, ordered column strip by column strip
//   (for nt: for kt:). Edge tiles are padded with zeros.
//   For every tile, all M rows of the matching 4 columns of A are streamed
//   in, one row per cycle. A tile lasts max(M, 2N-1) cycles (shorter tiles
//   get bubbles). The next tile's weights go into the shadow registers
//   2N-2 cycles after a tile starts, so tiles run back to back.
//   Results of tiles along K are added together into C.
module tiled_matmul #(
    parameter int N     = 4,
    parameter int MAX_M = 16,
    parameter int MAX_K = 16,
    parameter int MAX_N = 16
) (
    input  logic               clk,
    input  logic               rst,
    // Memory write port (used before start)
    input  logic               wr_en,
    input  logic               wr_sel,      // 0 = A memory, 1 = W memory
    input  logic [31:0]        wr_addr,
    input  logic signed [31:0] wr_data,
    // Result read port
    input  logic [31:0]        rd_addr,
    output logic signed [31:0] rd_data,
    // Job control
    input  logic [15:0]        m_dim,
    input  logic [15:0]        k_dim,
    input  logic [15:0]        n_dim,
    input  logic               start,
    output logic               busy,
    output logic               done,
    output logic [31:0]        cycle_count
);
    localparam int LATENCY = 2 * N - 1;   // array latency, also min tile length
    localparam int LOAD_PHASE = 2 * N - 2; // when the next tile's weights load

    // ---------------- Memories ----------------
    logic signed [31:0] a_mem [0:MAX_M*MAX_K-1];
    logic signed [31:0] w_mem [0:MAX_K*MAX_N-1];
    logic signed [31:0] c_mem [0:MAX_M*MAX_N-1];

    always_ff @(posedge clk) begin
        if (wr_en && !busy) begin
            if (wr_sel == 1'b0) a_mem[wr_addr] <= wr_data;
            else                w_mem[wr_addr] <= wr_data;
        end
    end

    assign rd_data = c_mem[rd_addr];

    // ---------------- Job sizes ----------------
    logic [15:0] k_tiles, n_tiles, period;
    logic [31:0] total_rows;   // result rows the array will produce
    always_comb begin
        k_tiles    = (k_dim + N - 1) / N;
        n_tiles    = (n_dim + N - 1) / N;
        period     = (m_dim > LATENCY) ? m_dim : LATENCY;
        total_rows = m_dim * k_tiles * n_tiles;
    end

    // ---------------- State machine ----------------
    typedef enum logic [1:0] {IDLE, LOAD, STREAM, DRAIN} state_t;
    state_t state;

    logic [15:0] kt, nt;      // current tile (row strip of W, column strip of W)
    logic [15:0] phase;       // cycle inside the current tile
    logic [31:0] out_count;   // result rows received so far

    logic        last_tile;
    logic [15:0] next_kt, next_nt;
    always_comb begin
        last_tile = (kt == k_tiles - 1) && (nt == n_tiles - 1);
        if (kt + 1 < k_tiles) begin
            next_kt = kt + 1;
            next_nt = nt;
        end else begin
            next_kt = 0;
            next_nt = nt + 1;
        end
    end

    assign busy = (state != IDLE);

    // ---------------- Signals to the array ----------------
    logic               load_weights;
    logic               in_valid, in_swap;
    logic signed [31:0] weights_in [0:N*N-1];
    logic signed [31:0] a_row_in   [0:N-1];
    logic               out_valid;
    logic signed [31:0] c_row_out  [0:N-1];

    // Which tile's weights to load: tile (0,0) in LOAD, the next tile later.
    logic [15:0] load_kt, load_nt;
    always_comb begin
        if (state == LOAD) begin
            load_kt = 0;
            load_nt = 0;
        end else begin
            load_kt = next_kt;
            load_nt = next_nt;
        end
        load_weights = (state == LOAD) ||
                       (state == STREAM && phase == LOAD_PHASE && !last_tile);
    end

    // Weight tile, padded with zeros past the edge of W.
    always_comb begin
        for (int r = 0; r < N; r++)
            for (int c = 0; c < N; c++) begin
                if (load_kt*N + r < k_dim && load_nt*N + c < n_dim)
                    weights_in[r*N + c] = w_mem[(load_kt*N + r)*MAX_N + load_nt*N + c];
                else
                    weights_in[r*N + c] = '0;
            end
    end

    // Input row: row `phase` of A, columns kt*N .. kt*N+N-1 (zero padded).
    always_comb begin
        in_valid = (state == STREAM) && (phase < m_dim);
        in_swap  = (phase == 0);
        for (int r = 0; r < N; r++) begin
            if (in_valid && kt*N + r < k_dim)
                a_row_in[r] = a_mem[phase*MAX_K + kt*N + r];
            else
                a_row_in[r] = '0;
        end
    end

    systolic_array #(.N(N)) array_inst (
        .clk         (clk),
        .rst         (rst),
        .load_weights(load_weights),
        .weights_in  (weights_in),
        .in_valid    (in_valid),
        .in_swap     (in_swap),
        .a_row_in    (a_row_in),
        .out_valid   (out_valid),
        .c_row_out   (c_row_out)
    );

    // ---------------- Tag pipeline ----------------
    // Travels next to the data inside the array (same LATENCY), so when a
    // result row comes out we know: which row of C, which 4 columns, and
    // whether it is the first K tile (write) or a later one (add).
    logic [15:0] tag_row   [0:LATENCY-1];
    logic [15:0] tag_nt    [0:LATENCY-1];
    logic        tag_first [0:LATENCY-1];

    always_ff @(posedge clk) begin
        tag_row[0]   <= phase;
        tag_nt[0]    <= nt;
        tag_first[0] <= (kt == 0);
        for (int i = 1; i < LATENCY; i++) begin
            tag_row[i]   <= tag_row[i-1];
            tag_nt[i]    <= tag_nt[i-1];
            tag_first[i] <= tag_first[i-1];
        end
    end

    // ---------------- Accumulate into C and run the state machine ----------
    always_ff @(posedge clk) begin
        if (rst) begin
            state       <= IDLE;
            done        <= 1'b0;
            kt          <= 0;
            nt          <= 0;
            phase       <= 0;
            out_count   <= 0;
            cycle_count <= 0;
        end else begin
            // Result row arriving from the array: write or add into C.
            if (out_valid) begin
                for (int j = 0; j < N; j++) begin
                    if (tag_nt[LATENCY-1]*N + j < n_dim) begin
                        if (tag_first[LATENCY-1])
                            c_mem[tag_row[LATENCY-1]*MAX_N + tag_nt[LATENCY-1]*N + j]
                                <= c_row_out[j];
                        else
                            c_mem[tag_row[LATENCY-1]*MAX_N + tag_nt[LATENCY-1]*N + j]
                                <= c_mem[tag_row[LATENCY-1]*MAX_N + tag_nt[LATENCY-1]*N + j]
                                   + c_row_out[j];
                    end
                end
                out_count <= out_count + 1;
            end

            if (busy)
                cycle_count <= cycle_count + 1;

            case (state)
                IDLE: begin
                    if (start) begin
                        state       <= LOAD;
                        done        <= 1'b0;
                        kt          <= 0;
                        nt          <= 0;
                        phase       <= 0;
                        out_count   <= 0;
                        cycle_count <= 0;
                    end
                end

                // One cycle: tile (0,0)'s weights go into the shadow registers.
                LOAD: state <= STREAM;

                // One input slot per cycle.
                STREAM: begin
                    if (last_tile && phase == m_dim - 1) begin
                        state <= DRAIN;
                    end else if (phase == period - 1) begin
                        phase <= 0;
                        kt    <= next_kt;
                        nt    <= next_nt;
                    end else begin
                        phase <= phase + 1;
                    end
                end

                // Wait for the last result rows to come out of the array.
                DRAIN: begin
                    if (out_valid && out_count + 1 == total_rows) begin
                        state <= IDLE;
                        done  <= 1'b1;
                    end
                end
            endcase
        end
    end
endmodule
