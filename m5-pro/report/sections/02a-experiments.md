## 2. Experiments

We did the work in 10 steps. Figure 2 shows their order, taken from the project's history of saved versions (its commits). Steps 1 to 4 repeat the experiments of the paper. The other steps are our own.

![Figure 2. The order of the work, taken from the project's saved versions (its commits). Blue: repeating the paper's experiments. Orange: our own work.](figures/fig02-timeline.png)

We first ran steps 1 to 4 on 3 different computers. Times from different computers cannot be compared, because each computer runs at its own speed. So we ran everything again on one laptop, the Apple M5. Every number in this report comes from the M5, except experiment 6, which ran on the AMD Ryzen laptop.

### 2.1 Investigating the memory bottleneck

#### 2.1.1 Baseline: experiments from the paper

<!-- toc: Experiment 1: Stride scan -->

**Experiment 1: stride scan.** The stride is the gap, in bytes, between one read and the next. This experiment asks: if a program makes the same number of reads, does the stride change how long the reading takes?

- The program reads 200,000 bytes, one at a time. Reading them all once is one scan. The stride is 1 byte, then 2, then 4 and so on, doubling each time up to 1,024 bytes.
- Before each timed scan, the program reads a separate 512 MiB block of memory (1 MiB is about a million bytes). This pushes the data out of the cache, the small, fast memory next to the processor. The timed scan must then fetch its data from main memory, the large, slow memory.
- There are 3 warm-up rounds first, which are not recorded, so that the program and its data are loaded before timing starts. Then come 30 recorded runs for each stride. Every round times the strides in a new order.

![Figure 3. Time of one scan of 200,000 reads against the stride (the gap between reads), after the data was pushed out of the cache. Each point is the median, the middle time, of 30 runs. Drawn like Figure 3 of the paper.](figures/fig03-stride-scan.png)

At stride 1, one scan took 0.049 ms (a ms is one thousandth of a second). At stride 256 the same number of reads took 0.993 ms, about 20 times as long. The largest jump came between stride 64 (0.175 ms) and stride 128 (1.006 ms).

On the M5, data moves between main memory and the cache in blocks of 128 bytes, called cache lines. At small strides, the next reads find their bytes in a block that is already in the cache. From stride 128 onwards each read needs a block of its own, so every read has to wait for main memory.

<!-- toc: Experiment 2: Simple hash join -->

**Experiment 2: simple hash join.** The simple join builds one hash table over the whole left table, then looks up every row of the right table in it. This experiment asks where that join spends its time, and whether its time per row changes as the tables grow.

- The build step puts every row of the left table into a hash table: a set of numbered slots called buckets. Each row goes into the bucket picked by its key's hash, a number computed from the key. The look-up step then takes each row of the right table, goes to its bucket, and finds the rows with the same key.
- The tables come in 5 sizes, from 10,000 to 2,000,000 rows each. Half of the rows of the right table have a match in the left table.
- Each size gets 1 warm-up run and then 7 recorded runs. Every run checks the number of matches and a checksum: one number computed from all matching pairs, which is the same for any two joins that find the same pairs.
- 107 small tests also compare the answer with that of a nested-loop join. That is the simplest join: it tries every pair of rows.

| Rows per table | Build (ms) | Look up (ms) | Total (ms) | Total per row (ns) |
|---|---|---|---|---|
| 10,000 | 0.017 | 0.023 | 0.040 | 4.0 |
| 100,000 | 0.133 | 1.008 | 1.141 | 11.4 |
| 500,000 | 0.704 | 7.311 | 8.079 | 16.2 |
| 1,000,000 | 2.822 | 19.228 | 21.915 | 21.9 |
| 2,000,000 | 6.532 | 47.254 | 54.042 | 27.0 |

*Table 1. Simple join, median of 7 runs.*

The time per row grew from 4.0 ns to 27.0 ns, although each row needs the same work at every size. At 2,000,000 rows, 88.1% of the time went to the look-up step. On the AMD Ryzen laptop, where we first ran this experiment, that share was 74.5%. Each look-up goes to a random bucket in a large hash table. That bucket is usually not in the cache, so the processor waits for main memory.

<!-- toc: Experiment 2b: Revised bucket rule -->

