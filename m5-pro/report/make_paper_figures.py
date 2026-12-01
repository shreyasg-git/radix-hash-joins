"""Draws the report's data graphs (figures 3 to 10, 12 and 13, and 5a, 5b and 13a) with the axes of the graphs in
Boncz, Manegold and Kersten (VLDB 1999): the same quantity on each axis (total time in
ms, number of bits, table size), the same log scales, a box around the plot with ticks
on all 4 sides, no grid, no title inside the plot, the legend in a corner with the line
sample after its label, and hardware limits drawn as dotted lines labelled above the
plot. Unlike the paper, the lines are in colour: the same 4 colours as the experiment
reports (analysis/report_lib.py). Each line also keeps its own symbol and dash pattern,
so the lines can be told apart without colour.

Figures 5b, 8 to 10 (the tuner) and 12, 13 and 13a (MonetDB) have no twin in the paper. Their y
axis is the time per row, because that is what the tuner makes as small as possible, and
the tables in those sections are in time per row too.

It only reads saved results (results/, tuner/ and monetdb/ runs); no experiment runs
again, and nothing outside report/figures/ is written.

    python3 report/make_paper_figures.py      (from m5-pro/)
"""
import csv
import math
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter, NullLocator  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
M5 = HERE.parent
RESULTS = M5 / "results"
OUT = HERE / "figures"
# The runs that the report's tables quote.
TUNER = M5 / "tuner/runs/apple-m5_2026-11-23_100003"  # Table 12
RACE = M5 / "tuner/paper-race/runs/apple-m5_2026-11-24_120145"  # Table 13
MONETDB_1 = M5 / "monetdb/exp1-monetdb-join/runs/apple-m5_2026-11-26_044643_step4"  # Table 14
MONETDB_2 = M5 / "monetdb/exp2-boncz-radix/runs/apple-m5_2026-11-26_050245_step3"  # Table 16
MONETDB_3 = M5 / "monetdb/exp3-fair-join/runs/apple-m5_2026-12-01_153853"  # Tables 16b and 16c
TUNER_BIG = M5 / "tuner/runs/apple-m5_2026-12-01_153945_big"  # Table 12's last row: ./tune.sh --big
SMALL = "04b-radix-join-small-tables"  # Table 3a
TUNER_SIZES = (1048576, 4194304, 16777216)  # the 3 sizes the tuner searched
BIG_SIZE = 1 << 26  # the one size of ./tune.sh --big

WIDTH = 5.0  # inches; build_docx.js shows each figure at the size saved in the file
L1_BYTES, L2_BYTES, LINE_BYTES = 128 * 1024, 16 * 1024 * 1024, 128  # the M5's fast cores
# Pages of 16 KiB the M5's fast core can look up quickly (its TLB): 160 in the first level, 3,072 in the
# second. macOS does not report these; they were measured with report/probes/tlb_probe.c (results next to it).
TLB1_PAGES, TLB2_PAGES = 160, 3072
TABLE_BYTES_PER_ROW = 8 + 4 + 4 * 2.9  # simple join's hash table per row, as in analysis/analyze_radix_join.py

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Helvetica", "Arial"], "font.size": 8.5,
    "axes.linewidth": 0.7, "axes.edgecolor": "black", "axes.labelsize": 8.5, "axes.grid": False,
    "xtick.direction": "in", "ytick.direction": "in", "xtick.top": True, "ytick.right": True,
    "xtick.major.size": 4, "ytick.major.size": 4, "xtick.minor.size": 2, "ytick.minor.size": 2,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.minor.width": 0.5, "ytick.minor.width": 0.5,
    "lines.linewidth": 1.3, "lines.markeredgewidth": 1.0, "legend.frameon": False, "legend.fontsize": 8,
    "savefig.dpi": 200,
})

# The 4 series colours of the experiment reports (SERIES in analysis/report_lib.py).
COLOURS = ["#2a78d6", "#eb6834", "#1baf7a", "#6250d6"]
LIMIT = "#8a8984"  # the dotted hardware-limit lines

