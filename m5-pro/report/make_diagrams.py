"""Draws the report's 4 diagrams (figures 1, 2, 11 and 14) and the appendix's diagram (figure A1) as SVG, then renders
each to PNG with headless Chrome at 2x scale.

    python3 report/make_diagrams.py        (from m5-pro/)
"""
import pathlib
import subprocess

OUT = pathlib.Path(__file__).resolve().parent / "figures"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

INK, QUIET, EDGE = "#1f2937", "#6b7280", "#9ca3af"
HUES = {  # line colour, fill tint
    "blue": ("#2563eb", "#dbeafe"), "green": ("#059669", "#d1fae5"),
    "orange": ("#d97706", "#fef3c7"), "purple": ("#9333ea", "#f3e8ff"), "grey": ("#6b7280", "#f3f4f6"),
}
FONT = "font-family='Helvetica Neue, Helvetica, Arial, sans-serif'"
MONO = "font-family='Menlo, Consolas, monospace'"


def text(x, y, s, size=13, weight=400, fill=INK, anchor="start", mono=False):
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (f"<text x='{x}' y='{y}' font-size='{size}' font-weight='{weight}' fill='{fill}' "
            f"text-anchor='{anchor}' {MONO if mono else FONT}>{s}</text>")


def box(x, y, w, h, hue=None, dashed=False):
    line, tint = HUES[hue] if hue else (EDGE, "#ffffff")
    dash = " stroke-dasharray='5 4'" if dashed else ""
    return f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='8' fill='{tint}' stroke='{line}' stroke-width='1.4'{dash}/>"


def arrow(d, colour=EDGE, dashed=False):
    dash = " stroke-dasharray='5 4'" if dashed else ""
    return f"<path d='{d}' fill='none' stroke='{colour}' stroke-width='1.6' marker-end='url(#arr)'{dash}/>"


def svg(w, h, body):
    defs = ("<defs><marker id='arr' viewBox='0 0 10 10' refX='9' refY='5' markerWidth='7' markerHeight='7' "
            f"orient='auto-start-reverse'><path d='M0 0L10 5L0 10z' fill='{EDGE}'/></marker></defs>")
    return (f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' viewBox='0 0 {w} {h}'>"
            f"<rect width='{w}' height='{h}' fill='white'/>{defs}{''.join(body)}</svg>")


def fig01():
    b = []
    piece_hue = ["blue", "green", "orange", "purple"]
    # Column 1: the two tables, rows in any order, coloured by the piece they will go to.
    b.append(text(30, 30, "1. Two tables, rows in any order", 14, 700))
    order = [2, 0, 3, 1, 0, 2, 1, 3]
    for name, y0 in (("Table R (left)", 50), ("Table S (right)", 260)):
        b.append(text(30, y0 + 16, name, 13, 600))
        for i, p in enumerate(order if name.startswith("Table R") else order[::-1]):
            line, tint = HUES[piece_hue[p]]
            b.append(f"<rect x='30' y='{y0 + 26 + i * 19}' width='220' height='16' rx='3' fill='{tint}' stroke='{line}' stroke-width='1'/>")
    # Column 2: both tables cut on the same bits.
    b.append(text(330, 30, "2. Cut both on the same B bits", 14, 700))
    b.append(text(330, 48, "here B = 2 bits, so 4 pieces each", 12, 400, QUIET))
    for name, y0, letter in (("R", 76, "R"), ("S", 286, "S")):
        for p in range(4):
            x = 330 + p * 66
            b.append(box(x, y0, 58, 150, piece_hue[p]))
            b.append(text(x + 29, y0 + 80, f"{letter}{p}", 15, 700, anchor="middle"))
    b.append(arrow("M258 140 H322"))
    b.append(arrow("M258 350 H322"))
    # Column 3: join each pair of pieces with the same number.
    b.append(text(680, 30, "3. Join each pair of pieces", 14, 700))
    b.append(text(680, 48, "a small hash table that fits in the cache", 12, 400, QUIET))
    for p in range(4):
        y = 70 + p * 92
        b.append(box(680, y, 290, 76, piece_hue[p]))
        b.append(text(696, y + 26, f"Piece {p}: R{p} with S{p}", 14, 700))
        b.append(text(696, y + 46, f"build a hash table on R{p},", 12.5))
        b.append(text(696, y + 64, f"look up every row of S{p} in it", 12.5))
    b.append(arrow("M600 245 H672"))
    b.append(text(30, 478, "A key always gets the same hash, so equal keys land in pieces with the same number.", 13, 400, QUIET))
    b.append(text(30, 498, "So piece 0 of R only ever needs piece 0 of S, and so on.", 13, 400, QUIET))
    return svg(1000, 512, b)


