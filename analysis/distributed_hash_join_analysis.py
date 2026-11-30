"""Analyse the controlled chain-growth experiment (hash_join1.c).

Usage: python3 analysis/distributed_hash_join_analysis.py RESULTS_DIRECTORY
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
    ax.set_title('Controlled chain growth: build, probe and total')
    ax.grid(alpha=0.2)
    ax.legend()
    fig.tight_layout()
    fig.savefig(directory / 'join_times.png', dpi=180)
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
    ax.set_xlabel('Allocated build working set: left records + buckets + links (log scale)')
    ax.set_ylabel('Median probe time per right record (ns)')
    ax.set_title('Controlled chain growth: probe cost versus allocated size', pad=30)
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(directory / 'probe_cost.png', dpi=180)
    plt.close(fig)


def draw_chain_stats(summary, directory):
    rows = [r['rows_per_input'] for r in summary]
    fig, axes = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
    for field, label in [('mean_chain_length', 'Mean occupied-chain length'),
                         ('max_chain_length', 'Maximum chain length'),
                         ('comparisons_per_probe', 'Comparisons per probe')]:
        axes[0].plot(rows, [r[field] for r in summary], 'o-', label=label, markersize=3)
    axes[0].set_ylabel('Records / comparisons')
    axes[0].legend(fontsize=8)
    axes[1].plot(rows, [r['collision_insertions'] for r in summary], 'o-', markersize=3)
    axes[1].set_ylabel('Collision insertions')
    axes[1].set_xlabel('Rows in each input (log scale)')
    axes[1].set_xscale('log')
    for ax in axes:
        ax.grid(alpha=0.2)
    fig.suptitle('Controlled distribution: chains and collisions')
    fig.tight_layout()
    fig.savefig(directory / 'chain_stats.png', dpi=180)
    plt.close(fig)


def check_controlled_distribution(summary, collisions, settings):
    if settings.get('distribution') != 'controlled_bucket_skew':
        raise ValueError('Use results produced by hash_join1.c, not the original baseline')
    previous_mean, previous_collisions, previous_max = 0, -1, 0
    for index, r in enumerate(summary):
        n = r['rows_per_input']
        target = 4 + index
        active = max(1, n // target)
        d = collisions[n]
        if d['occupied_buckets'] != active or d['max_chain_length'] != (n + active - 1) // active:
            raise ValueError('Distribution differs from the prescribed balanced occupied chains')
        if (r['mean_chain_length'] <= previous_mean or
                r['collision_insertions'] <= previous_collisions or
                r['max_chain_length'] < previous_max):
            raise ValueError('Chain/collision growth check failed')
        r['target_mean_chain_length'] = target
        r['occupied_buckets'] = active
        r['collision_fraction'] = r['collision_insertions'] / n
        previous_mean = r['mean_chain_length']
        previous_collisions = r['collision_insertions']
        previous_max = r['max_chain_length']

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
    check_controlled_distribution(summary, collisions, settings)
    with (directory / 'summary.csv').open('w', newline='') as target:
        writer = csv.DictWriter(target, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)
    draw_original_plots(summary, directory)
    draw_plot(summary, directory)
    draw_chain_stats(summary, directory)
    (directory / 'experiment_notes.txt').write_text(
        'Controlled hash-aware key distribution, not the uniform baseline.\n'
        'Keys are unique; matching row-ID pairs, seed, bucket rule and timing are unchanged.\n'
        'Mean chain targets increase by input-size index: 4, 5, 6, ...\n'
        'Generation selects keys into a subset of buckets and balances occupied chain lengths.\n'
        'Allocated build size includes unused buckets; it is not the active or cache-resident footprint.\n'
        'Input size AND search work change, so this does not isolate cache-capacity effects.\n'
        'Measured timing dips are retained; timing is not forced to increase.\n', encoding='utf-8')
    (directory / 'cache_markers.txt').write_text(
        'Configured from this laptop; not detected by hash_join1.c.\n' +
        '\n'.join(f'{name}={size} bytes' for name, size in CACHES) +
        f'\nCache line={CACHE_LINE_BYTES} bytes (different from cache capacity).\n', encoding='utf-8')
    print(f'Checked {sum(map(len, groups.values()))} trials at {len(groups)} sizes.')
    print(f'Created 3 graphs in {directory}: join_times.png, probe_cost.png, chain_stats.png')
    print(f'Collision and timing table: {directory / "summary.csv"}')


if __name__ == '__main__':
    main()