# One look per line, as in the paper: a symbol and a dash pattern.
LOOKS = [
    dict(marker="+", linestyle="-", markersize=6),
    dict(marker="x", linestyle=(0, (4, 2)), markersize=4.5),
    dict(marker=(6, 2, 0), linestyle=(0, (1, 1.5)), markersize=6),  # an asterisk, dotted line
    dict(marker="s", linestyle=(0, (5, 2, 1, 2)), markersize=4, markerfacecolor="white"),
    dict(marker="o", linestyle=(0, (2, 2)), markersize=4, markerfacecolor="black"),
    dict(marker="^", linestyle="-", markersize=4.5, markerfacecolor="black"),
]


def read_csv(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def read(path):
    return read_csv(RESULTS / path)


def lowest(ax, x, y, label=None):
    """A circle around the lowest point of a curve, as the paper's Figure 12 marks its minimums."""
    ax.plot([x], [y], marker="o", markersize=11, markerfacecolor="none", markeredgecolor="black",
            markeredgewidth=0.9, linestyle="none", zorder=5, label=label)


def sizes_axis(ax, sizes):
    """x axis of exact table sizes, log scale."""
    ax.set_xscale("log", base=2)
    log_axis(ax.xaxis, sizes, [f"{n:,}" for n in sizes])
    ax.set_xlim(sizes[0] / 1.35, sizes[-1] * 1.35)
    ax.set_xlabel("rows per table (log scale)")


def number(v, _=None):
    return f"{v:,.0f}" if v >= 1 else f"{v:g}"


def line(ax, xs, ys, series, label, look=None):
    """Series number `series` gets the colour of that number; `look` picks another symbol and dash pattern."""
    style = dict(LOOKS[series if look is None else look])
    if style.get("markerfacecolor") == "black":
        style["markerfacecolor"] = COLOURS[series]
    ax.plot(xs, ys, color=COLOURS[series], label=label, **style)


def limit(ax, x, label):
    """A hardware limit: a dotted vertical line, labelled above the plot as in the paper's Figure 9."""
    ax.axvline(x, color=LIMIT, linewidth=0.9, linestyle=(0, (1, 2)), zorder=0)
    if label:
        ax.text(x, 1.015, label, transform=ax.get_xaxis_transform(), ha="center", va="bottom", fontsize=8,
                color="#55544f")


def legend(ax, **kw):
    # A white box with no border, so a dotted limit line never runs through the legend's text.
    ax.legend(markerfirst=False, handlelength=3.2, borderaxespad=0.6, frameon=True, facecolor="white",
              edgecolor="none", framealpha=1, **kw)


def log_axis(axis, ticks, labels=None):
    axis.set_major_locator(FixedLocator(ticks))
    axis.set_major_formatter(FuncFormatter(lambda v, i: labels[i] if labels else number(v)))
    axis.set_minor_locator(NullLocator())


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)
    print("wrote", OUT / name)


def fig03():
    """Like the paper's Figure 3: elapsed time of a scan against the stride."""
    rows = [r for r in read("01-stride-scan/summary.csv") if r["condition"] == "flushed"]
    pts = sorted((int(r["stride_bytes"]), float(r["median_ms"])) for r in rows if int(r["stride_bytes"]) <= 256)
    fig, ax = plt.subplots(figsize=(WIDTH, 2.9))
    line(ax, [p[0] for p in pts], [p[1] for p in pts], 0, "Apple M5, 128-byte cache lines, cache emptied first")
    ax.set(xlabel="stride in bytes (gap between two reads)", ylabel="elapsed time in ms",
           xlim=(0, 262), ylim=(0, 1.2), xticks=[0, 50, 100, 150, 200, 250])
    legend(ax, loc="upper left")
    save(fig, "fig03-stride-scan.png")


def fig04():
    """Like the bottom panel of the paper's Figure 9: total time of radix-cluster against the number of bits."""
    rows = [r for r in read("03-radix-partition/summary.csv") if r["page_mode"] == "default"]
    n = 2 ** 24  # rows=16777216 in results/03-radix-partition/environment.txt
    fig, ax = plt.subplots(figsize=(WIDTH, 3.1))
    for look, passes in enumerate((1, 2, 3)):
        pts = sorted((int(r["total_bits"]), float(r["median_ns_per_row"]) * n / 1e6)
                     for r in rows if int(r["passes"]) == passes)
        line(ax, [p[0] for p in pts], [p[1] for p in pts], look, f"{passes} pass{'es' if passes > 1 else ''}")
    limit(ax, math.log2(TLB1_PAGES), "TLB1")
    limit(ax, math.log2(L1_BYTES / LINE_BYTES), "L1")
    limit(ax, math.log2(TLB2_PAGES), "TLB2")
    limit(ax, math.log2(L2_BYTES / LINE_BYTES), "L2")
    ax.set_yscale("log")
    log_axis(ax.yaxis, [10, 20, 50, 100, 200])
    ax.set(xlabel="number of radix bits", ylabel="total time in ms (log scale)", xlim=(-0.5, 20.5), ylim=(10, 200),
           xticks=[0, 5, 10, 15, 20])
    ax.set_xticks(range(0, 21), minor=True)
    legend(ax, loc="lower right")
    save(fig, "fig04-radix-passes.png")


