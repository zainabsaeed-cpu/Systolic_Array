import numpy as np
from systolic_array import SystolicArray
from control_unit import ControlUnit
from metrics import ArrayMetrics

SMALL_INPUTS = np.array(
    [
        [1, 2, 3, 4],
        [2, 0, 1, 3],
        [1, 1, 2, 0],
        [3, 2, 1, 1],
    ],
    dtype=np.int64,
)
SMALL_WEIGHTS = np.array(
    [
        [1, 2, 0, 1],
        [0, 1, 2, 1],
        [1, 0, 1, 2],
        [2, 1, 0, 1],
    ],
    dtype=np.int64,
)


def test_small_matrix_multiply():
    array = SystolicArray()
    array.load_weights(SMALL_WEIGHTS)
    result = array.run(SMALL_INPUTS)

    assert np.array_equal(result.astype(np.int64), SMALL_INPUTS @ SMALL_WEIGHTS)
    # Pipelined: 4 rows + 3 fill + 3 drain = 10 cycles (was 16 before).
    assert array.cycle_count == 10
    assert array.mac_count == 64
    print("Small 4x4 matrix multiply: PASS")
    print("Cycle count:", array.cycle_count)


def test_streaming_many_rows():
    """Many rows stream back to back: one new row enters every cycle."""
    rng = np.random.default_rng(1)
    inputs = rng.integers(-50, 50, size=(25, 4), dtype=np.int64)
    weights = rng.integers(-50, 50, size=(4, 4), dtype=np.int64)

    array = SystolicArray()
    array.load_weights(weights)
    result = array.run(inputs)

    assert np.array_equal(result.astype(np.int64), inputs @ weights)
    assert array.cycle_count == 25 + 6
    print("Streaming 25 rows (negative values included): PASS")


def test_all_pes_busy_in_steady_state():
    """With enough rows, every PE does a useful MAC in the middle cycles."""
    rows = 20
    array = SystolicArray()
    array.load_weights(SMALL_WEIGHTS)
    array.run(np.ones((rows, 4), dtype=np.int64))
    # Every PE does exactly one MAC per row.
    assert array.mac_count == rows * 16
    print("Steady state uses all 16 PEs: PASS")


def test_control_unit_odd_shapes():
    """Shapes that are not multiples of 4 exercise zero padding."""
    rng = np.random.default_rng(2)
    for m, k, n in [(1, 1, 1), (3, 5, 7), (9, 13, 6), (4, 4, 4), (8, 12, 8)]:
        a = rng.integers(-20, 20, size=(m, k), dtype=np.int64)
        w = rng.integers(-20, 20, size=(k, n), dtype=np.int64)
        for double_buffer in (False, True):
            control = ControlUnit(double_buffer=double_buffer)
            result = control.run(a, w)
            assert np.array_equal(result.astype(np.int64), a @ w), (m, k, n, double_buffer)
            assert control.cycle_count == ArrayMetrics.pipelined_cycles(
                m, k, n, double_buffer=double_buffer
            ), (m, k, n, double_buffer, control.cycle_count)
    print("Control unit with odd shapes (single and double buffered): PASS")


def test_double_buffered_tiles_back_to_back():
    """Tiles with different weights run back to back with no drain gap."""
    rng = np.random.default_rng(3)
    array = SystolicArray()
    for rows in (8, 7, 4, 1):  # 4 and 1 are shorter than 7: bubbles needed
        tiles = [
            (rng.integers(-9, 9, (4, 4)), rng.integers(-9, 9, (rows, 4)))
            for _ in range(3)
        ]
        outputs = array.run_tiles(tiles)
        for out, (w, a) in zip(outputs, tiles):
            assert np.array_equal(out.astype(np.int64), a @ w), rows
        period = max(rows, 7)
        assert array.cycle_count == 1 + 2 * period + rows + 6, (rows, array.cycle_count)
    print("Double-buffered tiles back to back: PASS")


def test_double_buffering_is_faster():
    m, k, n = 10, 784, 1
    single = ArrayMetrics.pipelined_cycles(m, k, n, double_buffer=False)
    double = ArrayMetrics.pipelined_cycles(m, k, n, double_buffer=True)
    assert (single, double) == (3332, 1967)
    print("Double buffering reduces 10x784x1 from 3332 to 1967 cycles: PASS")


def test_big_integers_do_not_overflow():
    """Python ints never overflow, so huge values must still be exact."""
    a = np.array([[2**40, -(2**40), 3, 1]], dtype=np.int64)
    w = np.full((4, 4), 2**20, dtype=np.int64)
    array = SystolicArray()
    array.load_weights(w)
    result = array.run(a)
    expected = [int(x) for x in (a.astype(object) @ w.astype(object))[0]]
    assert list(result[0]) == expected
    print("Large integer values: PASS")


if __name__ == "__main__":
    test_small_matrix_multiply()
    test_streaming_many_rows()
    test_all_pes_busy_in_steady_state()
    test_control_unit_odd_shapes()
    test_double_buffered_tiles_back_to_back()
    test_double_buffering_is_faster()
    test_big_integers_do_not_overflow()
    print("All Python tests: PASS")
