"""Produce the two original timing graphs plus the new working-set graph.

Usage: python3 analyze.py RESULTS_DIRECTORY
Requires Matplotlib. Cache markers below are configured for this laptop.
"""
import argparse
import csv
import math
import statistics
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

# Verified laptop capacities, not cache sizes measured by this C program.
# Change these if running on another machine. L3 is shared, not reserved.
CACHES = [('L1d', 32 * 1024), ('L2', 1024 * 1024), ('L3 shared', 16 * 1024 * 1024)]
CACHE_LINE_BYTES = 64  # Context for the stride experiment; NOT a capacity marker.


def load_runs(path):
    groups = defaultdict(list)
    seen = set()
    with path.open(newline='') as source:
        for row in csv.DictReader(source):
            n, run = int(row['rows_left']), int(row['run'])
            if (n, run) in seen:
                raise ValueError('Duplicate measured run')
            seen.add((n, run))
            times = [float(row[f'{phase}_ms']) for phase in ('build', 'probe', 'total')]
            if not all(math.isfinite(t) and t > 0 for t in times):
                raise ValueError('Invalid timing')
            if int(row['rows_right']) != n or int(row['matches']) != (n + 1) // 2:
                raise ValueError('Unexpected input size or match count')
            if abs(times[0] + times[1] - times[2]) > 0.000003:
                raise ValueError('Build and probe do not add to total')
            groups[n].append(row)
    if not groups:
        raise ValueError('No measured runs')
    return groups


def summarize(groups, collisions, settings):
    summary = []
    for n, runs in sorted(groups.items()):
        if sorted(int(r['run']) for r in runs) != list(range(1, int(settings['repeats']) + 1)):
            raise ValueError('Missing measured runs')
        for field in ('checksum', 'buckets', 'estimated_bytes'):
            if len({r[field] for r in runs}) != 1:
                raise ValueError(f'{field} changed between repeated runs')
        d = collisions[n]
        buckets, occupied = int(runs[0]['buckets']), d['occupied_buckets']
        if (d['buckets'] != buckets or d['rows_right'] != n or
            not 0 < occupied <= min(n, buckets) or
            d['collision_insertions'] != n - occupied or
            not 1 <= d['max_chain_length'] <= n or d['comparisons'] < int(runs[0]['matches'])):
            raise ValueError('Inconsistent collision statistics')
        # Remove the sequential right input from the total-allocation estimate.
        working = int(runs[0]['estimated_bytes']) - n * int(settings['record_bytes'])
        entry = dict(rows_per_input=n, buckets=buckets, build_working_bytes=working,
                     build_working_kib=working / 1024,
                     collision_insertions=d['collision_insertions'],
                     mean_chain_length=n / occupied, max_chain_length=d['max_chain_length'],
                     comparisons_per_probe=d['comparisons'] / n)
        for phase in ('build', 'probe', 'total'):
            values = [float(r[f'{phase}_ms']) for r in runs]
            entry[f'{phase}_median_ms'] = statistics.median(values)
            entry[f'{phase}_mean_ms'] = statistics.mean(values)
        entry['probe_ns_per_row'] = entry['probe_median_ms'] * 1e6 / n
        summary.append(entry)
    return summary


def format_size(value, position=None):
    if value >= 2**20: return f'{value / 2**20:.3g} MiB'
    return f'{value / 1024:.3g} KiB'


def draw_original_plots(summary, directory):
    rows = [r['rows_per_input'] for r in summary]
    fig, ax = plt.subplots(figsize=(8, 4.6))
    for phase in ('build', 'probe', 'total'):
        ax.plot(rows, [r[f'{phase}_median_ms'] for r in summary], 'o-', label=phase.title())
    ax.set_xscale('log')
    ax.set_xlabel('Rows in each input (logarithmic scale)')
    ax.set_ylabel('Median execution time (ms)')
    ax.set_title('Simple hash join on increasing input sizes')
    ax.grid(alpha=0.2)
    ax.legend()
    fig.tight_layout()
    fig.savefig(directory / 'join_times.png', dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 4.6))
    positions = list(range(len(rows)))
    build = [r['build_mean_ms'] for r in summary]
    probe = [r['probe_mean_ms'] for r in summary]
    ax.bar(positions, build, label='Build', color='#3276a5')
    ax.bar(positions, probe, bottom=build, label='Probe', color='#d18436')
    ax.set_xticks(positions, [f'{n:,}' for n in rows], rotation=60, ha='right', fontsize=8)
    ax.set_xlabel('Rows in each input')
    ax.set_ylabel('Mean execution time (ms)')
    ax.set_title('Time spent building and probing the hash table')
    ax.legend()
    fig.tight_layout()
    fig.savefig(directory / 'phase_times.png', dpi=180)
    plt.close(fig)


def draw_plot(summary, directory):
    sizes = [r['build_working_bytes'] for r in summary]
    times = [r['probe_ns_per_row'] for r in summary]
    fig, ax = plt.subplots(figsize=(8, 4.8))
    ax.plot(sizes, times, 'o-', markersize=4)
    ax.set_xscale('log', base=2)
    ax.set_xlim(min(sizes) / 1.2, max(sizes) * 1.2)
    ticks = [sizes[0], sizes[-1]]
    for name, size in CACHES:
        if min(sizes) / 1.2 <= size <= max(sizes) * 1.2:
            ticks.append(size)
            ax.axvline(size, color='gray', linestyle='--', linewidth=1)
            ax.text(size, 1.02, f'{name}: {format_size(size)}',
                    transform=ax.get_xaxis_transform(), ha='center', fontsize=8)
    ax.set_xticks(sorted(set(ticks)))
    ax.xaxis.set_major_formatter(FuncFormatter(format_size))
    ax.set_xlabel('Build working set: left records + buckets + links (log scale)')
    ax.set_ylabel('Median probe time per right record (ns)')
    ax.set_title('Hash join: lookup time versus working-set size', pad=30)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(directory / 'probe_cost.png', dpi=180)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results_directory', type=Path)
    directory = parser.parse_args().results_directory
    settings = dict(line.split('=', 1) for line in (directory / 'environment.txt').read_text().splitlines() if '=' in line)
    groups = load_runs(directory / 'timings.csv')
    with (directory / 'collisions.csv').open(newline='') as source:
        rows = list(csv.DictReader(source))
    collisions = {int(r['rows_left']): {k: int(v) for k, v in r.items()} for r in rows}
    if len(collisions) != len(rows) or set(collisions) != set(groups):
        raise ValueError('Collision statistics must cover each input size once')
    summary = summarize(groups, collisions, settings)
    with (directory / 'summary.csv').open('w', newline='') as target:
        writer = csv.DictWriter(target, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    draw_original_plots(summary, directory)
    draw_plot(summary, directory)
    (directory / 'cache_markers.txt').write_text(
        'Configured from this laptop; not detected by hash_join.c.\n' +
        '\n'.join(f'{name}={size} bytes' for name, size in CACHES) +
        f'\nCache line={CACHE_LINE_BYTES} bytes (different from cache capacity).\n', encoding='utf-8')
    print(f'Checked {sum(map(len, groups.values()))} trials at {len(groups)} sizes.')
    print(f'Created 3 graphs in {directory}: join_times.png, phase_times.png, probe_cost.png')
    print(f'Collision and timing table: {directory / "summary.csv"}')


if __name__ == '__main__':
    main()