In experiment 2b we ran the same join with a different rule for the number of buckets: about 1 bucket for every 4 rows (commit d28429e). At 2,000,000 rows it took 136.401 ms. That is 2.5 times the 54.042 ms above. Experiment 6 uses this rule.

<!-- toc: Experiment 3: Radix partitioning -->

**Experiment 3: radix partitioning.** Before it joins them, the radix join splits both tables into partitions, small parts that fit in the cache. This step is partitioning. It picks each row's partition from the last few binary digits (bits) of the key's hash. A pass is one round of partitioning over the whole table. With 1 pass the table is partitioned once. With 2 passes each partition is partitioned again, and with 3 passes a third time. This experiment asks how long the partitioning takes, and when 2 or 3 passes beat 1.

- The table has 16,777,216 rows of 8 bytes each, 128 MiB in total.
- The program splits it into 2^B partitions (2 multiplied by itself B times), for B = 0 to 20 bits, in 1, 2 or 3 passes. Each pass first counts how many rows go to each partition, and then copies every row to its partition.
- Each setting gets 1 warm-up run and 15 recorded runs, and every round runs the settings in a new order. Every result is checked.

| Bits | Partitions | 1 pass (ns per row) | 2 passes | 3 passes |
|---|---|---|---|---|
| 0 | 1 | 1.85 | | |
| 8 | 256 | 1.31 | 3.21 | 5.20 |
| 12 | 4,096 | 1.51 | 2.68 | 4.69 |
| 16 | 65,536 | 2.21 | 2.64 | 4.30 |
| 18 | 262,144 | 3.82 | 2.60 | 4.14 |
| 20 | 1,048,576 | 5.61 | 2.80 | 4.12 |

*Table 2. Time to partition 16,777,216 rows, median of 15 runs. 0 bits means a single partition, so it is a plain copy. Every bit count from 0 to 20 is in report 3.*

