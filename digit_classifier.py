"""Recognises handwritten digits with the 4x4 systolic array.

Three versions of the same whole-number network are compared:
  1. reference : a plain sequential loop, one MAC per cycle (like a simple CPU)
  2. array     : both matrix multiplies run on the cycle-accurate array model
  3. decimal   : the trained network before rounding (accuracy only)

Adding the bias, ReLU and picking the largest score are done outside the
array and are not counted as cycles in either version.

python3 digit_classifier.py also writes digits/build/*.hex, the same data for
the SystemVerilog test digit_classifier_tb.sv.
"""
from pathlib import Path

import numpy as np

from control_unit import ControlUnit
from metrics import ArrayMetrics

HERE = Path(__file__).resolve().parent
INT32_MAX = 2**31 - 1


def load_model():
    with np.load(HERE / "digits" / "digits_model.npz") as f:
        return {name: f[name] for name in f.files}


def relu(values):
    """Negative values become 0."""
    return np.maximum(values, 0)


class SequentialLoop:
    """Plain matrix multiply: one multiplier, one MAC per cycle."""

    def __init__(self):
        self.cycles = 0

    def multiply(self, a, w):
        a, w = a.tolist(), w.tolist()
        columns = list(zip(*w))
        result = []
        for row in a:
            out_row = []
            for column in columns:
                total = 0
                for x, weight in zip(row, column):
                    total += x * weight
                    self.cycles += 1
                out_row.append(total)
            result.append(out_row)
        return np.array(result, dtype=np.int64)


class OnArray:
    """The same multiply, on the pipelined double-buffered 4x4 array."""

    def __init__(self):
        self.cycles = 0
        self.useful_macs = 0
        self.layers = []

    def multiply(self, a, w):
        control = ControlUnit(double_buffer=True)
        result = control.run(a, w).astype(np.int64)
        self.cycles += control.cycle_count
        self.useful_macs += control.useful_mac_count
        self.layers.append((a.shape, w.shape, control.tile_count,
                            control.cycle_count, control.pe_utilisation))
        return result


def classify(images, model, engine):
    """Returns (hidden values, scores, predicted digits)."""
    hidden = relu(engine.multiply(images, model["w1"]) + model["b1"])
    scores = engine.multiply(hidden, model["w2"]) + model["b2"]
    return hidden, scores, scores.argmax(axis=1)


def largest_possible_value(model):
    """Biggest size any sum could reach for pixels 0..16 (overflow check)."""
    layer1 = np.abs(model["w1"]).sum(axis=0) * 16 + np.abs(model["b1"])
    layer2 = layer1 @ np.abs(model["w2"]) + np.abs(model["b2"])
    return int(max(layer1.max(), layer2.max()))


def network_cycles(images, model):
    """Array cycles for a batch of this size, from the checked formula."""
    (k1, n1), (k2, n2) = model["w1"].shape, model["w2"].shape
    return (ArrayMetrics.pipelined_cycles(images, k1, n1)
            + ArrayMetrics.pipelined_cycles(images, k2, n2))


def write_hex(model, scores, predicted):
    """Data files for the SystemVerilog test (32-bit hex, one value a line)."""
    folder = HERE / "digits" / "build"
    folder.mkdir(parents=True, exist_ok=True)
    files = {"images": model["x_test"], "labels": model["y_test"],
             "w1": model["w1"], "b1": model["b1"], "w2": model["w2"], "b2": model["b2"],
             "scores": scores, "predicted": predicted}
    for name, values in files.items():
        lines = [f"{int(v) & 0xFFFFFFFF:08x}" for v in np.asarray(values).ravel()]
        (folder / f"{name}.hex").write_text("\n".join(lines) + "\n")


def main():
    model = load_model()
    images, labels = model["x_test"], model["y_test"]
    count = len(images)

    bound = largest_possible_value(model)
    fits = bound <= INT32_MAX
    print(f"Test images: {count}")
    print(f"Largest possible sum: {bound} (32-bit limit {INT32_MAX}): fits={fits}")

    reference, array = SequentialLoop(), OnArray()
    ref_hidden, ref_scores, ref_pred = classify(images, model, reference)
    arr_hidden, arr_scores, arr_pred = classify(images, model, array)

    exact = np.array_equal(ref_hidden, arr_hidden) and np.array_equal(ref_scores, arr_scores)
    same_digit = int(np.sum(ref_pred == arr_pred))
    cycles_ok = array.cycles == network_cycles(count, model)

    for number, (a, w, tiles, cycles, use) in enumerate(array.layers, 1):
        base = ArrayMetrics.sequential_baseline(a[0], a[1], w[1])
        print(f"Layer {number}: {a[0]}x{a[1]} @ {w[0]}x{w[1]} tiles={tiles} loop={base} "
              f"array={cycles} speed-up={base / cycles:.4f}x utilisation={use:.2f}%")

    use, _ = ArrayMetrics.calculate(array.cycles, array.useful_macs)
    print(f"Digits total: loop={reference.cycles} array={array.cycles} "
          f"speed-up={reference.cycles / array.cycles:.4f}x utilisation={use:.2f}%")
    for name, pred in (("decimal weights", model["float_pred"]),
                       ("whole numbers, loop", ref_pred),
                       ("whole numbers, array", arr_pred)):
        right = int(np.sum(pred == labels))
        print(f"Accuracy, {name}: {right}/{count} = {100 * right / count:.2f}%")
    print(f"Every hidden value and score identical: {exact}; "
          f"same digit for {same_digit}/{count} images; cycle formula matches: {cycles_ok}")

    # Effect of the number of images sent together, measured on the array model.
    batches_ok = True
    for batch in (1, 4, 7, 16, 64):
        engine = OnArray()
        _, scores, _ = classify(images[:batch], model, engine)
        loop = batch * reference.cycles // count
        batches_ok &= np.array_equal(scores, ref_scores[:batch])
        batches_ok &= engine.cycles == network_cycles(batch, model)
        use, _ = ArrayMetrics.calculate(engine.cycles, engine.useful_macs)
        print(f"Batch {batch}: loop={loop} array={engine.cycles} "
              f"speed-up={loop / engine.cycles:.4f}x utilisation={use:.2f}%")

    write_hex(model, ref_scores, ref_pred)
    ok = fits and exact and same_digit == count and cycles_ok and batches_ok
    print("Digit classifier check:", "PASS" if ok else "FAIL")
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