def fig05():
    """Like the paper's Figure 13: total time of each join against the table size, both axes log."""
    rows = read("04-radix-join/summary.csv")
    simple = {int(r["rows_per_input"]): float(r["total_median_ms"]) for r in rows if r["algorithm"] == "simple"}
    radix = {}
    for r in rows:
        if r["algorithm"] == "radix":
            k = int(r["rows_per_input"])
            radix[k] = min(radix.get(k, math.inf), float(r["total_median_ms"]))
    sizes = sorted(simple)
    fig, ax = plt.subplots(figsize=(WIDTH, 3.2))
    line(ax, [s / 1e6 for s in sizes], [simple[s] for s in sizes], 0, "simple hash join", look=1)
    line(ax, [s / 1e6 for s in sizes], [radix[s] for s in sizes], 1, "radix join, best setting", look=5)
    limit(ax, L2_BYTES / TABLE_BYTES_PER_ROW / 1e6, "L2")
    ax.set_xscale("log")
    ax.set_yscale("log")
    log_axis(ax.xaxis, [s / 1e6 for s in sizes], [f"{s / 1e6:g}" for s in sizes])
    log_axis(ax.yaxis, [1, 10, 100, 1000])
    ax.set(xlabel="rows per table, in millions (log scale)", ylabel="total time in ms (log scale)",
           xlim=(0.08, 40), ylim=(0.5, 2000))
    legend(ax, loc="upper left")
    save(fig, "fig05-simple-vs-radix.png")


