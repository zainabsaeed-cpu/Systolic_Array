import numpy as np
from systolic_array import SystolicArray
from metrics import ArrayMetrics


class ControlUnit:
    """Splits a big matrix multiply into 4x4 weight tiles and schedules them.

    For  C = A @ W  with A: M x K and W: K x N
      - W is cut into 4x4 tiles (edge tiles padded with zeros).
      - For each weight tile, ALL M rows of the matching 4-column strip of A
        are streamed through the pipelined array (no need to tile M).
      - Results of tiles along K are added together into C.

    double_buffer=True : tiles run back to back; the next tile's weights are
                         loaded into the shadow registers while the current
                         tile is still running.
    double_buffer=False: the array loads a tile, streams it and waits for it
                         to drain before loading the next one.
    """

    SIZE = SystolicArray.SIZE

    def __init__(self, double_buffer=True):
        self.double_buffer = double_buffer
        self.array = SystolicArray()
        self.cycle_count = 0
        self.useful_mac_count = 0
        self.tile_count = 0
        self.pe_utilisation = 0.0

    @staticmethod
    def _validate_integer_matrix(matrix, name):
        matrix = np.asarray(matrix)
        if matrix.ndim != 2:
            raise ValueError(name + " must be a 2D matrix")
        if not np.issubdtype(matrix.dtype, np.integer):
            raise ValueError(name + " must contain integers")
        return matrix.astype(object)

    def run(self, input_matrix, weight_matrix):
        """Calculate input_matrix @ weight_matrix on the 4x4 array."""
        inputs = self._validate_integer_matrix(input_matrix, "input_matrix")
        weights = self._validate_integer_matrix(weight_matrix, "weight_matrix")

        if inputs.shape[1] != weights.shape[0]:
            raise ValueError(
                "Inner dimensions must match: "
                f"{inputs.shape[1]} != {weights.shape[0]}"
            )

        size = self.SIZE
        m_count, k_count = inputs.shape
        n_count = weights.shape[1]

        # ---- 1) Cut the problem into tiles --------------------------
        tiles = []      # (4x4 weight tile, M x 4 input strip)
        positions = []  # which output columns each tile adds into
        self.useful_mac_count = 0
        for n0 in range(0, n_count, size):
            n_end = min(n0 + size, n_count)
            for k0 in range(0, k_count, size):
                k_end = min(k0 + size, k_count)

                # Pad edge tiles with zeros so every weight tile is 4x4.
                weight_tile = np.zeros((size, size), dtype=object)
                weight_tile[: k_end - k0, : n_end - n0] = weights[k0:k_end, n0:n_end]

                # The matching strip of the input: all M rows, 4 columns.
                input_strip = np.zeros((m_count, size), dtype=object)
                input_strip[:, : k_end - k0] = inputs[:, k0:k_end]

                tiles.append((weight_tile, input_strip))
                positions.append((n0, n_end))
                self.useful_mac_count += m_count * (k_end - k0) * (n_end - n0)
        self.tile_count = len(tiles)

        # ---- 2) Run the tiles on the array --------------------------
        if self.double_buffer:
            strip_outputs = self.array.run_tiles(tiles)
            self.cycle_count = self.array.cycle_count
        else:
            strip_outputs = []
            self.cycle_count = 0
            for tile in tiles:
                strip_outputs.append(self.array.run_tiles([tile])[0])
                self.cycle_count += self.array.cycle_count

        # ---- 3) Accumulate every tile's partial result into C -------
        output = np.zeros((m_count, n_count), dtype=object)
        for (n0, n_end), strip_output in zip(positions, strip_outputs):
            output[:, n0:n_end] += strip_output[:, : n_end - n0]

        self.pe_utilisation, _ = ArrayMetrics.calculate(
            self.cycle_count, self.useful_mac_count, pe_count=size * size
        )
        return output


def run_example(name, inputs, weights):
    m, k = inputs.shape
    n = weights.shape[1]
    expected = np.matmul(inputs, weights)
    sequential = ArrayMetrics.sequential_baseline(m, k, n)

    print(f"=== {name}: {m}x{k} @ {k}x{n} (sequential baseline {sequential} cycles) ===")
    all_ok = True
    for double_buffer in (False, True):
        control = ControlUnit(double_buffer=double_buffer)
        result = control.run(inputs, weights)
        match = np.array_equal(result.astype(np.int64), expected)
        all_ok = all_ok and match
        speed_up = ArrayMetrics.speed_up(sequential, control.cycle_count)
        mode = "double-buffered" if double_buffer else "single-buffered"
        print(
            f"Summary {m}x{k}x{n} {mode}: match={match} tiles={control.tile_count} "
            f"cycles={control.cycle_count} utilisation={control.pe_utilisation:.2f}% "
            f"speed-up={speed_up:.4f}x"
        )
    print()
    return all_ok


if __name__ == "__main__":
    # Example 1: 10 rows, 784 shared values, 1 output column
    # (like 10 MNIST images times one neuron's weights).
    inputs = np.arange(10 * 784, dtype=np.int64).reshape(10, 784) % 7
    weights = np.arange(784, dtype=np.int64).reshape(784, 1) % 5
    ok1 = run_example("Example 1", inputs, weights)

    # Example 2: a square workload that keeps all 16 PEs busy.
    rng = np.random.default_rng(339)
    inputs = rng.integers(-8, 8, size=(64, 64), dtype=np.int64)
    weights = rng.integers(-8, 8, size=(64, 64), dtype=np.int64)
    ok2 = run_example("Example 2", inputs, weights)

    print("All tiled examples match NumPy:", ok1 and ok2)
    raise SystemExit(0 if ok1 and ok2 else 1)
