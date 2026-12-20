"""Add labels to the two Surfer waveform captures in docs/figures/raw/.

The raw PNGs are exact captures of Surfer showing systolic_array.vcd.
This script only draws labels on top. To place a label at the right time,
it finds the clock edges in the picture (green vertical lines in the clk row)
and fits a straight line from time (ns) to pixel x.

Run:  python3 docs/figures/label_figures.py
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
FONT = "/System/Library/Fonts/Supplemental/Arial.ttf"
BOLD = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"

WAVE_LEFT = 400   # waveform area starts right of the names column
CLK_Y = 66        # a pixel row through the middle of the clk trace
ROWS = {          # top and bottom pixel of each group of traces
    "inputs": (87, 292),
    "outputs": (300, 505),
}


def clock_edges(im):
    """x positions of every clk transition (centre of each green line)."""
    xs = [x for x in range(WAVE_LEFT, im.width) if im.getpixel((x, CLK_Y))[1] > 150]
    edges, run = [], [xs[0]]
    for x in xs[1:]:
        if x - run[-1] > 2:
            edges.append(sum(run) / len(run))
            run = []
        run.append(x)
    edges.append(sum(run) / len(run))
    return edges


def time_to_x(im, start_ns, end_ns):
    """Fit x = a*t + b using the clock edges, which are 5 ns apart."""
    edges = clock_edges(im)
    rough = lambda x: start_ns + (x - WAVE_LEFT) / (im.width - WAVE_LEFT) * (end_ns - start_ns)
    pairs = [(round(rough(x) / 5) * 5, x) for x in edges]
    n = len(pairs)
    mt = sum(t for t, _ in pairs) / n
    mx = sum(x for _, x in pairs) / n
    a = sum((t - mt) * (x - mx) for t, x in pairs) / sum((t - mt) ** 2 for t, _ in pairs)
    b = mx - a * mt
    worst = max(abs(a * t + b - x) for t, x in pairs)
    assert worst < 4, f"clock edges do not line up (worst error {worst:.1f} px)"
    return lambda t: a * t + b


def label(raw_name, out_name, title, start_ns, end_ns, draw_marks):
    raw = Image.open(HERE / "raw" / raw_name).convert("RGB")
    to_x = time_to_x(raw, start_ns, end_ns)
    top, bottom = 110, 330
    im = Image.new("RGB", (raw.width, raw.height + top + bottom), (255, 255, 255))
    im.paste(raw, (0, top))
    overlay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    od = ImageDraw.Draw(overlay)
    f_title = ImageFont.truetype(BOLD, 46)
    f = ImageFont.truetype(FONT, 38)
    fb = ImageFont.truetype(BOLD, 38)
    d.text((30, 30), title, font=f_title, fill=(20, 20, 20))
    draw_marks(im, d, od, to_x, top, raw.height, f, fb)
    im = Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")
    im.save(HERE / out_name)
    print("wrote", HERE / out_name)


def bar(d, to_x, t0, t1, y, color, text, f, fb, note=None):
    """A coloured bar under the waveform from t0 to t1 with a caption."""
    x0, x1 = to_x(t0), to_x(t1)
    d.rectangle([x0, y, x1, y + 26], fill=color)
    d.text((x0 + 6, y + 34), text, font=fb, fill=color)
    if note:
        d.text((x0 + 6, y + 80), note, font=f, fill=(60, 60, 60))


def shade(od, to_x, t0, t1, top, height, rgb):
    od.rectangle([to_x(t0), top, to_x(t1), top + height], fill=rgb + (55,))


BLUE, ORANGE, PURPLE, RED = (40, 110, 220), (230, 130, 0), (150, 60, 200), (220, 30, 30)


def marks_test1(im, d, od, to_x, top, h, f, fb):
    y = top + h + 20
    shade(od, to_x, 30, 70, top, h, BLUE)
    shade(od, to_x, 95, 135, top, h, PURPLE)
    bar(d, to_x, 30, 70, y, BLUE, "4 rows of A go in", f, fb,
        "one row per clock edge (35-65 ns)")
    bar(d, to_x, 95, 135, y, PURPLE, "4 result rows come out", f, fb,
        "out_valid = 1, one row per edge")
    # first result row
    x0, x1 = to_x(95), to_x(105)
    o0, o1 = ROWS["outputs"]
    d.rectangle([x0 - 4, top + o0 + 36, x1 + 4, top + o1 + 2], outline=RED, width=7)
    d.text((x0 + 6, y + 124), "red box = first result row: 12 8 7 13", font=fb, fill=RED)
    # latency arrow from the edge that takes row 0 in to the edge that gives its result
    ya = y + 160
    xa, xb = to_x(35), to_x(95)
    d.line([xa, ya, xb, ya], fill=(20, 20, 20), width=5)
    d.polygon([(xb, ya), (xb - 22, ya - 12), (xb - 22, ya + 12)], fill=(20, 20, 20))
    for xx in (xa, xb):
        d.line([xx, ya - 18, xx, ya + 18], fill=(20, 20, 20), width=5)
    d.text((xa + 10, ya + 16), "row 0 enters at the 35 ns edge; its result appears at the 95 ns edge,",
           font=f, fill=(20, 20, 20))
    d.text((xa + 10, ya + 60), "the 7th edge (latency 2N-1 = 7). 4 rows take 4 + 6 = 10 cycles.",
           font=f, fill=(20, 20, 20))


def marks_test2(im, d, od, to_x, top, h, f, fb):
    y = top + h + 20
    shade(od, to_x, 160, 225, top, h, BLUE)
    shade(od, to_x, 225, 280, top, h, ORANGE)
    shade(od, to_x, 280, 345, top, h, PURPLE)
    bar(d, to_x, 160, 225, y, BLUE, "FILL", f, fb, "rows go in, no result yet")
    bar(d, to_x, 225, 280, y, ORANGE, "STREAM", f, fb, "a row in AND a result out")
    d.text((to_x(225) + 6, y + 124), "every edge: all 16 PEs busy", font=f, fill=(60, 60, 60))
    bar(d, to_x, 280, 345, y, PURPLE, "DRAIN", f, fb, "no new rows, last results leave")
    d.text((30, y + 200), "12 signed rows, 1 tile: 12 + 6 = 18 cycles (edges 165-335 ns). Testbench self-check: PASS.",
           font=f, fill=(20, 20, 20))


label("raw_test1.png", "fig1_test1_first_result.png",
      "Figure 1. Test 1 (fixed 4x4 A and W) in Surfer: latency and the first result row",
      20, 140, marks_test1)
label("raw_test2.png", "fig2_test2_fill_stream_drain.png",
      "Figure 2. Test 2 (12 signed rows streamed back to back): fill, stream and drain",
      150, 350, marks_test2)
