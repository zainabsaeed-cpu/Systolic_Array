"""Open the waveforms of the array testbench with the signals already added.

    python3 waveforms.py       Test 1: latency and the first result row
    python3 waveforms.py 2     Test 2: fill, stream and drain
    (Ctrl-C stops it)

Uses the Surfer viewer that comes with the VS Code extension, so no internet
is needed. systolic_array.vcd is written by the testbench (see run_all.sh).
"""

import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

VCD = Path(__file__).resolve().parent / "systolic_array.vcd"
TYPES = {".html": "text/html", ".js": "text/javascript", ".wasm": "application/wasm",
         ".json": "application/json"}
SIGNALS = (["clk", "in_valid"] + [f"view_a{i}" for i in range(4)]
           + ["out_valid"] + [f"view_c{i}" for i in range(4)])
ZOOM = {"1": "zoom_to 20000 140000", "2": "zoom_to 150000 350000"}


def surfer_folder():
    found = sorted(Path.home().glob(".vscode/extensions/surfer-project.surfer-*/surfer"))
    if not found:
        raise SystemExit("The Surfer extension for VS Code is not installed.")
    return found[-1]


def startup_commands(test):
    commands = [f"variable_add systolic_array_tb.{name}" for name in SIGNALS]
    # Surfer calls the signals a, b, c, ... in the order they were added.
    for position, name in enumerate(SIGNALS):
        if name.startswith("view_"):
            commands += [f"item_focus {chr(ord('a') + position)}", "item_set_format Signed"]
    return "\n".join(commands + ["item_unfocus", "toggle_side_panel", ZOOM[test]]) + "\n"


# Added to the viewer page: load the waveform, then run the commands above.
SETUP = b"""
<script type="module">
const pause = ms => new Promise(done => setTimeout(done, ms));
const send = message => window.inject_message(JSON.stringify(message));
while (!window.inject_message || document.hidden) await pause(100);
await pause(1000);
send({LoadWaveformFileFromUrl: [location.origin + "/systolic_array.vcd", "Clear"]});
while (!document.title.includes(".vcd")) await pause(100);  // loaded
await pause(300);
send({SetTimeUnit: "NanoSeconds"});
send({LoadCommandFileFromUrl: location.origin + "/setup.sucl"});
</script>
"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        name = urlparse(self.path).path.lstrip("/") or "index.html"
        if name == "setup.sucl":
            self.reply(self.server.commands.encode(), "text/plain")
            return
        path = VCD if name == VCD.name else self.server.surfer / Path(name).name
        if not path.is_file():
            self.send_error(404)
            return
        body = path.read_bytes()
        if name == "index.html":  # leave out the viewer's visit counter
            body = body.replace(b"//gc.zgo.at/count.js", b"").replace(b"</body>", SETUP + b"</body>")
        self.reply(body, TYPES.get(path.suffix, "application/octet-stream"))

    def reply(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    args = [a for a in sys.argv[1:] if a != "--no-browser"]
    test = args[0] if args else "1"
    if test not in ZOOM:
        raise SystemExit("Choose test 1 or 2.")
    if not VCD.exists():
        raise SystemExit("systolic_array.vcd is missing. Run ./run_all.sh first.")
    for port in range(8360, 8370):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
            break
        except OSError:
            continue
    else:
        raise SystemExit("No free port between 8360 and 8369.")
    server.surfer = surfer_folder()
    server.commands = startup_commands(test)
    url = f"http://localhost:{port}"
    print(f"Waveforms of test {test}: {url}\nPress Ctrl-C to stop.", flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
