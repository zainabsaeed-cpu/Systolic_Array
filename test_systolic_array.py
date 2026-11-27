import numpy as np
from systolic_array import SystolicArray


def test_small_matrix_multiply():
    inputs = np.array(
        [
            [1, 2, 3, 4],
            [2, 0, 1, 3],
            [1, 1, 2, 0],
            [3, 2, 1, 1],
        ],
        dtype=np.int64,
    )
    weights = np.array(
        [
            [1, 2, 0, 1],
            [0, 1, 2, 1],
            [1, 0, 1, 2],
            [2, 1, 0, 1],
        ],
        dtype=np.int64,
    )

    array = SystolicArray()
    array.load_weights(weights)
    result = array.run(inputs)

    assert np.array_equal(result.astype(np.int64), np.matmul(inputs, weights))
    assert array.cycle_count == 16
    print("Small 4x4 matrix multiply: PASS")
    print("Cycle count:", array.cycle_count)


if __name__ == "__main__":
    test_small_matrix_multiply()