![Figure 4. Total time to partition 16,777,216 rows, all passes together, against the number of bits (log scale: each step multiplies the value by the same amount). Dotted lines mark where the number of partitions grows past the number of 128-byte blocks (cache lines) that a cache holds: 1,024 lines in the first cache (L1, at 10 bits) and 131,072 lines in the second cache (L2, at 17 bits). Other dotted lines mark where it grows past the processor's short list of recent memory pages (its TLB). The processor divides memory into blocks called pages, and the list lets it find those pages fast. The list holds 160 pages in its first level (TLB1, at 7.3 bits) and 3,072 in its second (TLB2, at 11.6 bits). macOS does not report the TLB sizes, so we measured them (report/probes/). Drawn like the time part of Figure 9 in the paper.](figures/fig04-radix-passes.png)

With 1 pass and 2 to 15 bits, partitioning the whole table took 21.9 to 36.3 ms (1.30 to 2.16 ns per row). That is close to a plain copy of the table, which took 31.1 ms (1.85 ns per row). The one exception was 1 bit, at 47.0 ms (2.80 ns per row). Two passes became faster than 1 only from 18 bits (43.6 ms against 64.1 ms). Three passes were never the fastest. The paper used more than 1 pass because 1 pass gets slow when it writes to too many partitions. That still happens on the M5, but only from 18 bits. On 1999 hardware the limit was about 6 bits.

**Why the curve has this shape.** A pass goes over the table 2 times. The first sweep counts how many rows go to each partition. The second sweep copies each row to the next free slot of its partition. Our saved timings measure the 2 sweeps apart. At 1 bit, counting took 1.41 ns per row, against 0.81 at 2 bits. With 1 bit there are only 2 partitions, so only 2 counters. Half of the rows then add 1 to the same counter as the row before them, and must wait for that addition to finish. A small test confirms this (report/probes/). It used the same 2 counters, but made the rows take turns: one row used the first counter, the next row the second. Counting then took 0.26 ns per row, against 1.41.

From 2 to 9 bits this waiting shrinks. The copy sweep also keeps one block of 128 bytes open for each partition: the block that the next row of that partition goes into. Up to 9 bits, these open blocks all still fit in the first cache. Past the dotted lines for the first cache (L1) and the second level of the page list (TLB2) in Figure 4, copying rose from 0.77 ns per row at 10 bits to 1.26 at 13 bits. At 13 bits the partitions take up 8,192 memory pages. That is 2.7 times what the second level of the page list holds.

Past the dotted line for the second cache (L2), copying cost 1.87 ns per row at 17 bits, 3.11 at 18 and 4.76 at 20. Each partition keeps one open block. At 18 bits the open blocks add up to 32 MiB, twice the 16 MiB of the second cache. So a block is pushed out of the cache before it is full. The next row for that partition must then fetch the block again from main memory. This slowdown comes from the cache. The page list (TLB) cannot explain it: from 13 bits on, the number of pages in use stays at 8,192, yet copying took 3.8 times as long at 20 bits as at 13.

With 2 passes, each pass partitions on at most 10 bits, so each pass stays fast. From 14 to 20 bits, 2 passes took 2.60 to 2.80 ns per row in total. They beat 1 pass from 18 bits, which is where 1 pass starts to wait for main memory. A third pass added 1.29 to 1.77 ns per row. So 3 passes beat 1 pass only from 19 bits, and never beat 2. macOS does not let a program count cache misses (reads whose data is not in the cache) or TLB misses (pages missing from the short list). So we worked out these causes from the timings alone. No misses were counted.

<!-- toc: Experiment 4: Simple join against radix join -->

**Experiment 4: simple join against radix join.** Partitioning the tables first means reading and writing all the data one more time. This experiment asks whether the radix join is still faster than the simple join, despite that extra work.

- The experiment uses 7 sizes, from 100,000 to 32,000,000 rows per table.
- The radix join is tried with 2 to 18 bits, in 1 or 2 passes. Each setting gets 1 warm-up run and then 15 recorded runs.
- Both joins use the same hash table code and the same data. The same check confirms both answers.

| Rows per table | Simple (ms) | Fastest radix (ms) | Fastest setting | Radix is faster by |
|---|---|---|---|---|
| 100,000 | 1.1 | 1.1 | 8 bits, 1 pass | 0.98x (a tie) |
| 1,000,000 | 18.3 | 12.2 | 12 bits, 1 pass | 1.50x |
| 2,000,000 | 46.9 | 24.8 | 10 bits, 1 pass | 1.89x |
| 4,000,000 | 110.6 | 51.4 | 10 bits, 1 pass | 2.15x |
| 8,000,000 | 232.0 | 102.9 | 12 bits, 1 pass | 2.25x |
| 16,000,000 | 516.4 | 207.1 | 12 bits, 1 pass | 2.49x |
| 32,000,000 | 1,118.0 | 456.5 | 12 bits, 1 pass | 2.45x |

*Table 3. The simple join against the fastest radix setting, median of 15 runs. In the last column, x means "times as fast".*

![Figure 5. Total time of both joins as the tables grow (both axes on a log scale). Dotted line: where the simple join's hash table reaches the size of the second cache (16 MiB). Drawn like Figure 13 of the paper.](figures/fig05-simple-vs-radix.png)

In Figure 5 the two lines start together at 100,000 rows. Then the gap grows. At 32,000,000 rows the radix join was 2.45 times as fast (456.5 ms against 1,118.0 ms). As the simple join's hash table grew past the caches, its time per row rose from 11 ns to 35 ns. The radix join stayed between 11 and 14 ns per row at every size. At 32,000,000 rows the simple join spent 897 ms on look-ups. The radix join spent 118 ms partitioning both tables and then 337 ms on its look-ups. At every size, the fastest radix setting used 1 pass.

<!-- toc: Experiment 4b: Small tables -->

**Experiment 4b: small tables.** Partitioning the tables is extra work. Our professor asked whether, on small tables, there is a radix setting whose extra work makes the simple join the faster one. Experiment 4 had started at 100,000 rows. Experiment 4b runs the same program, `src/radix_join.c`, on 11 sizes from 1,000 to 1,000,000 rows.

- The test tries every radix setting that the program allows: 1 to 18 bits, in 1 or 2 passes, as long as each partition gets at least 4 rows. That gives 13 settings at 1,000 rows and 33 at 1,000,000 rows.
- Each setting got 1 warm-up run and 15 recorded runs. Every round ran the settings in a new shuffled order.
- The experiment ran on 2026-12-01. Just before it, we timed 6 settings again and compared them with the main recorded run of experiment 4. The largest difference was 9%. So the laptop was quiet: no other work was slowing it down.

| Rows per table | Simple (µs) | Fastest radix (µs) | Fastest setting | Radix is faster by | Radix settings slower than simple | 2 bits in 2 passes, against simple |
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

*Table 3a. Experiment 4b: the simple join against every radix setting at small sizes, median of 15 runs. µs: millionths of a second. "Radix is faster by" below 1 means the simple join was faster.*

![Figure 5b. Experiment 4b: time per row of the simple join, of the fastest radix setting at each size, and of the slowest setting (2 bits in 2 passes), from 1,000 to 1,000,000 rows. Dotted line: where the simple join's hash table reaches the size of the first cache (128 KiB). Median of 15 runs.](figures/fig05b-small-tables.png)

The answer is yes, in 3 ways:

- **Below 4,000 rows the simple join beat every radix setting.** At 1,000 and 2,000 rows it needed about half the time of the fastest radix setting: 2.4 µs against 4.8 µs at 1,000 rows. Its hash table is about 24 KB at 1,000 rows and 47 KB at 2,000 rows. Both are smaller than the first cache (128 KiB). So the join has no slow memory to avoid, and partitioning the tables is only extra work.
- **From 4,000 to 100,000 rows it was close.** The fastest radix setting and the simple join stayed within 17% of each other. The winner changed from size to size. Radix won at 4,000, 8,000, 16,000 and 64,000 rows, and the simple join won at 32,000 and 100,000 rows. At each of these sizes more than half of the radix settings lost, from 11 of 17 to 27 of 27. Between 2,000 and 8,000 rows the simple join's time per row rose from 2.4 ns to 10.1 ns. Over the same sizes its hash table grew from about 47 KB to about 189 KB, past the size of the first cache.
- **One setting lost at every size: 2 bits in 2 passes.** At every size from 1,000 to 1,000,000 rows it took 1.36 to 5.49 times as long as the simple join. It also lost at every size in experiment 4, up to 32,000,000 rows. This setting splits the tables into only 4 partitions, which stay too big for the cache. It also copies both tables twice.

From 250,000 rows on, the fastest radix setting won. It was 1.10 times as fast at 250,000 rows and 1.48 times as fast at 1,000,000 rows. At 1,000,000 rows only 4 of 33 settings lost: 1 bit, and 2, 3 and 4 bits in 2 passes.

This test has two limits:

- From 1,000 to 4,000 rows a whole join takes only 2 to 30 µs, and the first runs were slower. At 1,000 rows the first 5 recorded runs of the simple join took 4.2 to 15.3 µs, while its last 10 took 2.2 to 2.4 µs. The table gives the middle value (median) of the 15 runs. The runs of every setting were mixed together in the same shuffled rounds, so all settings had the same warm-up.
- "Fastest radix" is the lowest of 13 to 33 medians, while the simple join has only 1. Picking the lowest of 13 to 33 numbers gives a low number by chance alone. So this comparison favours radix by a small amount, and the close results from 4,000 to 100,000 rows may be tilted towards radix.

#### 2.1.2 Extensions: our own experiments

<!-- toc: Experiment 5: Threads -->

**Experiment 5: threads.** A thread is one line of work inside a program. Two or more threads can run at the same time, each on its own core, one of the processor's workers. This experiment asks whether the radix join stays ahead of the simple join when the work is shared among 1, 2, 4 or 8 threads.

- Each table has 16,000,000 rows. The radix join uses 12 bits in 1 pass, which was the fastest setting at this size in experiment 4.
- The M5 has 4 fast cores and 6 slower ones. On macOS a program cannot choose which cores it runs on. So with 8 threads, at least 4 of them run on slower cores.
- There is 1 warm-up run and then 15 recorded runs.

| Threads | Simple total (ms) | Radix total (ms) | Simple: times as fast as 1 thread | Radix: times as fast as 1 thread |
|---|---|---|---|---|
| 1 | 500.7 | 247.9 | 1.00x | 1.00x |
| 2 | 259.0 | 127.7 | 1.93x | 1.94x |
| 4 | 166.6 | 73.2 | 3.00x | 3.39x |
| 8 | 128.6 | 47.5 | 3.89x | 5.22x |

*Table 4. Both joins with threads, median of 15 runs.*

![Figure 5a. Table 4 drawn as curves. Left: total time. Right: how many times as fast as 1 thread. Dashed grey line: the ideal, where 2 threads are twice as fast and 8 threads are 8 times as fast. Dotted line: the M5's 4 fast cores; with 8 threads at least 4 run on slower cores.](figures/fig05a-threads.png)

The radix join was faster at every thread count. With 8 threads it took 47.5 ms, against 128.6 ms for the simple join. Of all the steps, the radix join's look-up step gained the most from threads: with 8 threads it was 6.12 times as fast as with 1. The simple join's build step gained the least: 2.35 times as fast.

<!-- toc: Experiment 6: Working-set size and chain growth -->

**Experiment 6: simple hash join, working-set size and chain growth.** Our professor asked us to link the hash join to the stride experiment (experiment 1), with the size of the data along the horizontal axis. The size we use is the working set: the data a step reads again and again while it runs. We were also asked to look at collisions. A collision happens when two different keys land in the same bucket. The rows that share a bucket are kept one after another in a list, called a chain. To find a key, a look-up walks along the chain of its bucket and compares keys one by one. We first studied the keys as the original program makes them. Then we chose the keys ourselves, so that the chains grow longer as the tables grow.

This experiment ran on a different laptop, with an AMD Ryzen 7 7840HS processor. It ran Ubuntu, a version of Linux, inside Windows through WSL2. The join ran as one thread, kept on logical processor 0 (one of the processor's workers). Both versions set the number of buckets the same way: divide the number of left rows by 4 and round up, then take the smallest power of two (a number reached by doubling 1 again and again) that is at least that large. We tested 16 sizes. Each size got one warm-up run and then seven recorded runs. Each row is 8 bytes. Within each table no key appears twice, and the match rate is 50%: half of the right rows have a match. Every run checks the number of matches and the checksum.

**1. Execution time versus number of records**

![Figure 6. Median time of the build step, the look-up step and the whole join, against the rows in each table, using `hash_join.c`.](figures/fig06-exp6-time.png)

| Rows per table | Build (ms) | Look-up (ms) | Total (ms) |
|---|---|---|---|
| 10,000 | 0.028 | 0.124 | 0.149 |
| 100,000 | 0.277 | 5.657 | 5.943 |
| 500,000 | 1.641 | 64.887 | 68.797 |
| 1,000,000 | 3.555 | 168.302 | 171.502 |
| 2,000,000 | 9.719 | 372.508 | 381.113 |

*Table 5. Chosen sizes; median of seven runs.*

The look-up step took most of the time. The total time grows partly because bigger tables mean more rows to join. To take that out, we also look at the look-up time per right row. The median of each step is taken on its own, so the build and look-up medians need not add up exactly to the total. Build time includes reserving the memory and setting up the empty buckets. Making the input tables and collecting the extra counts (such as chain lengths) are not timed.

**2. Original key distribution.** The build working set is the left rows, plus the start of each bucket's chain (one entry per bucket), plus the link from each row to the next row in its chain. Table 6 calls this the build size. It leaves out the right table, although the look-up step reads that table too. The look-up cost is the median look-up time divided by the number of right rows. Comparisons per look-up is the average number of keys that one look-up compares with its own. Dashed lines in Figure 7 mark the listed sizes of this laptop's first cache for data (L1, 32 KiB) and second cache (L2, 1 MiB). Another dashed line marks the shared 16 MiB third cache (L3).

![Figure 7. Median look-up time per right row against the estimated size of the build working set.](figures/fig07-exp6-working-set.png)

| Rows per table | Build size (MiB) | Average chain | Comparisons per look-up | Look-up (ns per row) |
|---|---|---|---|---|
| 1,792 | 0.0312 | 3.61 | 4.03 | 13.54 |
| 57,344 | 1.0000 | 3.60 | 3.99 | 61.69 |
| 500,000 | 8.6294 | 3.90 | 4.31 | 129.77 |
| 786,432 | 14.0000 | 3.16 | 3.50 | 151.85 |
| 917,504 | 16.0000 | 3.61 | 4.00 | 146.22 |
| 1,048,576 | 18.0000 | 4.08 | 4.50 | 206.19 |
| 2,000,000 | 34.5176 | 3.90 | 4.32 | 186.25 |

*Table 6. Chosen sizes, including the sizes that equal the cache sizes and the last dip (a point where the time fell as the size grew).*

Comparisons per look-up stay close to four at build sizes of 32 KiB, 1 MiB and 16 MiB. At the same three points, the look-up cost rises from 13.54 to 61.69 and then to 146.22 ns per row. So longer chains alone do not explain this rise. Waiting for main memory could add to it, but cache misses (reads whose data is not in the cache) were not measured.

At the last point, comparisons fall from 4.50 to 4.32, and the look-up cost falls from 206.19 to 186.25 ns. Fewer comparisons may explain part of that dip. But other dips happen even where comparisons rise. The collision and chain counts are collected outside the timed runs, and the average chain length leaves out empty buckets.

**3. Changed key distribution.** The second program, `distributed_hash_join.c`, changes only how the input tables are made. It still uses each key once, but picks the keys so that they land in only part of the buckets. The buckets that get rows all have chains of nearly the same length. As the tables grow, this target average chain length rises from 4 to 19.

The build step and the look-up step stay the same, and so do the hash and the number of buckets. The join still finds the same pairs of matching row numbers, and the timer starts and stops at the same places. Making the tables is not timed.

![Figure 7a. Look-up cost against the build size (all the memory reserved for it), with keys chosen so that the chains grow; a separate recorded run.](figures/fig07a-exp6-chain-growth.png)

| Rows per table | Build size (MiB) | Average chain | Collisions | Comparisons per look-up | Look-up (ns per row) |
|---|---|---|---|---|---|
| 256 | 0.0044 | 4.00 | 192 | 4.00 | 11.52 |
| 57,344 | 1.0000 | 11.00 | 52,131 | 11.00 | 109.57 |
| 500,000 | 8.6294 | 14.00 | 464,286 | 14.00 | 394.97 |
| 786,432 | 14.0000 | 15.00 | 734,004 | 15.00 | 648.04 |
| 917,504 | 16.0000 | 16.00 | 860,160 | 16.00 | 938.84 |
| 1,000,000 | 17.2588 | 17.00 | 941,177 | 17.00 | 844.30 |
| 1,048,576 | 18.0000 | 18.00 | 990,322 | 18.00 | 1024.91 |
| 2,000,000 | 34.5176 | 19.00 | 1,894,737 | 19.00 | 1219.26 |

*Table 7. Chosen sizes, with the chosen keys. A collision is counted each time a row is put into a bucket that already holds a row.*

As the tables grow, the average chain length rises, and so do the comparisons per look-up and the number of collisions. The look-up cost rises from 11.52 ns per row at 256 rows to 1219.26 ns at 2,000,000 rows, but it still dips at points. For example, it falls from 938.84 ns at 917,504 rows to 844.30 ns at 1,000,000 rows. So a longer chain does not always mean a longer time from one size to the next.

<!-- toc: Experiment 7: Which of the paper’s conclusions still hold? -->

**Experiment 7: which of the paper's conclusions still hold?** This step puts each claim of the paper next to our evidence from experiments 1 to 5.

| Paper's claim | Our evidence on the M5 | Verdict |
|---|---|---|
| Waiting for main memory, not computing, is the slow part when the data does not fit in the cache. | Experiment 1: the same number of reads took 20 times as long at stride 256 as at stride 1. | Still holds |
| A hash join takes longer per row once its hash table grows past the caches. | Experiment 2: 4.0 ns per row at 10,000 rows, 27.0 ns at 2,000,000. | Still holds |
| Partitioning the tables so that each partition fits in the cache makes the join faster, even with the extra pass. | Experiment 4: 2.45 times as fast at 32,000,000 rows; a tie at 100,000 rows. Experiment 4b: at 1,000 and 2,000 rows the simple join was about twice as fast as any radix setting. | Holds once the hash table grows past the first cache |
| One partitioning pass gets slow when it writes to too many partitions. | Experiment 3: about 1.7 ns per row up to 15 bits; 5.61 ns at 20 bits. | Still holds |
| Two or more passes beat 1 pass when the number of partitions is large. | Experiment 3: 2 passes win only from 18 bits. Experiment 4: the fastest setting was always 1 pass. | Much weaker: holds only from 18 bits |
| A formula that predicts the time from the cache sizes can pick fast settings. | Experiment 4: the pick of our simpler formula was as fast as the fastest, within noise (the spread between repeated runs), at 7 of 7 sizes. | Holds, within noise |
| (Ours) A radix join gains more from threads than a simple join. | Experiment 5: with 8 threads, radix was 5.22 times as fast as with 1 thread, simple 3.89 times. | Still holds |

*Table 8. The paper's claims next to our evidence.*
