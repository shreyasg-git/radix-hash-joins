"""Experiment 3: summary of one run of the fair race.

Reads RUN_DIR/trials.csv (written by bin/fair_race), writes RUN_DIR/summary.csv
and RUN_DIR/ratios.csv, and prints both. Only the Python standard library.

    python3 summarize.py runs/<folder>

The ratios split MonetDB's gap to the tuner into parts, per size (averages):
  monetdb / simple-pairs   MonetDB's own cost: both do the same job the same way
  simple-pairs / radix-pairs   what cutting into pieces gains, same job
  radix-pairs / tuner      the cost of the job itself: memory inside the clock and
                           writing every pair, against the tuner's checksum only
  monetdb / tuner          experiment 1's number (it equals the 3 above multiplied)
"""
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path

LABELS = ("monetdb", "simple-pairs", "radix-pairs", "tuner")
RATIOS = (("monetdb", "simple-pairs", "MonetDB's own cost (same job, same method)"),
          ("simple-pairs", "radix-pairs", "what cutting into pieces gains (same job)"),
          ("radix-pairs", "tuner", "cost of the job: memory inside the clock and writing pairs"),
          ("monetdb", "tuner", "the whole gap, as in experiment 1"))


def main(run_dir: Path) -> None:
    rows = list(csv.DictReader(open(run_dir / "trials.csv")))
    by = defaultdict(dict)  # (rows_per_input, label) -> {round: ns_per_row}
    setting = {}
    for r in rows:
        key = (int(r["rows_per_input"]), r["label"])
        by[key][int(r["round"])] = float(r["ns_per_row"])
        setting[key] = r["method"] if r["label"] == "monetdb" else (
            "no cutting" if r["bits"] == "0" else f'{r["bits"]} bits, {r["passes"]} pass(es)') + \
            f', {r["rows_per_bucket"]} rows per bucket'
    sizes = sorted({n for n, _ in by})

    summary = []
    for n in sizes:
        for label in LABELS:
            v = list(by[(n, label)].values())
            summary.append({"rows_per_input": n, "label": label, "setting": setting[(n, label)], "rounds": len(v),
                            "mean": statistics.mean(v), "sd": statistics.stdev(v) if len(v) > 1 else 0.0,
                            "median": statistics.median(v), "min": min(v), "max": max(v)})
    ratios = []
    for n in sizes:
        for a, b, meaning in RATIOS:
            ra, rb = by[(n, a)], by[(n, b)]
            assert ra.keys() == rb.keys(), f"rounds differ at {n} rows"
            ratios.append({"rows_per_input": n, "slower": a, "faster": b, "meaning": meaning,
                           "ratio_of_means": statistics.mean(ra.values()) / statistics.mean(rb.values()),
                           "rounds_faster_won": sum(1 for k in ra if rb[k] < ra[k]), "rounds": len(ra)})

    for name, table in (("summary.csv", summary), ("ratios.csv", ratios)):
        with open(run_dir / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(table[0]))
            w.writeheader()
            for o in table:
                w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in o.items()})

    print(f"{'rows':>10} {'label':13} {'mean':>7} {'min':>7} {'max':>7} {'sd':>6}  setting  (ns per row)")
    for o in summary:
        print(f'{o["rows_per_input"]:>10} {o["label"]:13} {o["mean"]:7.2f} {o["min"]:7.2f} {o["max"]:7.2f} '
              f'{o["sd"]:6.2f}  {o["setting"]}')
    print()
    for o in ratios:
        print(f'{o["rows_per_input"]:>10} {o["slower"]:>13} / {o["faster"]:<13} {o["ratio_of_means"]:5.2f}x  '
              f'{o["faster"]} faster in {o["rounds_faster_won"]} of {o["rounds"]} rounds; {o["meaning"]}')


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("usage: python3 summarize.py RUN_DIR")
    main(Path(sys.argv[1]))
