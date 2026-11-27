import numpy as np
from systolic_array import SystolicArray
from metrics import ArrayMetrics


class ControlUnit:
    """Loads 4x4 tiles, schedules them, and reconstructs the output matrix."""

    def __init__(self):
        self.array = SystolicArray()
        self.cycle_count = 0
        self.mac_count = 0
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
        """Calculate input_matrix @ weight_matrix by tiling 4x4 chunks."""
        inputs = self._validate_integer_matrix(input_matrix, "input_matrix")
        weights = self._validate_integer_matrix(weight_matrix, "weight_matrix")

        if inputs.shape[1] != weights.shape[0]:
            raise ValueError(
                "Inner dimensions must match: "
                f"{inputs.shape[1]} != {weights.shape[0]}"
            )

        m_count, k_count = inputs.shape
        k_count_again, n_count = weights.shape
        if k_count != k_count_again:
            raise ValueError("Invalid matrix dimensions")

        output = np.zeros((m_count, n_count), dtype=object)
        self.cycle_count = 0
        self.mac_count = 0
        useful_mac_count = 0

        for m0 in range(0, m_count, 4):
            for n0 in range(0, n_count, 4):
                for k0 in range(0, k_count, 4):
                    m_end = min(m0 + 4, m_count)
                    n_end = min(n0 + 4, n_count)
                    k_end = min(k0 + 4, k_count)

                    # Pad edge tiles with zeroes so every tile is 4x4.
                    input_tile = np.zeros((4, 4), dtype=object)
                    weight_tile = np.zeros((4, 4), dtype=object)
                    input_tile[: m_end - m0, : k_end - k0] = (
                        inputs[m0:m_end, k0:k_end]
                    )
                    weight_tile[: k_end - k0, : n_end - n0] = (
                        weights[k0:k_end, n0:n_end]
                    )

                    self.array.load_weights(weight_tile)
                    tile_output = self.array.run(input_tile)
                    self.cycle_count += self.array.cycle_count
                    self.mac_count += self.array.mac_count

                    for i in range(m_end - m0):
                        for j in range(n_end - n0):
                            output[m0 + i, n0 + j] += int(
                                tile_output[i, j]
                            )

                    useful_mac_count += (
                        (m_end - m0) * (k_end - k0) * (n_end - n0)
                    )

        if self.cycle_count == 0:
            self.pe_utilisation = 0.0
        else:
            available_mac_slots = self.cycle_count * 16
            self.pe_utilisation = 100.0 * useful_mac_count / available_mac_slots

        return output


if __name__ == "__main__":
    control = ControlUnit()

    # Step 3 example: 10 rows, 784 shared values, 1 output column.
    inputs = np.arange(10 * 784, dtype=np.int64).reshape(10, 784) % 7
    weights = np.arange(784, dtype=np.int64).reshape(784, 1) % 5

    result = control.run(inputs, weights)
    expected = np.matmul(inputs, weights)

    print("Tiled result shape:", result.shape)
    print("NumPy match:", np.array_equal(result.astype(np.int64), expected))
    print("Cycle count:", control.cycle_count)
    print("PE utilisation:", f"{control.pe_utilisation:.2f}%")
    sequential_cycles = ArrayMetrics.sequential_baseline(10, 784, 1)
    speed_up = ArrayMetrics.speed_up(sequential_cycles, control.cycle_count)
    print("Sequential baseline:", sequential_cycles)
    print("Speed-up:", f"{speed_up:.4f}x")