def timeline():
    """Figure 2: the 11 steps of the work on one line. Blue dots repeat the paper; orange dots are our own."""
    steps = [("Stride scan", "experiment 1"), ("Simple hash join", "experiment 2"),
             ("Radix partitioning", "experiment 3"), ("Radix join", "experiment 4"), ("Threads", "experiment 5"),
             ("New bucket rule", "experiment 2b"), ("The tuner", "section 2.3"),
             ("Collision counts", "experiment 6"), ("The race", "section 2.3"), ("MonetDB", "section 2.4")]
    paper, ours = "#2a78d6", "#eb6834"  # the report's first 2 graph colours
    w, h, left, mid = 740, 152, 52, 84  # same size as before, so the picture's shape in the report does not change
    gap = (w - 2 * left) / (len(steps) - 1)
    xs = [left + i * gap for i in range(len(steps))]
    b = [f"<line x1='{xs[0]}' y1='{mid}' x2='{xs[-1]}' y2='{mid}' stroke='{EDGE}' stroke-width='1.5'/>"]
    for i, (x, (title, sub)) in enumerate(zip(xs, steps)):
        colour = paper if i < 4 else ours
        up = i % 2 == 0  # labels take turns above and below the line, so neighbours never touch
        y1, y2 = (mid - 34, mid - 18) if up else (mid + 31, mid + 47)
        b.append(text(x, y1, title, 12.5, 600, INK, "middle"))
        b.append(text(x, y2, sub, 11.5, 400, QUIET, "middle"))
        b.append(f"<circle cx='{x}' cy='{mid}' r='11' fill='{colour}'/>")
        b.append(text(x, mid + 4.5, str(i + 1), 11.5, 700, "#ffffff", "middle"))
    for (a, z), colour, label in (((0, 3), paper, "repeating the paper"), ((4, len(steps) - 1), ours, "our own work")):
        x1, x2, y, half = xs[a] - 14, xs[z] + 14, 14, len(label) * 3.6 + 8  # half the label's width, plus a margin
        b.append(f"<path d='M{x1} {y + 7} V{y} H{x2} V{y + 7}' fill='none' stroke='{colour}' stroke-width='1.3'/>")
        b.append(f"<rect x='{(x1 + x2) / 2 - half}' y='{y - 8}' width='{2 * half}' height='16' fill='white'/>")
        b.append(text((x1 + x2) / 2, y + 4.5, label, 12, 600, colour, "middle"))
    return svg(w, h, b)


