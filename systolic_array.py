import numpy as np
from pe import PE


class SystolicArray:
    """A cycle-accurate 4x4 weight-stationary, pipelined systolic array
    with double-buffered weights.

    Data flow (same as the SystemVerilog version):
      - PE(r, c) holds weight W[r][c].
      - Input rows are streamed in, one row per cycle. Element A[m][r]
        enters PE row r from the WEST, delayed ("skewed") by r cycles,
        then moves one PE EAST every cycle.
      - Partial sums move one PE SOUTH every cycle.
      - The bottom PE of column c produces C[m][c] = sum_r A[m][r] * W[r][c].

    Because of the skew, PE(r, c) works on the row that entered r + c
    cycles ago. Different PEs work on different rows at the same time:
    this diagonal "wavefront" is what makes the array systolic.

    Double buffering (run_tiles):
      - Cycle 0 loads the first tile's weights into the shadow registers.
      - The first row of every tile carries a "swap" flag; each PE switches
        to its shadow weight when that flag reaches it.
      - The next tile's weights are loaded into the shadow registers as soon
        as the last PE has swapped (2*SIZE - 2 cycles after a tile starts).
      - So tiles run back to back. A tile must last at least 2*SIZE - 1
        cycles; shorter tiles are followed by empty (bubble) cycles.
    """

    SIZE = 4

    def __init__(self):
        # Create one PE at every position in the 4x4 grid.
        self.pes = [[PE() for _ in range(self.SIZE)] for _ in range(self.SIZE)]
        self.weights = np.zeros((self.SIZE, self.SIZE), dtype=object)
        self.cycle_count = 0
        self.mac_count = 0

    # ------------------------------------------------------------------
    # Cycle formulas
    # ------------------------------------------------------------------
    @classmethod
    def cycles_for(cls, rows):
        """Cycles to stream `rows` rows once the weights are in place."""
        return rows + 2 * cls.SIZE - 2

    @classmethod
    def min_tile_period(cls):
        """A tile must occupy at least this many input slots (7 for 4x4)."""
        return 2 * cls.SIZE - 1

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _check_weights(self, weights):
        if len(weights) != self.SIZE or any(len(row) != self.SIZE for row in weights):
            raise ValueError("Weights must be a 4x4 matrix")
        return [[int(weights[r][c]) for c in range(self.SIZE)] for r in range(self.SIZE)]

    def _check_inputs(self, inputs):
        inputs = np.asarray(inputs, dtype=object)
        if inputs.ndim != 2 or inputs.shape[1] != self.SIZE or inputs.shape[0] < 1:
            raise ValueError("Inputs must be an M x 4 matrix with M >= 1")
        return inputs

    def _reset_registers(self):
        for row in self.pes:
            for pe in row:
                pe.reset()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------
    def load_weights(self, weights):
        """Choose the 4x4 weight tile used by run()."""
        self.weights = self._check_weights(weights)

    def run(self, inputs, trace=False):
        """Stream an M x 4 input matrix through using the loaded weights.

        Returns the M x 4 result  inputs @ weights. cycle_count is the number
        of cycles from the first input row to the last output row (M + 6),
        not counting the one cycle used to load the weights.
        """
        outputs = self.run_tiles([(self.weights, inputs)], trace=trace)
        self.cycle_count -= 1  # the weight-load cycle happened "before" run
        return outputs[0]

    def run_tiles(self, tiles, trace=False):
        """Run several (weights, inputs) tiles back to back.

        tiles: list of (4x4 weight tile, M x 4 input matrix).
        Returns a list with one M x 4 output matrix per tile.
        cycle_count includes the first weight-load cycle.
        """
        if not tiles:
            raise ValueError("Need at least one tile")
        size = self.SIZE
        tiles = [(self._check_weights(w), self._check_inputs(a)) for w, a in tiles]

        # ---- Build the schedule -------------------------------------
        # entering[t] = (tile, row) that enters the west edge of PE row 0 at cycle t
        # load_at[t]  = weight tile written into the shadow registers at the end of cycle t
        entering = {}
        load_at = {0: tiles[0][0]}
        start = 1
        for j, (_, a) in enumerate(tiles):
            rows = a.shape[0]
            for m in range(rows):
                entering[start + m] = (j, m)
            if j + 1 < len(tiles):
                # Earliest safe moment: the last PE (bottom-right) swaps to
                # this tile 2*SIZE - 2 cycles after the tile starts.
                load_at[start + 2 * size - 2] = tiles[j + 1][0]
            last_start, last_rows = start, rows
            start += max(rows, self.min_tile_period())
        total_cycles = last_start + last_rows + 2 * size - 2

        outputs = [np.zeros((a.shape[0], size), dtype=object) for _, a in tiles]
        self._reset_registers()
        self.cycle_count = 0
        self.mac_count = 0

        # ---- Simulate every clock cycle -----------------------------
        for t in range(total_cycles):
            # Snapshot of every PE's registered outputs at the start of this
            # cycle. All PEs update "at the same clock edge", so each PE must
            # read its neighbours' OLD values, never values updated this cycle.
            old_input = [[pe.output_input for pe in row] for row in self.pes]
            old_sum = [[pe.output_partial_sum for pe in row] for row in self.pes]
            old_swap = [[pe.output_swap for pe in row] for row in self.pes]
            busy = [["." for _ in range(size)] for _ in range(size)]

            for r in range(size):
                for c in range(size):
                    if c == 0:
                        # West edge: row r gets its value r cycles late (skew).
                        entry = entering.get(t - r)
                        if entry is not None:
                            j, m = entry
                            a = int(tiles[j][1][m][r])
                            swap = m == 0  # first row of a tile carries the flag
                        else:
                            a, swap = 0, False
                    else:
                        a = old_input[r][c - 1]
                        swap = old_swap[r][c - 1]

                    psum = old_sum[r - 1][c] if r > 0 else 0

                    pe = self.pes[r][c]
                    pe.set_registers(input_value=a, partial_sum=psum, swap=swap)
                    pe.step()

                    # Count the MAC only if this PE is working on a real row.
                    entry = entering.get(t - r - c)
                    if entry is not None:
                        self.mac_count += 1
                        busy[r][c] = str(entry[1])

            # Shadow registers are written at the END of the cycle, so a PE
            # that swaps in this same cycle still copied the old shadow value.
            if t in load_at:
                w = load_at[t]
                for r in range(size):
                    for c in range(size):
                        self.pes[r][c].load_shadow(w[r][c])

            self.cycle_count += 1

            # The bottom PE of column c finishes the row that entered
            # SIZE - 1 + c cycles ago.
            for c in range(size):
                entry = entering.get(t - (size - 1) - c)
                if entry is not None:
                    j, m = entry
                    outputs[j][m][c] = self.pes[size - 1][c].output_partial_sum

            if trace:
                note = " (load next weights)" if t in load_at else ""
                print(
                    f"cycle {t:2d}: "
                    + " | ".join(" ".join(f"{x:>2}" for x in row) for row in busy)
                    + note
                )

        return outputs


