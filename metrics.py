class ArrayMetrics:
    """Stores cycle and PE utilisation measurements from the control unit."""

    @staticmethod
    def calculate(cycle_count, useful_mac_count, pe_count=16):
        """Return percentage utilisation and useful MAC operations."""
        if cycle_count <= 0:
            return 0.0, 0

        available_mac_slots = cycle_count * pe_count
        utilisation = 100.0 * useful_mac_count / available_mac_slots
        return utilisation, available_mac_slots

    @staticmethod
    def sequential_baseline(m_count, k_count, n_count):
        """Count one sequential MAC for every result element contribution."""
        return m_count * k_count * n_count

    @staticmethod
    def speed_up(sequential_cycles, array_cycles):
        """Return sequential cycles divided by array cycles."""
        if array_cycles <= 0:
            return 0.0
        return sequential_cycles / array_cycles


if __name__ == "__main__":
    utilisation, slots = ArrayMetrics.calculate(
        cycle_count=9408,
        useful_mac_count=7840,
    )
    print("Available PE slots:", slots)
    print("PE utilisation:", f"{utilisation:.2f}%")

    sequential_cycles = ArrayMetrics.sequential_baseline(10, 784, 1)
    speed_up = ArrayMetrics.speed_up(sequential_cycles, 9408)
    print("Sequential baseline:", sequential_cycles)
    print("Array cycles:", 9408)
    print("Speed-up:", f"{speed_up:.4f}x")
