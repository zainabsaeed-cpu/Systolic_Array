import numpy as np
from pe import PE


class SystolicArray:
    """A 4x4 weight-stationary systolic array."""

    SIZE = 4

    def __init__(self):
        # Create one PE at every position in the 4x4 grid.
        self.pes = [[PE() for _ in range(self.SIZE)] for _ in range(self.SIZE)]
        self.cycle_count = 0
        self.mac_count = 0
        self.output = np.zeros((self.SIZE, self.SIZE), dtype=object)

    def load_weights(self, weights):
        """Store a 4x4 weight tile in the PEs."""
        if len(weights) != self.SIZE or any(len(row) != self.SIZE for row in weights):
            raise ValueError("Weights must be a 4x4 matrix")

        for row in range(self.SIZE):
            for col in range(self.SIZE):
                weight = int(weights[row][col])
                self.pes[row][col].load_weight(weight)

    def run(self, inputs):
        """Run one 4x4 input tile and return the 4x4 output tile."""
        if len(inputs) != self.SIZE or any(len(row) != self.SIZE for row in inputs):
            raise ValueError("Inputs must be a 4x4 matrix")

        self.cycle_count = 0
        self.mac_count = 0
        self.output = np.zeros((self.SIZE, self.SIZE), dtype=object)

        # Process one input row at a time. This row becomes one output row.
        for input_row in range(self.SIZE):
            # Clear partial sums before this output row is calculated.
            for row in range(self.SIZE):
                for col in range(self.SIZE):
                    self.pes[row][col].set_registers(0, 0)

            # Feed input[k] to PE row k. The k offset makes the input skewed.
            for k in range(self.SIZE):
                for col in range(self.SIZE):
                    above_sum = 0
                    if k > 0:
                        above_sum = int(
                            self.pes[k - 1][col].output_partial_sum
                        )

                    self.pes[k][col].set_registers(
                        input_value=int(inputs[input_row][k]),
                        partial_sum=above_sum,
                    )
                    self.pes[k][col].step()
                    self.mac_count += 1

                self.cycle_count += 1

            # The bottom PE row now holds the completed dot-product result.
            for col in range(self.SIZE):
                self.output[input_row][col] = int(
                    self.pes[self.SIZE - 1][col].output_partial_sum
                )

        return self.output.copy()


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
    result = array.run(inputs)
    expected = np.matmul(inputs, weights)

    print("Systolic result:")
    print(result)
    print("NumPy result:")
    print(expected)
    print("Cycle count:", array.cycle_count)
    print("MATCH:", np.array_equal(result.astype(int), expected))
