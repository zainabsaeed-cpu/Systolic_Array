class PE:
    """A single processing element in a weight-stationary systolic array."""

    def __init__(self, weight=0):
        # The weight is stored in this PE and is not changed by a clock step.
        self.load_weight(weight)

        # Registers hold the values that arrive at the start of the clock cycle.
        self.input_register = 0
        self.partial_sum_register = 0

        # These are outputs produced after step() finishes.
        self.output_input = 0
        self.output_partial_sum = 0

    def load_weight(self, weight):
        """Store a weight in the PE."""
        if not isinstance(weight, int):
            raise TypeError("weight must be an integer")
        self.weight = weight

    def set_registers(self, input_value=0, partial_sum=0):
        """Put input and partial-sum values into the input registers."""
        if not isinstance(input_value, int):
            raise TypeError("input_value must be an integer")
        if not isinstance(partial_sum, int):
            raise TypeError("partial_sum must be an integer")

        self.input_register = input_value
        self.partial_sum_register = partial_sum

    def step(self):
        """Perform one multiply-accumulate cycle and advance the register outputs."""
        # Multiply the incoming input by the stored weight.
        product = self.input_register * self.weight

        # Add the result to the partial sum received from the west neighbour.
        self.output_partial_sum = self.partial_sum_register + product

        # Pass the input east and the new partial sum south.
        self.output_input = self.input_register
        return self.output_input, self.output_partial_sum


if __name__ == "__main__":
    pe = PE(weight=3)

    # At clock cycle 1, input is 5 and partial sum is 10.
    pe.set_registers(input_value=5, partial_sum=10)
    output_input, output_partial_sum = pe.step()

    print("Passed input:", output_input)
    print("New partial sum:", output_partial_sum)