def fig05b():
    """Experiment 4b: time per row of the simple join, the fastest radix setting and the slowest one,
    at small sizes. Medians of 15 runs, from the raw timings."""
    runs = {}
    for r in read(f"{SMALL}/timings.csv"):
        k = (int(r["rows_per_input"]), r["algorithm"], int(r["total_bits"]), int(r["passes"]))
        runs.setdefault(k, []).append(float(r["total_ms"]))
    med = {k: sorted(v)[len(v) // 2] * 1e6 / k[0] for k, v in runs.items()}  # 15 runs: the middle one, ns per row
    sizes = sorted({k[0] for k in med})
    simple = [next(v for k, v in med.items() if k[0] == n and k[1] == "simple") for n in sizes]
    best = [min(v for k, v in med.items() if k[0] == n and k[1] == "radix") for n in sizes]
    worst = [med[(n, "radix", 2, 2)] for n in sizes]
    fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
    line(ax, sizes, simple, 0, "simple hash join", look=1)
    line(ax, sizes, best, 1, "radix join, fastest setting", look=5)
    line(ax, sizes, worst, 2, "radix join, 2 bits in 2 passes", look=2)
    limit(ax, L1_BYTES / TABLE_BYTES_PER_ROW, "L1")
    ax.set_xscale("log")
    log_axis(ax.xaxis, [1e3, 1e4, 1e5, 1e6], ["1,000", "10,000", "100,000", "1,000,000"])
    ax.set(xlabel="rows per table (log scale)", ylabel="median time per row in ns", xlim=(800, 1.25e6),
           ylim=(0, 28), yticks=[0, 5, 10, 15, 20, 25])
    legend(ax, loc="upper left")
    save(fig, "fig05b-small-tables.png")


def fig05a():
    """Experiment 5: total time and speed-up of both joins against the number of threads."""
    rows = [r for r in read("05-parallel-join/summary.csv") if r["phase"] == "total"]
    threads = sorted({int(r["threads"]) for r in rows})
    ms = {(r["algorithm"], int(r["threads"])): float(r["median_ms"]) for r in rows}
    fig, (left, right) = plt.subplots(1, 2, figsize=(WIDTH, 2.6))
    for ax in (left, right):
        ax.set_xscale("log", base=2)
        log_axis(ax.xaxis, threads, [str(t) for t in threads])
        ax.set_xlim(0.85, 9.4)
        ax.set_xlabel("threads")
        limit(ax, 4, "4 fast cores")
    for k, (name, label, look) in enumerate((("simple", "simple hash join", 1), ("radix", "radix join", 5))):
        line(left, threads, [ms[name, t] for t in threads], k, label, look=look)
        line(right, threads, [ms[name, 1] / ms[name, t] for t in threads], k, label, look=look)
    right.plot(threads, threads, color=LIMIT, linewidth=0.9, linestyle=(0, (4, 2)), zorder=0, label="perfect")
    left.set(ylabel="total time in ms", ylim=(0, 550))
    right.set(ylabel="times faster than 1 thread", ylim=(0, 8.6))
    right.set_yticks([1, 2, 4, 6, 8])
    legend(left, loc="upper right")
    legend(right, loc="upper left")
    fig.tight_layout(w_pad=1.5)
    save(fig, "fig05a-threads.png")


def fig06():
    """No graph in the paper matches this one. Same content as before, in the paper's style:
    one panel per join, sharing the x axis, as the paper stacks its panels."""
    rows = read("06-bucket-sweep/summary.csv")
    t = {(r["join"], int(r["rows_per_input"]), float(r["rows_per_bucket"])): float(r["total_median_ms"]) for r in rows}
    loads = sorted({k[2] for k in t})
    sizes = sorted({k[1] for k in t})
    labels = {0.0625: "1/16", 0.125: "1/8", 0.25: "1/4", 0.5: "1/2"}
    fig, axes = plt.subplots(2, 1, figsize=(WIDTH, 4.9), sharex=True, gridspec_kw={"hspace": 0.06})
    top = 1.0
    for ax, join in zip(axes, ("simple", "radix")):
        for look, n in enumerate(sizes):
            ls = [x for x in loads if (join, n, x) in t]
            best = min(t[join, n, x] for x in ls)
            ys = [t[join, n, x] / best for x in ls]
            top = max(top, max(ys))
            line(ax, ls, ys, look, f"{n:,} rows")
        limit(ax, 0.5, "Week 2" if join == "simple" else None)
        limit(ax, 4.0, "d28429e" if join == "simple" else None)
        ax.text(0.03, 0.93, f"{join} hash join", transform=ax.transAxes, va="top", fontsize=8.5)
        ax.set_xscale("log", base=2)
        ax.set_yscale("log", base=2)
        ax.set_ylabel("time ÷ fastest setting")
    ticks = [v for v in (1, 1.5, 2, 3, 4, 8, 16, 32, 64) if v <= top * 1.1]
    for ax in axes:
        log_axis(ax.yaxis, ticks, [f"{v:g}" for v in ticks])
        ax.set_ylim(0.9, top * 1.25)
    log_axis(axes[1].xaxis, loads, [labels.get(x, f"{x:g}") for x in loads])
    axes[1].set_xlabel("rows per bucket (log scale)")
    legend(axes[0], loc="upper center", bbox_to_anchor=(0.45, 1.0))
    save(fig, "fig06-rows-per-bucket.png")


def fig07():
    """No graph in the paper matches this one. Same content as before, in the paper's style."""
    fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
    for look, (folder, label) in enumerate((("02-simple-hash-join-collisions", "1/2 row per bucket (Week 2)"),
                                            ("02-simple-hash-join-quarter-buckets-collisions",
                                             "4 rows per bucket (commit d28429e)"))):
        pts = sorted((int(r["data_bytes"]) / 2 ** 20, float(r["ns_per_row"])) for r in read(f"{folder}/summary.csv"))
        line(ax, [p[0] for p in pts], [p[1] for p in pts], look, label)
    limit(ax, L1_BYTES / 2 ** 20, "L1")
    limit(ax, L2_BYTES / 2 ** 20, "L2")
    ax.set_xscale("log")
    log_axis(ax.xaxis, [0.01, 0.1, 1, 10, 100])
    ax.set(xlabel="data size in MiB: both tables plus the hash table (log scale)",
           ylabel="ns per row (median of 7 runs)", ylim=(0, 60))
    legend(ax, loc="upper left")
    save(fig, "fig07-collisions.png")


def fig08():
    """The curve the tuner makes as small as possible: stage A's median time per row against the
    number of bits, one line per number of passes and one panel per table size (like the paper's
    Figure 12, which also circles each curve's lowest point)."""
    st = read_csv(TUNER / "stages.csv") + read_csv(TUNER_BIG / "stages.csv")
    paper = {int(r["rows_per_input"]): int(r["bits"]) for r in read_csv(RACE / "summary.csv") if r["label"] == "paper"}
    # The race has no 2^26 row; the paper's bit formula (see the race) is the smallest B with
    # rows x 12 bytes / 2^B <= the first cache.
    paper[BIG_SIZE] = math.ceil(math.log2(BIG_SIZE * 12 / L1_BYTES))
    t = lambda r: float(r["median_ns_per_row"])  # noqa: E731
    fig, axes = plt.subplots(4, 1, figsize=(WIDTH, 8.0), sharex=True, gridspec_kw={"hspace": 0.07})
    for k, (ax, n) in enumerate(zip(axes, TUNER_SIZES + (BIG_SIZE,))):
        a = [r for r in st if int(r["rows_per_input"]) == n and r["stage"] == "A"]
        for i, p in enumerate((1, 2, 3)):
            pts = sorted((int(r["bits"]), t(r)) for r in a if int(r["passes"]) == p)
            line(ax, [x for x, _ in pts], [y for _, y in pts], i, f"{p} pass{'es' if p > 1 else ''}")
        nocut = next(t(r) for r in a if r["passes"] == "0")
        ax.axhline(nocut, color=LIMIT, linewidth=0.9, linestyle=(0, (4, 3)), zorder=0,
                   label="no partitioning" if k == 0 else None)
        best = min((r for r in a if r["passes"] != "0"), key=t)
        lowest(ax, int(best["bits"]), t(best), "lowest point of stage A" if k == 0 else None)
        ax.axvline(paper[n], color=LIMIT, linewidth=0.9, linestyle=(0, (1, 2)), zorder=0)
        ax.text(paper[n] - 0.25, 0.95, "paper's formula", transform=ax.get_xaxis_transform(), ha="right",
                va="top", fontsize=7.5, color="#55544f")
        ax.text(0.985, 0.05, f"{n:,} rows" + (" (separate run)" if n == BIG_SIZE else ""), transform=ax.transAxes,
                ha="right", va="bottom", fontsize=8.5)
        ax.set_yscale("log")
        log_axis(ax.yaxis, [10, 15, 20, 30, 40, 50])
        ax.set_ylim(8.5, 56)
    axes[-1].set(xlabel="number of radix bits", xlim=(-0.5, 18.7), xticks=[0, 5, 10, 15])
    axes[-1].set_xticks(range(0, 19), minor=True)
    fig.supylabel("median time per row in ns (log scale)", fontsize=8.5, x=0.035)
    legend(axes[0], loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=3, fontsize=7.5)  # above the plot
    save(fig, "fig08-tuner-bits.png")


def fig09():
    """Stage B: the time per row against rows per bucket. At each fill level the line takes the
    fastest of the 4 bit counts that stage A passed on."""
    st = read_csv(TUNER / "stages.csv") + read_csv(TUNER_BIG / "stages.csv")
    names = {0.125: "1/8", 0.25: "1/4", 0.5: "1/2"}
    fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
    for i, n in enumerate(TUNER_SIZES + (BIG_SIZE,)):
        b = [r for r in st if int(r["rows_per_input"]) == n and r["stage"] == "B"]
        fills = sorted({float(r["rows_per_bucket"]) for r in b})
        ys = [min(float(r["median_ns_per_row"]) for r in b if float(r["rows_per_bucket"]) == f) for f in fills]
        line(ax, fills, ys, i, f"{n:,} rows" + (" (separate run)" if n == BIG_SIZE else ""))
        lowest(ax, fills[ys.index(min(ys))], min(ys), "lowest point" if i == 3 else None)
    limit(ax, 0.5, "stage A used 1/2")
    ax.set_xscale("log", base=2)
    log_axis(ax.xaxis, fills, [names.get(f, f"{f:g}") for f in fills])
    ax.set(xlabel="rows per bucket (log scale)", ylabel="median time per row in ns", ylim=(0, 27),
           xlim=(0.1, 5), yticks=[0, 5, 10, 15, 20, 25])
    legend(ax, loc="lower right")
    save(fig, "fig09-tuner-buckets.png")


def fig10():
    """The race: the tuner's pick against the paper's formula, and the paper's bits in 1 pass."""
    rows = read_csv(RACE / "summary.csv")
    sizes = sorted({int(r["rows_per_input"]) for r in rows})
    fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
    for i, (label, name, look) in enumerate((("tuner", "tuner's pick", 0), ("paper", "paper's formula (2 passes)", 1),
                                             ("paper-1-pass", "paper's bits in 1 pass", 2),
                                             ("no-cutting", "no partitioning", 3))):
        ys = [float(next(r for r in rows if int(r["rows_per_input"]) == n and r["label"] == label)["mean_ns_per_row"])
              for n in sizes]
        line(ax, sizes, ys, i, name, look)
        print(f"  race {label}: " + ", ".join(f"{y:.2f}" for y in ys))
    sizes_axis(ax, sizes)
    ax.set(ylabel="time per row in ns (average of 10 rounds)", ylim=(0, 26))
    legend(ax, loc="lower right", ncols=2)
    save(fig, "fig10-tuner-race.png")


def fig12():
    """MonetDB experiment 1: MonetDB's own join against the tuner's pick."""
    rows = read_csv(MONETDB_1 / "summary.csv")
    sizes = sorted({int(r["rows_per_input"]) for r in rows})
    fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
    for i, (label, name, look) in enumerate((("tuner", "tuner's pick (radix join)", 0),
                                             ("monetdb", "MonetDB's join (one big hash table)", 1))):
        ys = [float(next(r for r in rows if int(r["rows_per_input"]) == n and r["label"] == label)["mean"])
              for n in sizes]
        line(ax, sizes, ys, i, name, look)
    sizes_axis(ax, sizes)
    ax.set(ylabel="time per row in ns (average of 10 rounds)", ylim=(0, 100))
    legend(ax, loc="upper left")
    save(fig, "fig12-monetdb-join.png")


def fig13():
    """MonetDB experiment 2: Boncz's 2007 radix join at 2 settings against the tuner's join."""
    rows = read_csv(MONETDB_2 / "summary.csv")
    sizes = sorted({int(r["rows_per_input"]) for r in rows})
    fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
    for i, (label, name, look) in enumerate((("tuner", "tuner's join, tuner's bits", 0),
                                             ("boncz-tuner", "Boncz's 2007 join, tuner's bits", 1),
                                             ("boncz-paper", "Boncz's 2007 join, paper's formula", 2))):
        ys = [float(next(r for r in rows if int(r["rows_per_input"]) == n and r["label"] == label)["mean"])
              for n in sizes]
        line(ax, sizes, ys, i, name, look)
    sizes_axis(ax, sizes)
    ax.set(ylabel="time per row in ns (average of 10 rounds)", ylim=(0, 15))
    legend(ax, loc="lower right")
    save(fig, "fig13-boncz-join.png")


def fig13a():
    """MonetDB experiment 3: MonetDB's join, and our 2 joins doing MonetDB's job, and the tuner's join."""
    rows = read_csv(MONETDB_3 / "summary.csv")
    sizes = sorted({int(r["rows_per_input"]) for r in rows})
    fig, ax = plt.subplots(figsize=(WIDTH, 3.0))
    for i, (label, name, look) in enumerate((("monetdb", "MonetDB's join", 1),
                                             ("simple-pairs", "our simple join, MonetDB's job", 0),
                                             ("radix-pairs", "our radix join, MonetDB's job", 2),
                                             ("tuner", "tuner's join, as in experiment 1", 3))):
        ys = [float(next(r for r in rows if int(r["rows_per_input"]) == n and r["label"] == label)["mean"])
              for n in sizes]
        line(ax, sizes, ys, i, name, look)
    sizes_axis(ax, sizes)
    ax.set(ylabel="time per row in ns (average of 10 rounds)", ylim=(0, 100))
    legend(ax, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=2, fontsize=7.5)  # above the plot
    save(fig, "fig13a-fair-race.png")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for make in (fig03, fig04, fig05, fig05a, fig05b, fig06, fig07, fig08, fig09, fig10, fig12, fig13, fig13a):
        make()
