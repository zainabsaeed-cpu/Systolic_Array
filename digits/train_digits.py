"""Trains the small digit network and saves it as whole numbers.

Run once:  python3 digits/train_digits.py     (needs scikit-learn)
Writes digits/digits_model.npz, which digit_classifier.py uses. That file is
kept in the project, so the classifier itself only needs NumPy.

Network:  64 pixels -> 32 hidden values (ReLU) -> 10 scores, one per digit.
Dataset:  scikit-learn's handwritten digits, 1797 images of 8x8 pixels with
          values 0..16. 80% are used for training, 20% only for testing.
"""
from pathlib import Path

import numpy as np
from sklearn.datasets import load_digits
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier

SEED = 339
HIDDEN = 32
PIXEL_MAX = 16     # pixels are whole numbers 0..16
WEIGHT_MAX = 127   # largest whole-number weight (fits in 8 bits)


def to_integers(weights, biases, input_scale):
    """Turn one trained layer into whole numbers.

    Every weight is multiplied by the same scale and rounded. The layer's
    inputs are input_scale times too big, so its outputs are
    input_scale * scale times too big; the bias must grow by the same amount.
    Scaling all scores equally does not change which score is the largest.
    """
    scale = WEIGHT_MAX / np.abs(weights).max()
    w_int = np.rint(weights * scale).astype(np.int64)
    b_int = np.rint(biases * scale * input_scale).astype(np.int64)
    return w_int, b_int, scale * input_scale


def main():
    data = load_digits()
    pixels = data.data.astype(np.int64)
    x_train, x_test, y_train, y_test = train_test_split(
        pixels, data.target, test_size=0.2, stratify=data.target, random_state=SEED
    )

    net = MLPClassifier(hidden_layer_sizes=(HIDDEN,), activation="relu",
                        max_iter=1000, random_state=SEED)
    net.fit(x_train / PIXEL_MAX, y_train)
    float_pred = net.predict(x_test / PIXEL_MAX)

    w1, b1, scale1 = to_integers(net.coefs_[0], net.intercepts_[0], PIXEL_MAX)
    w2, b2, _ = to_integers(net.coefs_[1], net.intercepts_[1], scale1)

    out = Path(__file__).resolve().parent / "digits_model.npz"
    np.savez_compressed(out, w1=w1, b1=b1, w2=w2, b2=b2,
                        x_test=x_test, y_test=y_test, float_pred=float_pred)
    print("Training images:", len(x_train), " test images:", len(x_test))
    print("Training steps (epochs):", net.n_iter_)
    print(f"Training accuracy: {100 * net.score(x_train / PIXEL_MAX, y_train):.2f}%")
    print(f"Test accuracy, decimal weights: {100 * np.mean(float_pred == y_test):.2f}%")
    print("Saved", out.name)


if __name__ == "__main__":
    main()
