class PE:
    """One processing element (PE) of a weight-stationary systolic array.

    Every clock cycle the PE:
      1. takes an input value (and a 1-bit "swap" flag) from its WEST neighbour,
      2. takes a partial sum from its NORTH neighbour,
      3. computes  new_sum = partial_sum + input * weight,
      4. registers the input and flag (passed EAST next cycle) and the new
         sum (passed SOUTH next cycle).

    Double-buffered weights:
      - active_weight is the weight used for the current tile.
      - shadow_weight holds the NEXT tile's weight. It can be loaded while
        the current tile is still being computed.
      - When the swap flag arrives with the first input row of a new tile,
        the PE copies shadow -> active and uses the new weight from that
        cycle on. The flag travels with the data, so every PE switches at
        exactly the right moment.
    """

    def __init__(self, weight=0):
        # The weight is stored in this PE and is not changed by a clock step.
        self.load_weight(weight)
        self.shadow_weight = 0

        # Values arriving at the start of the clock cycle.
        self.input_register = 0
        self.partial_sum_register = 0
        self.swap_register = False

        # Registered outputs, visible to the neighbours in the NEXT cycle.
        self.output_input = 0
        self.output_partial_sum = 0
        self.output_swap = False

    @staticmethod
    def _check_int(value, name):
        if not isinstance(value, int):
            raise TypeError(name + " must be an integer")

    def load_weight(self, weight):
        """Store a weight directly as the active weight."""
        self._check_int(weight, "weight")
        self.active_weight = weight

    @property
    def weight(self):
        return self.active_weight

    def load_shadow(self, weight):
        """Store the next tile's weight in the second (shadow) register."""
        self._check_int(weight, "weight")
        self.shadow_weight = weight

    def reset(self):
        """Clear the data registers (the weights are kept)."""
        self.input_register = 0
        self.partial_sum_register = 0
        self.swap_register = False
        self.output_input = 0
        self.output_partial_sum = 0
        self.output_swap = False

    def set_registers(self, input_value=0, partial_sum=0, swap=False):
        """Put the incoming input, partial sum and swap flag into the PE."""
        self._check_int(input_value, "input_value")
        self._check_int(partial_sum, "partial_sum")
        self.input_register = input_value
        self.partial_sum_register = partial_sum
        self.swap_register = bool(swap)

    def step(self):
        """Perform one multiply-accumulate (MAC) cycle."""
        # A new tile starts here: switch to the waiting (shadow) weight.
        if self.swap_register:
            self.active_weight = self.shadow_weight

        # Multiply the incoming input by the weight and add the partial sum
        # that came from the north neighbour.
        self.output_partial_sum = (
            self.partial_sum_register + self.input_register * self.active_weight
        )

        # Pass the input and the swap flag unchanged to the east neighbour.
        self.output_input = self.input_register
        self.output_swap = self.swap_register
        return self.output_input, self.output_partial_sum


if __name__ == "__main__":
    pe = PE(weight=3)

    # One clock cycle: input 5 arrives from the west, partial sum 10 from the north.
    pe.set_registers(input_value=5, partial_sum=10)
    output_input, output_partial_sum = pe.step()
    print("Passed input (east):", output_input)
    print("New partial sum (south):", output_partial_sum)

    # Double buffering: load the next weight while still using weight 3.
    pe.load_shadow(7)
    pe.set_registers(input_value=1, partial_sum=0)
    print("Still old weight:", pe.step()[1])          # 1 * 3 = 3
    pe.set_registers(input_value=1, partial_sum=0, swap=True)
    print("After swap flag:", pe.step()[1])           # 1 * 7 = 7