def machine():
    """Figure A1 (the appendix): the Apple M5's cores, caches and main memory. Every size is what macOS
    reports (sysctl hw.perflevel0.*, hw.perflevel1.*, hw.cachelinesize, hw.pagesize, hw.memsize), the same
    values saved next to every result in results/*/system.txt. Nothing here is estimated."""
    W, H = 720, 520
    b = []

    def rect(x, y, w, h, fill, stroke, rx=7, width=1.3, dashed=False):
        dash = " stroke-dasharray='5 4'" if dashed else ""
        return (f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' fill='{fill}' stroke='{stroke}' "
                f"stroke-width='{width}'{dash}/>")

    def link(x1, y1, x2, y2, colour=EDGE):
        return f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{colour}' stroke-width='1.3'/>"

    # The chip: a frame around both groups of cores.
    b.append(rect(10, 10, 700, 318, "#fafafa", EDGE, rx=14, width=1.2))
    b.append(text(26, 35, "Apple M5 chip", 16, 700))
    b.append(text(146, 35, "10 physical cores; each runs 1 thread at a time", 12.5, 400, QUIET))

    groups = [  # hue, x, width, cores, column width, title, macOS name, L1 code, L1 data, L1 data lines, L2, L2 lines
        ("blue", 24, 300, 4, 62, "4 fast cores", "macOS: \u201cSuper\u201d", "192 KiB", "128 KiB", "1,024", "16 MiB", "131,072"),
        ("green", 336, 362, 6, 52, "6 slower cores", "macOS: \u201cEfficiency\u201d", "128 KiB", "64 KiB", "512", "6 MiB", "49,152"),
    ]
    l2_centres = []
    for hue, gx, gw, n, cw, title, macos, l1i, l1d, l1d_lines, l2, l2_lines in groups:
        line, tint = HUES[hue]
        gap = (gw - 20 - n * cw) / (n - 1)
        b.append(rect(gx, 50, gw, 266, tint, line, rx=11, width=1.2))
        b.append(text(gx + 12, 72, title, 14, 700, line))
        b.append(text(gx + gw - 12, 72, macos, 12, 400, QUIET, "end"))
        b.append(text(gx + 12, 90, f"every core has its own L1; L1 data = {l1d_lines} lines", 11.5, 400, QUIET))
        for i in range(n):
            x = gx + 10 + i * (cw + gap)
            cx = x + cw / 2
            b.append(rect(x, 100, cw, 32, line, line, rx=6))
            b.append(text(cx, 121, "core", 12.5, 700, "#ffffff", "middle"))
            b.append(link(cx, 132, cx, 138, line))
            for y, name, size in ((138, "L1 code", l1i), (182, "L1 data", l1d)):
                b.append(rect(x, y, cw, 38, "#ffffff", line, rx=5, width=1.1))
                b.append(text(cx, y + 16, name, 11, 600, INK, "middle"))
                b.append(text(cx, y + 31, size, 11.5, 400, INK, "middle"))
            b.append(link(cx, 220, cx, 238, line))
        b.append(rect(gx + 10, 238, gw - 20, 64, "#ffffff", line, rx=7, width=1.5))
        b.append(text(gx + gw / 2, 260, f"L2 cache: {l2}", 14, 700, INK, "middle"))
        b.append(text(gx + gw / 2, 277, f"shared by all {n} {title.split(' ', 1)[1]}", 12, 400, INK, "middle"))
        b.append(text(gx + gw / 2, 293, f"= {l2_lines} lines of 128 bytes", 12, 400, QUIET, "middle"))
        l2_centres.append(gx + gw / 2)

    # Main memory, outside the chip, shared by every core.
    m_line, m_tint = HUES["purple"]
    for cx in l2_centres:
        b.append(f"<path d='M{cx} 306 V362' fill='none' stroke='{EDGE}' stroke-width='1.6' "
                 f"marker-start='url(#arr)' marker-end='url(#arr)'/>")
    b.append(text(l2_centres[0] + 10, 349, "whole 128-byte lines", 11.5, 400, QUIET))
    b.append(text(l2_centres[1] + 10, 349, "whole 128-byte lines", 11.5, 400, QUIET))
    b.append(rect(10, 366, 700, 74, m_tint, m_line, rx=11, width=1.3))
    b.append(text(26, 390, "Main memory: 32 GB", 15, 700, m_line))
    b.append(text(184, 390, "LPDDR5 (Samsung), shared by all 10 cores", 12.5, 400, INK))
    b.append(text(26, 409, "= 268,435,456 lines of 128 bytes. A read from a random place took 34.3 ns from here,", 12, 400, INK))
    b.append(text(26, 426, "against 2.6 ns when the data was in the cache (report, section 1): about 13 times as long.", 12, 400, INK))

    # One cache line, drawn as the 16 rows of our tables it holds.
    o_line, o_tint = HUES["orange"]
    for i in range(16):
        x = 10 + i * 24
        b.append(rect(x, 464, 22, 30, o_tint, o_line, rx=3, width=1))
        b.append(f"<line x1='{x + 11}' y1='466' x2='{x + 11}' y2='492' stroke='{o_line}' stroke-width='0.7' "
                 f"stroke-dasharray='2 2'/>")
    b.append(text(10, 458, "1 cache line = 128 bytes", 13, 700, o_line))
    b.append(text(10, 512, "16 rows of our tables; each row = 4-byte key + 4-byte row number", 11.5, 400, QUIET))
    b.append(text(410, 474, "Caches and memory never move single bytes:", 12.5, 400, INK))
    b.append(text(410, 491, "they move whole 128-byte lines.", 12.5, 400, INK))
    b.append(text(410, 512, "1 memory page = 16 KiB = 128 lines.", 12.5, 400, QUIET))
    return svg(W, H, b)


