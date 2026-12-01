### 2.4 MonetDB

MonetDB is a database built on the paper's ideas: two of the paper's authors, Boncz and Kersten, built it. We downloaded its code, built it on the M5, and ran its join on the tuner's data.

**How MonetDB joins today.** We followed a join from the SQL question down to the code that matches the rows.

![Figure 11. The path of a join through MonetDB today. File names are in MonetDB's code.](figures/fig11-monetdb-layers.png)

- Today MonetDB has no radix join. Its join code picks a merge join if both inputs are sorted, a binary search if one is sorted and that is cheaper, and otherwise a hash join. The hash join builds one hash table on all of one input, with about 8 boxes for every 7 rows (0.875 rows per box). Nothing cuts the input into cache-sized pieces.
- It had one until 2007. Boncz's radix module (`radix.mx`) was last built in September 2007. In October 2007 the build file switched it off. The file stayed in the code, unused, until it was deleted in March 2012.
- Nothing in MonetDB tunes the join by timing it. Every size in the join and the hash table is a fixed number in the code.

<!-- toc: MonetDB experiment 1: MonetDB’s join against the tuner’s join -->

**MonetDB experiment 1: MonetDB's own join against the tuner's join.** A small C program starts MonetDB's core inside itself (no server, no SQL), makes the tuner's tables with the tuner's own code, and calls MonetDB's join function, `BATjoin`. We went in 4 small steps:

1. Call MonetDB's join on 10 rows. Result: the same 5 matches and checksum as the tuner's nested-loop join.
2. One join at 1,048,576 rows. MonetDB picked a hash join, with the hash table on the same table the tuner uses. It took 40.70 ns per row, against the tuner's 9.95 (1 run each).
3. Building the hash table against looking up. Looking up took 68% of MonetDB's time at 1,048,576 rows and 73% at 16,777,216 rows.
4. MonetDB against the tuner's pick at 4 sizes, measured like the race.

| Rows per table | Tuner's pick (ns per row) | MonetDB (ns per row) | MonetDB ÷ tuner | Rounds the tuner won |
|---|---|---|---|---|
| 1,048,576 | 9.20 | 41.19 | 4.48 | 10 of 10 |
| 4,194,304 | 9.53 | 69.63 | 7.31 | 10 of 10 |
| 8,388,608 | 10.23 | 80.59 | 7.88 | 10 of 10 |
| 16,777,216 | 10.96 | 86.15 | 7.86 | 10 of 10 |

*Table 14. MonetDB experiment 1, step 4, averages of 10 rounds.*

![Figure 12. MonetDB experiment 1: time per row of MonetDB's own join and of the tuner's pick, as the tables grow. Average of 10 rounds.](figures/fig12-monetdb-join.png)

In Figure 12, MonetDB's line climbs from 41.19 to 86.15 ns per row, while the tuner's stays between 9.20 and 10.96 ns. From 1 million to 16 million rows, the tuner's join slowed down 1.19 times and MonetDB's 2.09 times. At 16,777,216 rows MonetDB's hash table is about 211 MB, far bigger than the 16 MB second cache, so most look-ups wait for memory. This is the case the radix join was made for.

This comparison is not fully fair to MonetDB, in 2 ways. MonetDB gets the memory for its hash table and its results inside the join, while the tuner's join uses memory set up before the clock starts. MonetDB also writes out every matching pair, which a database needs; the tuner's join only adds each pair to a checksum. Experiment 1 does not measure how much of MonetDB's time these 2 things take; MonetDB experiment 3 does.

<!-- toc: MonetDB experiment 2: Boncz’s 2007 radix join -->

**MonetDB experiment 2: Boncz's 2007 radix join against the tuner's join.** We copied Boncz's radix join out of the 2007 code (`radix_cluster` and `phash_join`) into plain C, on the tuner's rows. It needs no MonetDB build. Its idea is the same as the tuner's join, but the details differ:

| | Tuner's join | Boncz's join (MonetDB 2007) |
|---|---|---|
| Hash function | SplitMix64 (`mix`) | Shifts and XOR of the key (`int_HUSSLE`) |
| Cutting, one pass | Count every row, then move every row: 2 reads | Guess equal piece sizes, move rows, count only if a piece overflows |
| Hash table | One per piece; rows per bucket is a setting | One shared, cleared for each piece; its size follows a fixed rule |
| Bucket and link entries | 4 bytes | 8 bytes |
| Settings | Bits, passes, rows per bucket | Bits per pass, given by hand |

*Table 15. Two radix joins, side by side.*

1. Right answers, nothing timed: 486 of 486 settings gave the right matches and checksum, at 12 table sizes from 1 to 262,144 rows.
2. One size, 1,048,576 rows, at the tuner's bits and passes: Boncz's join took 9.64 ns per row, the tuner's 10.14. Boncz was faster in 5 of 5 repeats.
3. Three settings at 4 sizes, measured like the race:

| Rows per table | Tuner's join | Boncz at the tuner's bits | Boncz ÷ tuner | Boncz at the paper's formula | Boncz-paper ÷ tuner |
|---|---|---|---|---|---|
| 1,048,576 | 11 bits, 1 pass: 9.35 | 8.69 | 0.93 (won 10 of 10) | 7 bits, 2 passes: 12.50 | 1.34 (won 0 of 10) |
| 4,194,304 | 12 bits, 1 pass: 9.64 | 9.23 | 0.96 (won 10 of 10) | 9 bits, 2 passes: 11.31 | 1.17 (won 0 of 10) |
| 8,388,608 | 12 bits, 1 pass: 10.19 | 9.95 | 0.98 (won 8 of 10) | 10 bits, 2 passes: 11.63 | 1.14 (won 0 of 10) |
| 16,777,216 | 10 bits, 1 pass: 10.45 | 10.78 | 1.03 (won 0 of 10) | 11 bits, 2 passes: 12.34 | 1.18 (won 0 of 10) |

*Table 16. MonetDB experiment 2, step 3, in ns per row, averages of 10 rounds.*

![Figure 13. MonetDB experiment 2: time per row of the tuner's join, and of Boncz's 2007 radix join at the tuner's settings and at the paper's formula. Average of 10 rounds.](figures/fig13-boncz-join.png)

In Figure 13, Boncz's join at the tuner's bits stays within 0.66 ns per row of the tuner's join. At the paper's formula it sits 1.44 to 3.15 ns per row above it.

- At the tuner's settings, Boncz's 2007 join was faster than the tuner's join up to 8,388,608 rows, and slower at 16,777,216 rows.
- On this data his guess of equal piece sizes was always right, so each cut read its input once. The tuner's cut always reads it twice. With uneven keys his cut would have to count too.
- At the paper's formula, Boncz's join lost all 40 of 40 rounds to the tuner's pick.
- We have not tested why his join loses at 16,777,216 rows. One difference at that size: his bucket and link entries are 8 bytes, the tuner's 4.

<!-- toc: MonetDB experiment 3: a fair race -->

**MonetDB experiment 3: a fair race.** Our professor pointed out a third difference. MonetDB's `BATjoin` is general: the same function joins many data types and checks its inputs first. That work is not the join itself, and the tuner's join, written for one data type, skips it. This experiment takes all 3 differences out of the comparison. It adds 2 of our own joins that do exactly MonetDB's job, written for our one data type (4-byte whole numbers):

| Contestant | How it joins | Memory | What it gives back |
|---|---|---|---|
| MonetDB | `BATjoin`, as in experiment 1: one hash table on all of the left table, 0.875 rows per bucket | Taken inside the clock | Every matching pair, in 2 lists of 8-byte positions |
| Our simple join, MonetDB's job | One hash table on all of the left table, 1 row per bucket | Taken inside the clock | Every matching pair, in 2 lists of 8-byte positions |
| Our radix join, MonetDB's job | The tuner's join at the tuner's pick | Taken inside the clock | Every matching pair, in 2 lists of 8-byte positions |
| Tuner's join | As in experiment 1 | Set up before the clock | A checksum only |

*Table 16a. The 4 contestants of MonetDB experiment 3.*

- The same data and the same 4 sizes as experiment 1. 1 untimed warm-up of each contestant, then 10 rounds, each in a new shuffled order.
- Every answer was checked after the clock stopped: the number of matches and a checksum over every pair had to equal the tuner's.
- The program, `monetdb/exp3-fair-join/src/fair_race.c`, includes the tuner's `tune.c` and experiment 1's MonetDB connection file without changes. Experiments 1 and 2 and their results are unchanged.
- Run on 2026-12-01; it took 50 seconds. Just before it, 6 settings were timed again and compared with experiment 4's official run. The largest difference was 9%, so the laptop was quiet.

<!-- widths: 16 16 23 23 22 -->

| Rows per table | MonetDB | Our simple join, MonetDB's job | Our radix join, MonetDB's job | Tuner's join, as in experiment 1 |
|---|---|---|---|---|
| 1,048,576 | 53.37 | 20.65 | 10.05 | 9.74 |
| 4,194,304 | 79.33 | 36.16 | 10.41 | 10.11 |
| 8,388,608 | 84.97 | 37.85 | 10.82 | 11.44 |
| 16,777,216 | 87.66 | 38.21 | 11.30 | 10.90 |

*Table 16b. MonetDB experiment 3, ns per row, averages of 10 rounds.*

![Figure 13a. MonetDB experiment 3: time per row of MonetDB's join, of our simple and radix joins doing MonetDB's job, and of the tuner's join as in experiment 1. Average of 10 rounds.](figures/fig13a-fair-race.png)

Each ratio below compares 2 contestants that differ in one thing only:

| Rows per table | MonetDB ÷ our simple join: MonetDB's own cost | Our simple ÷ our radix join: what cutting gains | Our radix ÷ tuner's join: memory and writing pairs | MonetDB ÷ tuner's join: as in experiment 1 |
|---|---|---|---|---|
| 1,048,576 | 2.58 | 2.06 | 1.03 | 5.48 |
| 4,194,304 | 2.19 | 3.47 | 1.03 | 7.84 |
| 8,388,608 | 2.25 | 3.50 | 0.95 | 7.43 |
| 16,777,216 | 2.29 | 3.38 | 1.04 | 8.04 |

*Table 16c. MonetDB experiment 3, ratios of the averages in Table 16b. The last column equals the other 3 multiplied together.*

- **Taking memory inside the clock and writing every pair cost little.** Our radix join doing MonetDB's job took 0.95 to 1.04 times as long as the tuner's join, and the tuner's join won only 22 of the 40 rounds. So the 2 differences named in experiment 1 explain at most 4% of its gap.
- **MonetDB's own cost: 2.19 to 2.58 times.** On the same job, with the same method (one big hash table, nothing cut), MonetDB took 2.19 to 2.58 times as long as our simple join, and lost all 40 rounds. This is the price of MonetDB's general code. We have not split it further: this experiment does not show how much comes from handling many data types, from checking the inputs, or from MonetDB's own hash function and table layout.
- **What cutting gains, measured fairly: 2.06 to 3.50 times.** On MonetDB's job, our radix join was 2.06 times as fast as our simple join at 1,048,576 rows, and 3.38 to 3.50 times as fast from 4,194,304 to 16,777,216 rows. It won all 40 rounds. This answers the professor's question without MonetDB's own cost in the way.
- So experiment 1's gap (5.48 to 8.04 times in this run) is mostly 2 parts multiplied together: MonetDB's own cost, 2.19 to 2.58 times, and the gain from cutting, 2.06 to 3.50 times.

Two limits of this run:

- At 1,048,576 rows MonetDB's 10 rounds were spread out. 5 took 41.48 to 43.11 ns per row, close to experiment 1's 41.19 ns; the other 5 took 52.87 to 87.93 ns. We do not know what slowed those 5. With the middle value (median) of the 10 rounds, 47.99 ns, MonetDB's own cost at this size is 2.33 times instead of 2.58.
- MonetDB's averages here were 1.02 to 1.30 times those of experiment 1: for example 79.33 against 69.63 ns per row at 4,194,304 rows. One difference between the 2 runs: here, our 2 new joins take and give back up to about 540 MB of memory in every round. We have not tested whether that slows MonetDB down.

**What MonetDB tells us.** The 3 experiments separate the idea from the settings and from MonetDB's own code. Boncz's 2007 radix join, at the tuner's settings, took 0.93 to 1.03 times the tuner's time: the old code is as fast as ours. At the paper's formula, the same code took 1.14 to 1.34 times as long. MonetDB's join today cuts nothing, and took 4.48 to 7.88 times as long as the tuner's pick on this data. Experiment 3 splits that gap: MonetDB's general code made it 2.19 to 2.58 times as slow as our own join doing the same job, and not cutting made it 2.06 to 3.50 times as slow. Getting memory and writing every pair cost at most 4%. So on the M5 the radix idea still pays, and how much it pays depends on the settings. Here, timing found better settings than the paper's formulas.
