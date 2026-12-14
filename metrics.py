import math


class ArrayMetrics:
    """Cycle-count, utilisation and speed-up formulas for the array."""

    # Cycles to load a 4x4 weight tile. The RTL loads all 16 weights in
    # parallel in one clock edge.
    WEIGHT_LOAD_CYCLES = 1

    @staticmethod
    def calculate(cycle_count, useful_mac_count, pe_count=16):
        """Return (utilisation %, available PE MAC slots)."""
        if cycle_count <= 0:
            return 0.0, 0

        available_mac_slots = cycle_count * pe_count
        utilisation = 100.0 * useful_mac_count / available_mac_slots
        return utilisation, available_mac_slots

    @staticmethod
    def sequential_baseline(m_count, k_count, n_count):
        """One MAC per cycle on a single multiplier: M * K * N cycles."""
        return m_count * k_count * n_count

    @classmethod
    def pipelined_cycles(cls, m_count, k_count, n_count, size=4, double_buffer=True):
        """Cycles the tiled, pipelined array needs for (MxK) @ (KxN).

        Single-buffered: every tile loads its weights, then streams all M
        rows and waits for them to drain:  tiles * (1 + M + 2*size - 2).

        Double-buffered: one weight load at the start, then tiles follow
        each other every max(M, 2*size - 1) cycles, plus the last tile's
        drain:  1 + (tiles - 1) * max(M, 2*size - 1) + M + 2*size - 2.
        """
        tiles = math.ceil(k_count / size) * math.ceil(n_count / size)
        fill_drain = 2 * size - 2
        if not double_buffer:
            return tiles * (cls.WEIGHT_LOAD_CYCLES + m_count + fill_drain)
        period = max(m_count, 2 * size - 1)
        return cls.WEIGHT_LOAD_CYCLES + (tiles - 1) * period + m_count + fill_drain

    @staticmethod
    def speed_up(sequential_cycles, array_cycles):
        """Return sequential cycles divided by array cycles."""
        if array_cycles <= 0:
            return 0.0
        return sequential_cycles / array_cycles


if __name__ == "__main__":
    for m, k, n in [(10, 784, 1), (64, 64, 64)]:
        useful = m * k * n
        sequential = ArrayMetrics.sequential_baseline(m, k, n)
        print(f"{m}x{k} @ {k}x{n}   (sequential baseline: {sequential} cycles)")
        for db in (False, True):
            cycles = ArrayMetrics.pipelined_cycles(m, k, n, double_buffer=db)
            utilisation, _ = ArrayMetrics.calculate(cycles, useful)
            label = "double-buffered" if db else "single-buffered"
            print(
                f"  {label}: {cycles} cycles, "
                f"utilisation {utilisation:.2f}%, "
                f"speed-up {ArrayMetrics.speed_up(sequential, cycles):.4f}x"
            )
