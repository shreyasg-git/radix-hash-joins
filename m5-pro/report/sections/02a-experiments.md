## 2. Experiments

We did the work in 10 steps. Figure 2 shows their order, taken from the project's commit history. Steps 1 to 4 repeat the paper's experiments. The other steps are our own.

![Figure 2. The order of the work, from the commit history. Blue: repeating the paper's experiments. Orange: our own work.](figures/fig02-timeline.png)

The first runs of steps 1 to 4 used 3 different computers. Times from different computers cannot be compared, so we ran everything again on one laptop, the Apple M5. Every number in this report comes from the M5, except experiment 6, which ran on the Ryzen laptop.

### 2.1 Investigating the memory bottleneck

#### 2.1.1 Baseline: experiments from the paper

<!-- toc: Experiment 1: Stride scan -->

**Experiment 1: stride scan.** Does the gap between memory reads change how long a scan takes, when the number of reads stays the same?

- The program reads 200,000 bytes, one at a time. The gap between two reads is the stride: 1, 2, 4 and so on up to 1,024 bytes.
- Before each timed scan, it pushes the data out of the cache by reading a separate 512 MiB buffer.
- 3 warm-up rounds, then 30 recorded runs for each stride, in a new order every round.

![Figure 3. Time of one scan of 200,000 reads against the stride, after the data was pushed out of the cache. Each point is the median of 30 runs. Drawn like Figure 3 of the paper.](figures/fig03-stride-scan.png)

The same number of reads took about 20 times as long at stride 256 as at stride 1 (median 0.993 ms against 0.049 ms). The biggest jump was between stride 64 (0.175 ms) and stride 128 (1.006 ms). The M5 moves data between memory and cache in blocks of 128 bytes, called cache lines. From stride 128 on, every read needs its own block, so every read waits for memory.

<!-- toc: Experiment 2: Simple hash join -->

**Experiment 2: simple hash join.** Where does a plain hash join spend its time, and does the time per row change as the tables grow?

- Build: put every row of the left table into a hash table. Look up: for every row of the right table, find the rows with the same key.
- 5 sizes, from 10,000 to 2,000,000 rows per table. Half of the right rows have a match.
- 1 warm-up run, then 7 recorded runs per size. Every run checks the number of matches and a checksum of the matching pairs.
- 107 small test cases compare the answer with a nested-loop join, which simply tries every pair of rows.

| Rows per table | Build (ms) | Look up (ms) | Total (ms) | Total per row (ns) |
|---|---|---|---|---|
| 10,000 | 0.017 | 0.023 | 0.040 | 4.0 |
| 100,000 | 0.133 | 1.008 | 1.141 | 11.4 |
| 500,000 | 0.704 | 7.311 | 8.079 | 16.2 |
| 1,000,000 | 2.822 | 19.228 | 21.915 | 21.9 |
| 2,000,000 | 6.532 | 47.254 | 54.042 | 27.0 |

*Table 1. Simple hash join, medians of 7 runs.*

The work per row is the same at every size, but the time per row grew from 4.0 ns to 27.0 ns. Looking up took 88.1% of the time at 2,000,000 rows (on the Ryzen laptop, where we first ran it, 74.5%). Each look-up jumps to a random place in a large table, and that place is usually not in the cache.

<!-- toc: Experiment 2b: Revised bucket rule -->

Experiment 2b ran the same join with a different bucket rule, about 1 bucket for every 4 rows (commit d28429e). At 2,000,000 rows it took 136.401 ms, 2.5 times the 54.042 ms above. Experiment 6 uses this rule.

<!-- toc: Experiment 3: Radix partitioning -->

**Experiment 3: radix partitioning.** How much does it cost to cut a table into pieces, and when do 2 or 3 passes beat 1?

- The table has 16,777,216 rows of 8 bytes (128 MiB).
- The program cuts it into 2^B pieces, for B = 0 to 20 bits. It does this in 1, 2 or 3 passes. Each pass first counts the rows per piece, then copies each row to its piece.
- 1 warm-up run, then 15 recorded runs of every setting, in a new order every round. Every result is checked.

| Bits | Pieces | 1 pass (ns per row) | 2 passes | 3 passes |
|---|---|---|---|---|
| 0 | 1 | 1.85 | | |
| 8 | 256 | 1.31 | 3.21 | 5.20 |
| 12 | 4,096 | 1.51 | 2.68 | 4.69 |
| 16 | 65,536 | 2.21 | 2.64 | 4.30 |
| 18 | 262,144 | 3.82 | 2.60 | 4.14 |
| 20 | 1,048,576 | 5.61 | 2.80 | 4.12 |

*Table 2. Cost of cutting 16,777,216 rows, medians of 15 runs. 0 bits is a plain copy. Every bit count from 0 to 20 is in report 3.*

![Figure 4. Total time to cut 16,777,216 rows, all passes together, against the number of bits (log scale). Dotted lines: where the number of pieces passes the number of cache lines in the first cache (L1: 1,024 lines, at 10 bits) and in the second cache (L2: 131,072 lines, at 17 bits), and where it passes the number of memory pages the processor can look up quickly (its TLB): 160 in the first level (TLB1, at 7.3 bits) and 3,072 in the second (TLB2, at 11.6 bits). macOS does not report the TLB sizes; we measured them (report/probes/). Drawn like the time panel of Figure 9 in the paper.](figures/fig04-radix-passes.png)

From 2 to 15 bits, 1 pass took 21.9 to 36.3 ms for the whole table (1.30 to 2.16 ns per row), close to a plain copy (31.1 ms, 1.85 ns per row). The one exception was 1 bit: 47.0 ms (2.80 ns per row). Two passes only became cheaper than 1 from 18 bits (43.6 ms against 64.1 ms). Three passes were never the fastest. The paper's reason for several passes still shows, but much later: on 1999 hardware the limit was about 6 bits.

**Why the curve has this shape.** Each pass is 2 sweeps over the table: one counts the rows for each piece, and one copies each row to its piece's next free slot. The saved timings time the 2 sweeps separately. At 1 bit, counting took 1.41 ns per row, against 0.81 at 2 bits. With only 2 counters, half the rows add 1 to the same counter as the row before, and must wait for that addition to finish. A small test confirms it: with the same 2 counters but the rows taking turns between them, counting took 0.26 ns per row instead of 1.41 (report/probes/). From 2 to 9 bits this waiting fades, and the open 128-byte line of every piece still fits in the first cache. Past the L1 and TLB2 lines, copying rose from 0.77 ns per row at 10 bits to 1.26 at 13 bits. At 13 bits the pieces fill 8,192 pages, 2.7 times what the second TLB level holds.

Past the L2 line, copying took 1.87 ns per row at 17 bits, 3.11 at 18 and 4.76 at 20. Every piece keeps one open line, so at 18 bits the open lines total 32 MiB, twice the 16 MiB second cache. A line is then thrown out before it is full, and the next row for that piece must fetch it again from main memory. This is the cache, not the TLB: from 13 bits on, the pages in use stay at 8,192, yet copying took 3.8 times as long at 20 bits as at 13. Two passes cut on at most 10 bits each, so each pass stays cheap: from 14 to 20 bits they took 2.60 to 2.80 ns per row in total. They beat 1 pass from 18 bits, where 1 pass starts paying for main memory. A third pass added 1.29 to 1.77 ns per row, so 3 passes beat 1 pass only from 19 bits, and never beat 2. macOS does not let a program count cache or TLB misses, so these causes are read from the timings, not from counted misses.

<!-- toc: Experiment 4: Simple join against radix join -->

**Experiment 4: simple join against radix join.** Does cutting the tables first make the join faster, even though cutting reads and writes all the data one more time?

- 7 sizes, from 100,000 to 32,000,000 rows per table.
- Radix bits 2 to 18, in 1 or 2 passes. 1 warm-up run, then 15 recorded runs of every setting.
- Both joins use the same hash table code, the same data and the same answer check.

| Rows per table | Simple (ms) | Best radix (ms) | Best setting | Radix is faster by |
|---|---|---|---|---|
| 100,000 | 1.1 | 1.1 | 8 bits, 1 pass | 0.98x (a tie) |
| 1,000,000 | 18.3 | 12.2 | 12 bits, 1 pass | 1.50x |
| 2,000,000 | 46.9 | 24.8 | 10 bits, 1 pass | 1.89x |
| 4,000,000 | 110.6 | 51.4 | 10 bits, 1 pass | 2.15x |
| 8,000,000 | 232.0 | 102.9 | 12 bits, 1 pass | 2.25x |
| 16,000,000 | 516.4 | 207.1 | 12 bits, 1 pass | 2.49x |
| 32,000,000 | 1,118.0 | 456.5 | 12 bits, 1 pass | 2.45x |

*Table 3. Simple join against the fastest radix setting, medians of 15 runs.*

![Figure 5. Total time of both joins as the tables grow (both axes log scale). Dotted line: where the simple join's hash table reaches the size of the second cache (16 MiB). Drawn like Figure 13 of the paper.](figures/fig05-simple-vs-radix.png)

In Figure 5 the two lines start together at 100,000 rows, and the gap grows to 2.45 times at 32,000,000 rows (1,118.0 ms against 456.5 ms). Per row, the simple join's time grew from 11 ns to 35 ns as its table outgrew the caches. The radix join stayed between 11 and 14 ns per row at every size. At 32,000,000 rows the simple join spent 897 ms looking up. The radix join spent 118 ms cutting both tables, then 337 ms looking up. The fastest setting used 1 pass at every size.

<!-- toc: Experiment 4b: Small tables -->

**Experiment 4b: small tables.** Our professor asked: is there a radix setting whose extra work makes the simple join the faster one on small tables? Experiment 4 started at 100,000 rows. Experiment 4b runs the same program, `src/radix_join.c`, on 11 sizes from 1,000 to 1,000,000 rows.

- Every radix setting the program allows: 1 to 18 bits, in 1 or 2 passes, as long as each piece gets at least 4 rows. That is 13 settings at 1,000 rows and 33 at 1,000,000 rows.
- 1 warm-up run, then 15 recorded runs of every setting, in a new shuffled order each round.
- Run on 2026-12-01. Just before it, 6 settings were timed again and compared with experiment 4's official run. The largest difference was 9%, so the laptop was quiet.

| Rows per table | Simple (µs) | Best radix (µs) | Best setting | Radix is faster by | Radix settings slower than simple | 2 bits in 2 passes, against simple |
|---|---|---|---|---|---|---|
| 1,000 | 2.4 | 4.8 | 6 bits, 1 pass | 0.49x | 13 of 13 | 5.49x as long |
| 2,000 | 4.8 | 9.2 | 6 bits, 1 pass | 0.52x | 15 of 15 | 5.49x as long |
| 4,000 | 28.4 | 24.2 | 8 bits, 1 pass | 1.17x | 11 of 17 | 2.08x as long |
| 8,000 | 80.6 | 71.8 | 7 bits, 1 pass | 1.12x | 17 of 19 | 1.85x as long |
| 16,000 | 173.1 | 168.8 | 4 bits, 1 pass | 1.03x | 20 of 21 | 1.85x as long |
| 32,000 | 353.7 | 363.7 | 8 bits, 1 pass | 0.97x | 23 of 23 | 1.92x as long |
| 64,000 | 748.4 | 739.5 | 9 bits, 1 pass | 1.01x | 23 of 25 | 1.88x as long |
| 100,000 | 1,105.6 | 1,138.3 | 9 bits, 1 pass | 0.97x | 27 of 27 | 1.91x as long |
| 250,000 | 3,224.8 | 2,923.2 | 11 bits, 1 pass | 1.10x | 20 of 29 | 1.73x as long |
| 500,000 | 6,875.0 | 5,967.3 | 12 bits, 1 pass | 1.15x | 20 of 31 | 1.67x as long |
| 1,000,000 | 18,111.2 | 12,202.2 | 11 bits, 1 pass | 1.48x | 4 of 33 | 1.36x as long |

*Table 3a. Experiment 4b: the simple join against every radix setting at small sizes, medians of 15 runs. µs: millionths of a second. "Radix is faster by" below 1 means the simple join was faster.*

![Figure 5b. Experiment 4b: time per row of the simple join, the fastest radix setting at each size, and the slowest setting (2 bits in 2 passes), from 1,000 to 1,000,000 rows. Dotted line: where the simple join's hash table reaches the size of the first cache (128 KiB). Medians of 15 runs.](figures/fig05b-small-tables.png)

The answer is yes, in 3 ways:

- **Below 4,000 rows the simple join beat every radix setting.** At 1,000 and 2,000 rows it took about half the time of the fastest radix setting: 2.4 µs against 4.8 µs at 1,000 rows. Its hash table is about 24 KB at 1,000 rows and 47 KB at 2,000 rows, smaller than the first cache (128 KiB). There is no slow memory to avoid, so cutting the tables is only extra work.
- **From 4,000 to 100,000 rows it was close.** The fastest radix setting and the simple join stayed within 17% of each other, and the winner changed from size to size: radix at 4,000, 8,000, 16,000 and 64,000 rows, simple at 32,000 and 100,000 rows. At every one of these sizes most radix settings lost: from 11 of 17 to 27 of 27. Between 2,000 and 8,000 rows the simple join's time per row grew from 2.4 ns to 10.1 ns, as its hash table grew from about 47 KB to about 189 KB, past the first cache.
- **One setting lost at every size: 2 bits in 2 passes.** It took 1.36 to 5.49 times as long as the simple join at every size from 1,000 to 1,000,000 rows. In experiment 4 it also lost at every size up to 32,000,000 rows. It cuts the tables into only 4 pieces, which are still too big for the cache, and it copies both tables twice.

From 250,000 rows on, the fastest radix setting won: 1.10 times as fast at 250,000 rows and 1.48 times at 1,000,000 rows. At 1,000,000 rows only 4 of 33 settings lost: 1 bit, and 2, 3 and 4 bits in 2 passes.

Two limits of this test:

- At 1,000 to 4,000 rows a whole join takes 2 to 30 µs, and the first runs were slower. At 1,000 rows the simple join's first 5 recorded runs took 4.2 to 15.3 µs, and its last 10 took 2.2 to 2.4 µs. The table uses the middle value (median) of the 15 runs. Every setting's runs were mixed in the same shuffled rounds, so all settings went through the same warm-up.
- "Best radix" is the lowest of 13 to 33 medians; the simple join has only 1. Picking the lowest of many numbers favours radix a little, so the close results from 4,000 to 100,000 rows may lean towards radix.

#### 2.1.2 Extensions: our own experiments

<!-- toc: Experiment 5: Threads -->

**Experiment 5: threads.** Does the radix join keep its lead when 1, 2, 4 or 8 threads share the work?

- 16,000,000 rows per table. Radix setting 12 bits in 1 pass, the fastest at this size in experiment 4.
- The M5 has 4 fast cores and 6 slower ones. macOS does not let a program choose its cores, so with 8 threads at least 4 run on slower cores.
- 1 warm-up run, then 15 recorded runs.

| Threads | Simple total (ms) | Radix total (ms) | Simple: times faster than 1 thread | Radix: times faster than 1 thread |
|---|---|---|---|---|
| 1 | 500.7 | 247.9 | 1.00x | 1.00x |
| 2 | 259.0 | 127.7 | 1.93x | 1.94x |
| 4 | 166.6 | 73.2 | 3.00x | 3.39x |
| 8 | 128.6 | 47.5 | 3.89x | 5.22x |

*Table 4. Both joins with threads, medians of 15 runs.*

![Figure 5a. Table 4 as curves. Left: total time. Right: times faster than 1 thread; dashed grey line: perfect (2 threads twice as fast, 8 threads 8 times). Dotted line: the M5's 4 fast cores; with 8 threads at least 4 run on slower cores.](figures/fig05a-threads.png)

The radix join was faster at every thread count, 47.5 ms against 128.6 ms with 8 threads. Its look-up phase gained the most from threads (6.12 times faster with 8). The simple join's build gained the least (2.35 times).

<!-- toc: Experiment 6: Working-set size and chain growth -->

**Experiment 6: simple hash join, working-set size and chain growth.** Our professor asked us to connect the hash join with the stride experiment, use size on the x-axis and observe collisions. We studied the original key distribution first, then a controlled distribution with increasing chain lengths.

Setup: AMD Ryzen 7 7840HS, Ubuntu in WSL2, one thread pinned to logical processor 0. Both versions use the smallest power-of-two bucket count at least ceil(build rows / 4). We tested 16 sizes with one warmup and seven measured runs each. Records are 8 bytes; keys are unique within each input with a 50% match rate. Every run checks the match count and checksum.

**1. Execution time versus number of records**

![Figure 6. Median build, probe and total time against records per input, using `hash_join.c`.](figures/fig06-exp6-time.png)

| Rows per input | Build ms | Probe ms | Total ms |
|---|---|---|---|
| 10,000 | 0.028 | 0.124 | 0.149 |
| 100,000 | 0.277 | 5.657 | 5.943 |
| 500,000 | 1.641 | 64.887 | 68.797 |
| 1,000,000 | 3.555 | 168.302 | 171.502 |
| 2,000,000 | 9.719 | 372.508 | 381.113 |

*Table 5. Selected sizes; medians of seven runs.*

Probing took most of the time. Total time increases partly because larger inputs require more work. We therefore also examine probe time per right record. Each phase median is calculated separately, so build and probe medians need not add exactly to the total. Allocation and bucket initialisation are included in build time; input generation and diagnostics are outside timing.

**2. Original key distribution.** Build working set = left records + bucket heads + chain links. It excludes the right input, although probing also reads it. Probe cost is median probe time divided by right-record count. Dashed lines mark the configured 32 KiB L1 data, 1 MiB L2 and shared 16 MiB L3 capacities.

![Figure 7. Median probe time per right record against estimated build working-set size.](figures/fig07-exp6-working-set.png)

| Rows per input | Build size (MiB) | Mean chain | Comparisons per probe | Probe ns per record |
|---|---|---|---|---|
| 1,792 | 0.0312 | 3.61 | 4.03 | 13.54 |
| 57,344 | 1.0000 | 3.60 | 3.99 | 61.69 |
| 500,000 | 8.6294 | 3.90 | 4.31 | 129.77 |
| 786,432 | 14.0000 | 3.16 | 3.50 | 151.85 |
| 917,504 | 16.0000 | 3.61 | 4.00 | 146.22 |
| 1,048,576 | 18.0000 | 4.08 | 4.50 | 206.19 |
| 2,000,000 | 34.5176 | 3.90 | 4.32 | 186.25 |

*Table 6. Selected points, including cache-capacity reference sizes and the last dip.*

At 32 KiB, 1 MiB and 16 MiB, comparisons stay near four while probe cost rises from 13.54 to 61.69 to 146.22 ns per record. Longer chains alone do not explain this increase. Memory-access costs could contribute, but cache misses were not measured.

At the last point, comparisons fall from 4.50 to 4.32 and probe cost falls from 206.19 to 186.25 ns. Reduced search work may contribute to that dip. Other dips occur even when comparisons increase. Collision and chain counts are collected outside the timed runs; mean chain length excludes empty buckets.

**3. Changed key distribution.** In `distributed_hash_join.c`, only input generation changes. Unique keys are selected into a subset of buckets, with nearly equal occupied-chain lengths. The target mean rises from 4 to 19 across the input sizes.

Build, probe, hashing, bucket sizing, matching row-ID pairs and timing boundaries remain the same. Generation is outside timing.

![Figure 7a. Probe cost against allocated build size with controlled chain growth; a separate measured run.](figures/fig07a-exp6-chain-growth.png)

| Rows per input | Build size (MiB) | Mean chain | Collision insertions | Comparisons per probe | Probe ns per record |
|---|---|---|---|---|---|
| 256 | 0.0044 | 4.00 | 192 | 4.00 | 11.52 |
| 57,344 | 1.0000 | 11.00 | 52,131 | 11.00 | 109.57 |
| 500,000 | 8.6294 | 14.00 | 464,286 | 14.00 | 394.97 |
| 786,432 | 14.0000 | 15.00 | 734,004 | 15.00 | 648.04 |
| 917,504 | 16.0000 | 16.00 | 860,160 | 16.00 | 938.84 |
| 1,000,000 | 17.2588 | 17.00 | 941,177 | 17.00 | 844.30 |
| 1,048,576 | 18.0000 | 18.00 | 990,322 | 18.00 | 1024.91 |
| 2,000,000 | 34.5176 | 19.00 | 1,894,737 | 19.00 | 1219.26 |

*Table 7. Selected controlled-distribution measurements. A collision insertion enters an already occupied bucket.*

Mean chain length, comparisons per probe and collision insertions increase with input size. Probe cost generally rises, but dips remain. Increasing chain length does not guarantee increasing time at every point.

<!-- toc: Experiment 7: Which of the paper’s conclusions still hold? -->

**Experiment 7: which of the paper's conclusions still hold?** This step puts the evidence from experiments 1 to 5 next to each claim of the paper.

| Paper's claim | Our evidence on the M5 | Verdict |
|---|---|---|
| Waiting for memory, not computing, is the slow part when data does not fit in the cache. | Experiment 1: the same number of reads took 20 times as long at stride 256 as at stride 1. | Still holds |
| A hash join gets slower per row once its table outgrows the caches. | Experiment 2: 4.0 ns per row at 10,000 rows, 27.0 ns at 2,000,000. | Still holds |
| Cutting the tables into cache-sized pieces makes the join faster, despite the extra pass. | Experiment 4: 2.45 times faster at 32,000,000 rows; a tie at 100,000 rows. Experiment 4b: at 1,000 and 2,000 rows the simple join was about twice as fast as any radix setting. | Holds once the hash table outgrows the first cache |
| One cutting pass gets slow when it writes to too many pieces. | Experiment 3: about 1.7 ns per row up to 15 bits; 5.61 ns at 20 bits. | Still holds |
| Several passes beat 1 pass for a large number of pieces. | Experiment 3: 2 passes win only from 18 bits. Experiment 4: the best setting was always 1 pass. | Much weaker |
| A cost model built from cache sizes can pick good settings. | Experiment 4: our simplified model's pick was as fast as the fastest, within noise, at 7 of 7 sizes. | Holds, roughly |
| (Ours) A cut-up join works well with threads. | Experiment 5: with 8 threads, radix 5.22 times faster than 1 thread, simple 3.89 times. | Still holds |

*Table 8. The paper's claims against our evidence.*