def monetdb_layers():
    layers = [
        ("sql/server/", "1. Read the question",
         ["The SQL text becomes a plan: join R and S where the keys are equal."]),
        ("sql/backends/monet5/rel_bin.c", "2. Write a program",
         ["The plan becomes MonetDB's own instructions (MAL).", "The join is one instruction: algebra.join."]),
        ("monetdb5/optimizer/", "3. Rewrite the program",
         ["For threads, opt_mitosis.c cuts the biggest table into row ranges,", "one join per range. It never cuts by key."]),
        ("monetdb5/modules/kernel/algebra.c", "4. Run the program",
         ["algebra.join calls the C function ALGjoin, which calls BATjoin."]),
        ("gdk/gdk_join.c", "5. Join the columns",
         ["BATjoin picks a merge join, a binary search, or one hash table", "on all of one column (0.875 rows per box). No cutting into pieces."]),
    ]
    b = []
    x, w, y = 30, 600, 20
    tops = []
    for i, (path, title, lines) in enumerate(layers):
        h = 62 + 18 * len(lines)
        tops.append((y, h))
        b.append(box(x, y, w, h, "blue" if i == 4 else None))
        b.append(text(x + 16, y + 22, path, 11.5, 400, QUIET, mono=True))
        b.append(text(x + 16, y + 44, title, 15, 700))
        for j, line in enumerate(lines):
            b.append(text(x + 16, y + 66 + 18 * j, line, 13))
        if i:
            py, ph = tops[i - 1]
            b.append(arrow(f"M{x + w / 2} {py + ph} V{y - 4}"))
        y += h + 26
    # The radix module that is no longer built.
    ny, nh = tops[4][0], tops[4][1]
    nx = 690
    b.append(box(nx, ny - 60, 280, nh + 60, "grey", dashed=True))
    b.append(text(nx + 16, ny - 36, "Until 2007: radix.mx", 15, 700))
    for j, line in enumerate(["Boncz's radix join:", "radix_cluster cuts the tables,", "phash_join joins the pieces.",
                              "Bits per pass given by hand.", "Switched off in 2007,", "deleted in 2012."]):
        b.append(text(nx + 16, ny - 12 + 19 * j, line, 13))
    b.append(arrow(f"M{nx} {ny + nh / 2} H{x + w + 6}", dashed=True))
    return svg(1000, y - 6, b)


def pipeline():
    b = []
    cols = [
        (20, "C programs", ["src/*.c", "tuner/src/tune.c", "monetdb/exp*/src/"], "run the joins, check answers"),
        (270, "CSV files", ["results/<experiment>/", "timings.csv", "environment.txt"], "every timing, raw"),
        (520, "Python scripts", ["analysis/*.py", "tuner/report.py", "summarize.py"], "medians, charts, tables"),
    ]
    y0, w, h = 110, 210, 150
    for x, title, paths, note in cols:
        b.append(box(x, y0, w, h, "blue" if title == "CSV files" else None))
        b.append(text(x + 16, y0 + 28, title, 15, 700))
        for j, p in enumerate(paths):
            b.append(text(x + 16, y0 + 54 + 20 * j, p, 12, 400, INK, mono=True))
        b.append(text(x + 16, y0 + 134, note, 12.5, 400, QUIET))
    b.append(arrow(f"M230 {y0 + h / 2} H262"))
    b.append(arrow(f"M480 {y0 + h / 2} H512"))
    outs = [(y0, "PDF reports", "reports/01 to 07, tuner"), (y0 + 85, "Web pages", "artifacts/*.html")]
    for y, title, path in outs:
        b.append(box(770, y, 210, 65))
        b.append(text(786, y + 26, title, 15, 700))
        b.append(text(786, y + 48, path, 12, 400, INK, mono=True))
        b.append(arrow(f"M730 {y0 + h / 2} H750 V{y + 32} H762"))
    # The run scripts drive the C and Python steps.
    b.append(box(20, 14, 710, 58, "grey", dashed=True))
    b.append(text(36, 38, "Run scripts", 15, 700))
    b.append(text(36, 60, "run_experiments.sh, make_reports.sh, live.sh, tune.sh, run.sh", 12, 400, INK, mono=True))
    b.append(arrow(f"M125 72 V{y0 - 4}", dashed=True))
    b.append(arrow(f"M625 72 V{y0 - 4}", dashed=True))
    return svg(1000, y0 + h + 20, b)


def render(name, markup):
    svg_path = OUT / f"{name}.svg"
    svg_path.write_text(markup)
    w = int(markup.split("width='")[1].split("'")[0])
    h = int(float(markup.split("height='")[1].split("'")[0]))
    html = OUT / f"{name}.html"
    html.write_text(f"<!doctype html><html><body style='margin:0'>{markup}</body></html>")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=2",
                    f"--window-size={w},{h}", f"--screenshot={OUT / (name + '.png')}", html.as_uri()],
                   check=True, capture_output=True)
    html.unlink()


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for name, make in (("fig01-radix-join", fig01), ("fig02-timeline", timeline),
                       ("fig11-monetdb-layers", monetdb_layers), ("fig14-pipeline", pipeline),
                       ("figA1-m5-machine", machine)):
        render(name, make())
        print("wrote", OUT / f"{name}.png")
