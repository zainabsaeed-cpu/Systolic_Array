"""Live demo: type a message or a number and watch the 4x4 array work on it.

    python3 demo.py          opens the page in your browser (Ctrl-C stops it)

The page only draws. Every multiplication is done here by the project's own
ControlUnit and SystolicArray, and each PE's values are recorded every cycle.

Secret text : text -> numbers -> (numbers @ KEY) mod 95 -> scrambled text, and
              (scrambled @ KEY_BACK) mod 95 -> the original text again.
              This is the classic Hill cipher. It is for teaching, not secure.
Read digits : the trained digit network of digit_classifier.py.
"""
import json
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

from control_unit import ControlUnit
from digit_classifier import load_model, relu
from pe import PE

PAGE = Path(__file__).resolve().parent / "demo" / "index.html"
SYMBOLS = 95          # printable characters, from space (32) to ~ (126)
MAX_ROWS = 8          # rows of A per run, so the animation stays short

# The key has determinant 1, so its inverse also has only whole numbers.
KEY = (np.array([[1, 0, 0, 0], [2, 1, 0, 0], [1, 3, 1, 0], [0, 1, 2, 1]])
       @ np.array([[1, 1, 2, 0], [0, 1, 1, 3], [0, 0, 1, 2], [0, 0, 0, 1]]))
KEY_BACK = np.rint(np.linalg.inv(KEY)).astype(int)
assert np.array_equal(KEY @ KEY_BACK, np.eye(4, dtype=int))

MODEL = load_model()


class RecordingPE(PE):
    """A normal PE that also writes down input, weight and sum every cycle."""

    def __init__(self, log):
        super().__init__()
        self.log = log

    def step(self):
        result = super().step()
        self.log += (self.input_register, self.active_weight, self.output_partial_sum)
        return result


def run_on_array(name, a, w):
    """Multiply on the array model; return the result and the recording."""
    a, w = np.asarray(a, dtype=int), np.asarray(w, dtype=int)
    log = []
    unit = ControlUnit(double_buffer=True)
    unit.array.pes = [[RecordingPE(log) for _ in range(4)] for _ in range(4)]
    result = unit.run(a, w).astype(np.int64)
    return result, {
        "name": name, "rows": a.shape[0], "inner": a.shape[1], "cols": w.shape[1],
        "tiles": unit.tile_count, "cycles": unit.cycle_count, "loop": int(a.size * w.shape[1]),
        "a": a.tolist(), "frames": log,
        "match": bool(np.array_equal(result, a @ w)),
    }


def to_text(codes):
    return "".join(chr(32 + int(v)) for v in np.ravel(codes))


def text_demo(text):
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Type a message first.")
    if len(text) > 4 * MAX_ROWS:
        raise ValueError(f"Use at most {4 * MAX_ROWS} characters.")
    if any(not 32 <= ord(ch) <= 126 for ch in text):
        raise ValueError("Use English letters, digits and normal punctuation only.")
    padded = text + " " * (-len(text) % 4)
    codes = np.array([ord(ch) - 32 for ch in padded]).reshape(-1, 4)
    mixed, run1 = run_on_array("Scrambling", codes, KEY)
    secret = mixed % SYMBOLS
    back, run2 = run_on_array("Unscrambling", secret, KEY_BACK)
    back %= SYMBOLS
    return {"runs": [run1, run2], "text": text, "secret": to_text(secret),
            "back": to_text(back)[:len(text)], "ok": bool(np.array_equal(back, codes))}


def digits_demo(request):
    if "pixels" in request:
        images = np.array(request["pixels"])
        if images.shape != (1, 64) or images.dtype.kind != "i" or images.min() < 0 or images.max() > 16:
            raise ValueError("The drawing could not be read. Please draw it again.")
        if images.sum() < 20:
            raise ValueError("Draw a digit first.")
        wanted = [None]
    else:
        text = str(request.get("digits", "")).strip()
        if not text or any(ch not in "0123456789" for ch in text):
            raise ValueError("Type digits only, 0 to 9.")
        if len(text) > MAX_ROWS:
            raise ValueError(f"Use at most {MAX_ROWS} digits.")
        wanted = [int(ch) for ch in text]
        # A random test image of each digit, never one used for training.
        rng = np.random.default_rng()
        images = np.array([MODEL["x_test"][rng.choice(np.flatnonzero(MODEL["y_test"] == d))]
                           for d in wanted])
    sums, run1 = run_on_array("Layer 1", images, MODEL["w1"])
    hidden = relu(sums + MODEL["b1"])
    sums, run2 = run_on_array("Layer 2", hidden, MODEL["w2"])
    scores = sums + MODEL["b2"]
    return {"runs": [run1, run2], "images": images.tolist(), "wanted": wanted,
            "read": scores.argmax(axis=1).tolist()}


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, kind, body):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.split("?")[0] == "/":
            self.reply(200, "text/html; charset=utf-8", PAGE.read_bytes())
        else:
            self.reply(404, "text/plain", b"Not found")

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length", 0))
            if size > 20000:
                raise ValueError("That is too long.")
            request = json.loads(self.rfile.read(size))
            if not isinstance(request, dict):
                raise ValueError("Unexpected request.")
            answer = (text_demo(request.get("text")) if self.path == "/api/text"
                      else digits_demo(request))
            status = 200
        except (ValueError, TypeError) as error:
            answer, status = {"error": str(error)}, 400
        self.reply(status, "application/json", json.dumps(answer).encode())

    def log_message(self, *args):
        pass


def main():
    for port in range(8339, 8349):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    else:
        raise SystemExit("No free port between 8339 and 8348.")
    url = f"http://localhost:{port}"
    print(f"Systolic array demo: {url}\nPress Ctrl-C to stop.", flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