if __name__ == "__main__":
    weights = np.array(
        [
            [1, 2, 0, 1],
            [0, 1, 2, 1],
            [1, 0, 1, 2],
            [2, 1, 0, 1],
        ],
        dtype=int,
    )
    inputs = np.array(
        [
            [1, 2, 3, 4],
            [2, 0, 1, 3],
            [1, 1, 2, 0],
            [3, 2, 1, 1],
        ],
        dtype=int,
    )

    array = SystolicArray()
    array.load_weights(weights)

    print("Wavefront trace: input row index handled by each PE")
    print("(PE rows 0..3 separated by '|', '.' = idle)")
    result = array.run(inputs, trace=True)
    expected = np.matmul(inputs, weights)

    print("Systolic result:")
    print(result)
    print("NumPy result:")
    print(expected)
    print("Cycle count:", array.cycle_count)
    print("Useful MACs:", array.mac_count)
    print("MATCH:", np.array_equal(result.astype(int), expected))

    # Two tiles back to back with double-buffered weights.
    print()
    print("Two tiles of 8 rows, back to back (double-buffered weights):")
    rng = np.random.default_rng(0)
    tiles = [
        (rng.integers(-5, 5, (4, 4)), rng.integers(-5, 5, (8, 4)))
        for _ in range(2)
    ]
    outs = array.run_tiles(tiles, trace=True)
    ok = all(np.array_equal(o.astype(int), a @ w) for o, (w, a) in zip(outs, tiles))
    print("Cycle count (incl. first weight load):", array.cycle_count)
    print("MATCH:", ok)
