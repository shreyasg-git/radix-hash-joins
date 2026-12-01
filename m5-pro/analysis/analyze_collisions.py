"""Summary and chart for commit 7a10eb9 (Varun): the simple hash join at 17
sizes, with collision counts, run with both bucket rules.

    python3 analysis/analyze_collisions.py \
        results/02-simple-hash-join-collisions \
        results/02-simple-hash-join-quarter-buckets-collisions \
        --figure report/figures/fig07-collisions.png

For each results folder it writes summary.csv (medians of the timed runs next
to the collision counts) and prints the same table. The chart shows time per
row against the size of the data, with the M5's two cache sizes marked.
"""
import argparse
import csv
import statistics
from collections import defaultdict
from pathlib import Path

L1_BYTES = 128 * 1024          # hw.perflevel0.l1dcachesize on the M5
L2_BYTES = 16 * 1024 * 1024    # hw.perflevel0.l2cachesize on the M5


def summarize(folder: Path) -> list[dict]:
    runs = defaultdict(list)
    for r in csv.DictReader(open(folder / "timings.csv")):
        runs[int(r["rows_left"])].append(r)
    counts = {int(r["rows_left"]): r for r in csv.DictReader(open(folder / "collisions.csv"))}
    out = []
    for n in sorted(runs):
        rs, c = runs[n], counts[n]
        buckets = int(rs[0]["buckets"])
        total = statistics.median(float(r["total_ms"]) for r in rs)
        out.append({
            "rows_per_input": n, "buckets": buckets, "rows_per_bucket": n / buckets,
            "data_bytes": int(rs[0]["estimated_bytes"]), "runs": len(rs),
            "build_ms": statistics.median(float(r["build_ms"]) for r in rs),
            "probe_ms": statistics.median(float(r["probe_ms"]) for r in rs),
            "total_ms": total, "ns_per_row": total * 1e6 / n,
            "empty_buckets_share": 1 - int(c["occupied_buckets"]) / buckets,
            "collision_insertions": int(c["collision_insertions"]),
            "max_chain_length": int(c["max_chain_length"]),
            "rows_compared_per_lookup": int(c["comparisons"]) / n,
        })
    with open(folder / "summary.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader()
        for o in out:
            w.writerow({k: (f"{v:.4f}" if isinstance(v, float) else v) for k, v in o.items()})
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("half_rule", type=Path, help="results folder built without -DQUARTER_BUCKETS")
    p.add_argument("four_rule", type=Path, help="results folder built with -DQUARTER_BUCKETS")
    p.add_argument("--figure", type=Path)
    a = p.parse_args()
    rules = [("1/2 row per bucket (Week 2)", summarize(a.half_rule)),
             ("4 rows per bucket (commit d28429e)", summarize(a.four_rule))]
    for name, rows in rules:
        print(f"\n{name}")
        print(f"{'rows':>9} {'buckets':>8} {'rows/b':>6} {'MiB':>7} {'total ms':>9} {'ns/row':>7} "
              f"{'empty':>6} {'collisions':>10} {'longest':>7} {'compared':>8}")
        for o in rows:
            print(f"{o['rows_per_input']:>9} {o['buckets']:>8} {o['rows_per_bucket']:6.3f} "
                  f"{o['data_bytes'] / 2**20:7.2f} {o['total_ms']:9.4f} {o['ns_per_row']:7.2f} "
                  f"{100 * o['empty_buckets_share']:5.1f}% {o['collision_insertions']:>10} "
                  f"{o['max_chain_length']:>7} {o['rows_compared_per_lookup']:8.3f}")
    if not a.figure:
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 4.2), dpi=200)
    for (name, rows), colour, mark in zip(rules, ("#2563eb", "#d97706"), ("o", "s")):
        ax.plot([o["data_bytes"] / 2**20 for o in rows], [o["ns_per_row"] for o in rows],
                marker=mark, markersize=4.5, linewidth=1.8, color=colour, label=name)
    for x, label in ((L1_BYTES / 2**20, "first cache\n128 KiB"), (L2_BYTES / 2**20, "second cache\n16 MiB")):
        ax.axvline(x, color="#9ca3af", linestyle="--", linewidth=1)
        ax.text(x * 1.12, 52, label, fontsize=8.5, color="#4b5563", va="top")
    ax.set_xscale("log")
    ax.set_xticks([0.01, 0.1, 1, 10, 100])
    ax.set_xticklabels(["0.01", "0.1", "1", "10", "100"])
    ax.set_xlabel("data size: both tables plus the hash table (MiB, log scale)")
    ax.set_ylabel("ns per row (median of 7 runs)")
    ax.set_ylim(0, 60)
    ax.grid(axis="y", color="#e5e7eb", linewidth=0.8)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    fig.tight_layout()
    a.figure.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(a.figure)
    print(f"\nwrote {a.figure}")


if __name__ == "__main__":
    main()
