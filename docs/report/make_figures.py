"""Draws the report figures. Run: python3 docs/report/make_figures.py"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle
from PIL import Image

HERE = Path(__file__).resolve().parent
OUT = HERE / "figures"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "Arial", "font.size": 11})
INK, GREY, BLUE, ORANGE, AQUA = "#191919", "#666666", "#257de0", "#f47230", "#00b894"
LBLUE, LORANGE, LGREY = "#e3effc", "#fde9de", "#f2f2f2"


def canvas(w, h, xmax, ymax):
    fig, ax = plt.subplots(figsize=(w, h))
    ax.set_xlim(0, xmax); ax.set_ylim(0, ymax); ax.set_aspect("equal"); ax.axis("off")
    return fig, ax

def box(ax, x, y, w, h, text, fill=LGREY, edge=INK, size=11, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.08",
                                fc=fill, ec=edge, lw=1.2))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=size,
            color=INK, weight="bold" if bold else "normal")

def arrow(ax, a, b, color=INK, lw=1.5, style="-|>"):
    ax.annotate("", xy=b, xytext=a, arrowprops=dict(arrowstyle=style, color=color, lw=lw,
                                                    shrinkA=0, shrinkB=0, mutation_scale=12))

def save(fig, name):
    fig.savefig(OUT / name, dpi=220, bbox_inches="tight", facecolor="white", pad_inches=0.08)
    plt.close(fig)


def fig_pe():
    fig, ax = canvas(6.6, 4.3, 13.2, 8.6)
    ax.add_patch(Rectangle((2.6, 1.1), 8.0, 6.3, fc="white", ec=GREY, lw=1.2, ls="--"))
    ax.text(10.4, 7.0, "PE", ha="right", va="center", weight="bold", fontsize=13)
    box(ax, 3.0, 5.6, 1.9, 1.0, "shadow_w", LORANGE, size=10)
    box(ax, 3.0, 4.1, 1.9, 1.0, "active_w", LORANGE, size=10)
    box(ax, 5.6, 4.7, 1.2, 1.1, "MUX")
    box(ax, 7.4, 4.75, 1.0, 1.0, "\u00d7", size=17)
    box(ax, 7.4, 2.95, 1.0, 1.0, "+", size=17)
    box(ax, 7.0, 1.4, 1.8, 0.9, "psum_out", LBLUE, size=10)
    box(ax, 8.95, 1.4, 1.45, 0.9, "a_out,\nswap_out", LBLUE, size=8.5)
    arrow(ax, (4.9, 6.1), (5.6, 5.5)); arrow(ax, (4.9, 4.6), (5.6, 5.0))
    arrow(ax, (3.95, 5.6), (3.95, 5.1), ORANGE)
    ax.text(3.95, 3.55, "shadow is copied\nto active on swap", fontsize=8.5, color=GREY, va="center", ha="center")
    arrow(ax, (6.8, 5.25), (7.4, 5.25)); arrow(ax, (7.9, 4.75), (7.9, 3.95))
    arrow(ax, (7.9, 2.95), (7.9, 2.3)); arrow(ax, (7.9, 1.4), (7.9, 0.45), BLUE)
    ax.text(7.9, 0.2, "partial sum out (south)", ha="center", va="center", fontsize=10)
    ax.plot([6.95, 6.95, 6.95], [8.0, 6.6, 3.45], color=BLUE, lw=1.5)
    arrow(ax, (6.95, 3.45), (7.4, 3.45), BLUE)
    ax.text(6.95, 8.25, "partial sum in (north)", ha="center", va="center", fontsize=10)
    # a_in from the west along the top, to the multiplier and to the a_out register
    ax.plot([1.6, 9.7], [6.85, 6.85], color=BLUE, lw=1.5)
    arrow(ax, (7.9, 6.85), (7.9, 5.75), BLUE); arrow(ax, (9.7, 6.85), (9.7, 2.3), BLUE)
    ax.text(1.5, 6.85, "input a and\nswap flag\n(west)", ha="right", va="center", fontsize=10)
    arrow(ax, (10.4, 1.85), (11.5, 1.85), BLUE)
    ax.text(11.6, 1.85, "to east\nneighbour", ha="left", va="center", fontsize=10)
    arrow(ax, (1.6, 6.1), (3.0, 6.1), ORANGE)
    ax.text(1.5, 5.75, "next weight", ha="right", va="center", fontsize=10)
    save(fig, "pe.png")


def fig_array():
    fig, ax = canvas(6.6, 5.6, 13.2, 11.2)
    s, g, x0, ytop = 1.25, 0.65, 3.9, 8.6
    for r in range(4):
        y = ytop - r*(s+g)
        for d in range(r):
            ax.add_patch(Rectangle((x0-0.95-0.42*(r-d-1)-0.1, y+s/2-0.22), 0.34, 0.44, fc=LGREY, ec=INK, lw=1))
        left = x0-0.95-0.42*(r-1)-0.1 if r else x0-0.6
        arrow(ax, (1.35, y+s/2), (left if r else x0, y+s/2), BLUE)
        if r: arrow(ax, (x0-0.71, y+s/2), (x0, y+s/2), BLUE)
        ax.text(1.25, y+s/2, f"A[m][{r}]", ha="right", va="center", fontsize=10.5)
        for c in range(4):
            x = x0 + c*(s+g)
            box(ax, x, y, s, s, f"PE\nW[{r}][{c}]", LBLUE, size=9.5)
            if c < 3: arrow(ax, (x+s, y+s/2), (x+s+g, y+s/2), BLUE)
            if r < 3: arrow(ax, (x+s/2, y), (x+s/2, y-g), ORANGE)
            if r == 0:
                ax.text(x+s/2, ytop+s+0.62, "0", ha="center", va="center", fontsize=10.5)
                arrow(ax, (x+s/2, ytop+s+0.42), (x+s/2, ytop+s), ORANGE)
    yb = ytop - 3*(s+g)
    for c in range(4):
        x = x0 + c*(s+g) + s/2
        n = 3-c; y = yb
        for d in range(n):
            ax.add_patch(Rectangle((x-0.22, yb-0.72-0.42*d), 0.44, 0.34, fc=LGREY, ec=INK, lw=1))
        if n:
            arrow(ax, (x, yb), (x, yb-0.38), ORANGE)
            arrow(ax, (x, yb-0.72-0.42*(n-1)), (x, 0.65), ORANGE)
        else: arrow(ax, (x, yb), (x, 0.65), ORANGE)
        ax.text(x, 0.35, f"C[m][{c}]", ha="center", va="center", fontsize=10.5)
    ax.text(1.35, 1.75, "grey boxes =\n1-cycle delay\nregisters", ha="center", va="center", fontsize=10, color=GREY)
    ax.text(11.55, 7.6, "inputs\nmove east", color=INK, fontsize=10, va="center")
    arrow(ax, (11.55, 6.95), (12.7, 6.95), BLUE)
    ax.text(11.55, 5.7, "partial sums\nmove south", color=INK, fontsize=10, va="center")
    arrow(ax, (12.1, 5.1), (12.1, 4.1), ORANGE)
    save(fig, "array.png")


def fig_tiling():
    fig, ax = canvas(6.6, 4.1, 31, 19.3)
    def grid(x, y, rows, cols):
        for r in range(rows):
            for c in range(cols):
                ax.add_patch(Rectangle((x+c, y-r-1), 1, 1, fc="white", ec="#cccccc", lw=.5))
    top = 16.6
    tint = [LBLUE, "#c6dffa"]
    for k in range(4):     # strips of A
        w = min(4, 13-4*k)
        ax.add_patch(Rectangle((0.3+4*k, top-9), w, 9, fc=tint[k % 2], ec=INK, lw=1))
        ax.text(0.3+4*k+w/2, top-4.5, ["strip 0", "strip 1", "strip 2", "3"][k], ha="center", va="center", fontsize=9.5)
    ax.add_patch(Rectangle((13.3, top-9), 3, 9, fc="white", ec=GREY, lw=1, ls="--"))
    ax.text(14.8, top-4.5, "zeros", ha="center", va="center", fontsize=9.5, color=GREY)
    ax.text(7.8, top+0.9, "A: 9 rows \u00d7 13 columns", ha="center", fontsize=10.5, weight="bold")
    ax.text(17.45, top-4.5, "\u00d7", fontsize=16, ha="center", va="center")
    x = 18.6; n = 0
    for nt in range(2):    # tiles of W
        for k in range(4):
            n += 1
            ax.add_patch(Rectangle((x+4*nt, top-4*k-4), 4, 4, fc="white", ec=GREY, lw=1, ls="--"))
            h, w = min(4, 13-4*k), min(4, 6-4*nt)
            ax.add_patch(Rectangle((x+4*nt, top-4*k-h), w, h, fc=[LORANGE, "#fbd3bd"][(k+nt) % 2], ec=INK, lw=1))
            ax.text(x+4*nt+w/2, top-4*k-h/2, str(n), ha="center", va="center", fontsize=11 if h > 1 else 8.5, weight="bold")
    ax.text(x+4, top+0.9, "W: 13 rows \u00d7 6 columns", ha="center", fontsize=10.5, weight="bold")
    ax.text(0.3, 4.6, "Tiles 1 to 4 use strips 0 to 3 of A and are added\ninto columns 0-3 of C. Tiles 5 to 8 use the same\n"
            "strips again and are added into columns 4-5.\nDashed areas are padding (zeros).",
            fontsize=10, va="center", color=INK, linespacing=1.4)
    save(fig, "tiling.png")


def fig_controller():
    fig, ax = canvas(6.6, 4.5, 16.5, 11.2)
    box(ax, 0.3, 7.6, 2.9, 1.5, "A memory", LORANGE); box(ax, 0.3, 5.1, 2.9, 1.5, "W memory", LORANGE)
    box(ax, 6.0, 5.1, 4.2, 4.0, "4\u00d74 systolic\narray", LBLUE, bold=True, size=12)
    box(ax, 13.0, 6.6, 3.2, 1.5, "C memory", LORANGE)
    box(ax, 6.0, 9.75, 4.2, 1.1, "tag pipeline (7 stages)", size=8.5)
    arrow(ax, (3.2, 8.35), (6.0, 8.35), BLUE); ax.text(4.6, 8.65, "4 values", ha="center", fontsize=9)
    arrow(ax, (3.2, 5.85), (6.0, 5.85), BLUE); ax.text(4.6, 6.15, "16 weights", ha="center", fontsize=9)
    arrow(ax, (10.2, 7.35), (13.0, 7.35), BLUE); ax.text(11.6, 7.65, "1 result row", ha="center", fontsize=9)
    ax.text(11.6, 6.95, "write or add", ha="center", va="center", fontsize=9, color=GREY)
    ax.plot([10.2, 14.6], [10.3, 10.3], color=INK, lw=1.5); arrow(ax, (14.6, 10.3), (14.6, 8.1))
    ax.text(12.4, 10.55, "row, columns, first?", ha="center", fontsize=9)
    ax.add_patch(Rectangle((0.3, 0.2), 15.9, 3.7, fc="white", ec=GREY, lw=1.2, ls="--"))
    ax.text(0.55, 3.45, "Controller state machine", fontsize=10.5, weight="bold", va="center")
    xs = [0.8, 4.8, 8.8, 12.8]
    for x, t in zip(xs, ["IDLE", "LOAD", "STREAM", "DRAIN"]): box(ax, x, 1.5, 2.2, 1.1, t, LGREY, bold=True, size=10)
    for a, t in zip(xs, ["start", "1 cycle", "last row"]):
        arrow(ax, (a+2.2, 2.05), (a+4.0, 2.05)); ax.text(a+3.1, 2.3, t, ha="center", fontsize=8.5)
    ax.plot([13.9, 13.9, 1.9], [1.5, 0.75, 0.75], color=INK, lw=1.5); arrow(ax, (1.9, 0.75), (1.9, 1.5))
    ax.text(8.0, 0.95, "last result row written: done = 1", ha="center", fontsize=9)
    arrow(ax, (8.1, 3.9), (8.1, 5.1)); ax.text(8.3, 4.5, "load, valid and swap signals", fontsize=9, va="center")
    save(fig, "controller.png")


def fig_speedup():
    # Values printed by the Python model (control_unit.py), current and original.
    work = ["10\u00d7784\u00d71", "64\u00d764\u00d764"]
    series = [("Original (not pipelined)", [0.8333, 4.0], BLUE),
              ("Pipelined, single-buffered", [2.3529, 14.4225], ORANGE),
              ("Pipelined, double-buffered", [3.9858, 15.9932], AQUA)]
    fig, ax = plt.subplots(figsize=(6.6, 3.3))
    for i, (name, vals, col) in enumerate(series):
        ys = [g*1.1 + i*0.27 for g in range(2)]
        ax.barh(ys, vals, height=0.235, color=col, label=name, zorder=2)
        for y, v in zip(ys, vals):
            ax.text(v+0.14, y, f"{v:.2f}\u00d7", va="center", fontsize=9, color=INK,
                    bbox=dict(fc="white", ec="none", pad=0.6), zorder=4)
    ax.axvline(16, color=GREY, lw=1.5, ls=(0, (6, 4)), zorder=1)
    ax.text(15.85, -0.36, "Limit with 16 PEs: 16\u00d7", ha="right", va="center", fontsize=9.5, color=GREY)
    ax.set_ylim(1.85, -0.55); ax.set_xlim(0, 18.2)
    ax.set_yticks([0.27, 1.37], work); ax.set_xticks([0, 4, 8, 12, 16])
    ax.set_xlabel("Speed-up over one MAC per cycle", color=GREY)
    ax.grid(axis="x", color="#e5e5e5", lw=0.8, zorder=0); ax.set_axisbelow(True)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#cccccc"); ax.tick_params(length=0, colors=INK)
    fig.legend(*ax.get_legend_handles_labels(), loc="upper center", ncol=3, frameon=False,
               fontsize=9, bbox_to_anchor=(0.53, 1.03), handlelength=1.1, columnspacing=1.2)
    fig.subplots_adjust(top=0.9)
    save(fig, "speedup.png")


def fig_digits():
    """One correct image of every digit, and every mistake on the test set."""
    import numpy as np
    m = np.load(HERE.parents[1] / "digits" / "digits_model.npz")
    hidden = np.maximum(m["x_test"] @ m["w1"] + m["b1"], 0)
    pred, true = (hidden @ m["w2"] + m["b2"]).argmax(axis=1), m["y_test"]
    good = [np.flatnonzero((true == d) & (pred == d))[0] for d in range(10)]
    bad = np.flatnonzero(pred != true)
    cols = max(10, len(bad))
    fig, axes = plt.subplots(2, cols, figsize=(6.6, 2.1))
    for ax in axes.ravel(): ax.axis("off")
    for row, items in enumerate((good, bad)):
        for ax, i in zip(axes[row], items):
            ax.imshow(m["x_test"][i].reshape(8, 8), cmap="gray_r", vmin=0, vmax=16)
            ax.set_title(str(true[i]) if row == 0 else f"{true[i]} \u2192 {pred[i]}", fontsize=10, color=INK, pad=3)
    fig.text(0.125, 0.99, "Recognised correctly", fontsize=10, weight="bold", color=INK)
    fig.text(0.125, 0.475, f"All {len(bad)} mistakes (real digit \u2192 answer given)", fontsize=10, weight="bold", color=INK)
    fig.subplots_adjust(hspace=0.75, wspace=0.15, top=0.88, bottom=0.02)
    save(fig, "digits.png")


def crop_waveforms():
    """Remove the drawn-in titles: the report has its own numbered captions."""
    src = HERE.parent / "figures"
    for a, b, bottom in (("fig1_test1_first_result.png", "wave_test1.png", 945),
                         ("fig2_test2_fill_stream_drain.png", "wave_test2.png", 925)):
        im = Image.open(src / a).convert("RGB")
        im.crop((0, 108, im.width, bottom)).save(OUT / b)


if __name__ == "__main__":
    fig_pe(); fig_array(); fig_tiling(); fig_controller(); fig_speedup(); fig_digits(); crop_waveforms()
    print("Figures written to", OUT)
