### 2.4 MonetDB

MonetDB is a database system, a program that stores tables and answers questions about them. Two of the paper's authors, Boncz and Kersten, created it, based on the paper's ideas. We downloaded its source code (the program's text) and compiled it on the M5, that is, turned it into a program the computer can run. We then ran its join on the tuner's data. A join matches the rows of two tables that share a value, the key. The tuner is our program that tries many join settings, times each one and keeps the fastest.

**How MonetDB joins today.** SQL is the language people use to ask a database for data. We followed one join from the SQL question down to the code that matches the rows.

![Figure 11. The path a join takes through MonetDB today. The file names are those in MonetDB's code.](figures/fig11-monetdb-layers.png)

- MonetDB has no radix join today. A radix join first partitions both tables: it splits each table into small parts called partitions, small enough for the cache, the small fast memory next to the processor. It then joins them partition by partition. When both inputs are sorted, MonetDB uses a merge join, which walks down both sorted inputs together, like matching two alphabetical lists of names. If one input is sorted and a binary search would take less work, it uses a binary search. A binary search finds a key in a sorted input by checking the middle entry, then the middle of the half that must hold the key, and so on. Otherwise it uses a hash join of the simple kind (the simple join): one hash table over all of one input. A hash table is a row of numbered slots called buckets. Each row goes into the bucket given by its key's hash, a number computed from the key. MonetDB's hash table has about 8 buckets for every 7 rows (0.875 rows per bucket). At no point does MonetDB split the input into cache-sized partitions.
- A radix join did exist until 2007. Boncz wrote it as a radix module, a separate file of code (`radix.mx`). It was last compiled in September 2007. In October 2007 the build file, which lists the code to compile, switched it off. The file stayed in the code, unused, until it was deleted in March 2012.
- No part of MonetDB tunes the join by timing it. Every size that the join and its hash table use is a fixed number written into the code.

<!-- toc: MonetDB experiment 1: MonetDB’s join against the tuner’s join -->

**MonetDB experiment 1: MonetDB's own join against the tuner's join.** A small program written in C, a programming language, starts MonetDB's core (the part that holds the tables and runs the join) inside itself. It needs no server, a separate program that waits for questions, and no SQL. It makes the tuner's tables with the tuner's own code, then calls `BATjoin`, the part of MonetDB's code that does the join. There were 4 small steps:

1. First, MonetDB's join was called on 10 rows. It returned the same 5 matches and the same checksum as the tuner's nested-loop join, the simplest join, which tries every pair of rows. A checksum is one number computed from all matching pairs, used to check the answer.
2. Next, a single join was run at 1,048,576 rows. MonetDB chose a hash join and built its hash table on the same table as the tuner. Times are in ns per row: the total time divided by the number of rows. A nanosecond (ns) is one billionth of a second, and lower is faster. MonetDB took 40.70 ns per row, against the tuner's 9.95 (1 run each).
3. Then the build step (filling the hash table) was compared with the look-up step (finding the right table's rows in it). Look-ups took 68% of MonetDB's time at 1,048,576 rows and 73% at 16,777,216 rows.
4. The last step compared MonetDB with the tuner's pick, the setting the tuner found fastest, at 4 sizes. It was timed like the tuner's race: an unrecorded warm-up run, then 10 rounds, each running both joins in a new shuffled order.

| Rows per table | Tuner's pick (ns per row) | MonetDB (ns per row) | MonetDB ÷ tuner | Rounds the tuner won |
|---|---|---|---|---|
| 1,048,576 | 9.20 | 41.19 | 4.48 | 10 of 10 |
| 4,194,304 | 9.53 | 69.63 | 7.31 | 10 of 10 |
| 8,388,608 | 10.23 | 80.59 | 7.88 | 10 of 10 |
| 16,777,216 | 10.96 | 86.15 | 7.86 | 10 of 10 |

*Table 14. MonetDB experiment 1, step 4: the average of 10 rounds at each size.*

![Figure 12. MonetDB experiment 1: time per row of MonetDB's own join and of the tuner's pick, as the tables grow. Average of 10 rounds.](figures/fig12-monetdb-join.png)

In Figure 12, MonetDB's line rises from 41.19 to 86.15 ns per row, while the tuner's stays between 9.20 and 10.96 ns. From 1 million to 16 million rows, the tuner's time per row was multiplied by 1.19, and MonetDB's by 2.09. At 16,777,216 rows MonetDB's hash table takes about 211 MB of memory. That is far larger than the 16 MB second cache (L2), a small fast memory next to the processor. So most look-ups miss the cache and wait for main memory, the computer's large, slow memory. The radix join was designed for exactly this case.

The comparison is not fully fair to MonetDB, for 2 reasons. First, MonetDB reserves the memory for its hash table and its results inside the join, so the clock counts that time. The tuner's join uses memory reserved before the clock starts. Second, MonetDB writes every matching pair to its output, which a database needs. The tuner's join only adds each pair into a checksum. Experiment 1 does not measure how much of MonetDB's time these 2 costs take. MonetDB experiment 3 measures it.

<!-- toc: MonetDB experiment 2: Boncz’s 2007 radix join -->

**MonetDB experiment 2: Boncz's 2007 radix join against the tuner's join.** We copied Boncz's radix join from the 2007 code (`radix_cluster`, which partitions, and `phash_join`, which joins the partitions) into ordinary C. The copy runs on the tuner's rows and needs no MonetDB build. A radix join picks a row's partition from the last few bits (binary digits) of its key's hash. A pass is one trip through the whole table, and with 2 passes each partition is partitioned again. Rows per bucket says how full a hash table is. Boncz's join follows the same idea as the tuner's, but the details differ. The hash function turns a key into its hash. The rows in one bucket form a list, the chain. A bucket entry marks where the chain starts, and a link entry leads to the chain's next row.

| | Tuner's join | Boncz's join (MonetDB 2007) |
|---|---|---|
| Hash function | SplitMix64 (`mix`) | Shifts the key's bits and mixes them (`int_HUSSLE`) |
| Partitioning, one pass | Count every row, then move every row: 2 reads | Guess that all partitions are the same size, move the rows, count only if a partition runs out of room |
| Hash table | One per partition; rows per bucket is a setting | One for all partitions, emptied before each partition; its size follows a fixed rule |
| Size of each bucket and link entry | 4 bytes | 8 bytes |
| Settings | Bits, passes, rows per bucket | Bits for each pass, typed in by hand |

*Table 15. The two radix joins, side by side.*

1. First, without timing, we checked the answers: 486 of 486 settings gave the right matches and the right checksum, at 12 table sizes from 1 to 262,144 rows.
2. Next, at one size, 1,048,576 rows, both joins used the tuner's bits and passes. Boncz's join took 9.64 ns per row and the tuner's 10.14. Boncz's join was faster in 5 of 5 repeats.
3. Three settings were then timed at 4 sizes, in the same way as the race. The third uses the paper's formula, its rule for picking bits and passes from the cache sizes:

| Rows per table | Tuner's join | Boncz at the tuner's bits | Boncz ÷ tuner | Boncz at the paper's formula | Boncz, paper's formula ÷ tuner |
|---|---|---|---|---|---|
| 1,048,576 | 11 bits, 1 pass: 9.35 | 8.69 | 0.93 (won 10 of 10) | 7 bits, 2 passes: 12.50 | 1.34 (won 0 of 10) |
| 4,194,304 | 12 bits, 1 pass: 9.64 | 9.23 | 0.96 (won 10 of 10) | 9 bits, 2 passes: 11.31 | 1.17 (won 0 of 10) |
| 8,388,608 | 12 bits, 1 pass: 10.19 | 9.95 | 0.98 (won 8 of 10) | 10 bits, 2 passes: 11.63 | 1.14 (won 0 of 10) |
| 16,777,216 | 10 bits, 1 pass: 10.45 | 10.78 | 1.03 (won 0 of 10) | 11 bits, 2 passes: 12.34 | 1.18 (won 0 of 10) |

*Table 16. MonetDB experiment 2, step 3, in ns per row, the average of 10 rounds. "Won" counts the rounds that Boncz's join won.*

![Figure 13. MonetDB experiment 2: time per row of the tuner's join, and of Boncz's 2007 radix join with the tuner's settings and with the paper's formula. Average of 10 rounds.](figures/fig13-boncz-join.png)

In Figure 13, Boncz's join at the tuner's bits is never more than 0.66 ns per row away from the tuner's join. At the paper's formula, it is 1.44 to 3.15 ns per row slower.

- With the tuner's settings, Boncz's 2007 join was faster than the tuner's join up to 8,388,608 rows, but slower at 16,777,216 rows.
- On this data his guess that all partitions are the same size was always right, so each partitioning pass read its input once. The tuner's partitioning pass always reads its input twice. If the keys were uneven, giving partitions of different sizes, his partitioning would also have to count.
- With the paper's formula, Boncz's join lost all 40 of 40 rounds to the tuner's pick.
- We have not tested why his join loses at 16,777,216 rows. One difference at that size is the size of each entry: his bucket and link entries are 8 bytes, and the tuner's are 4.

<!-- toc: MonetDB experiment 3: a fair race -->

**MonetDB experiment 3: a fair race.** Our professor pointed out a third difference. MonetDB's `BATjoin` is general-purpose code. It joins columns of many data types (the kind of value a column holds, such as whole numbers or text), and it checks its inputs first. None of this work matches rows, and the tuner's join, written for one data type, skips it. This experiment removes all 3 differences from the comparison. It adds 2 joins of our own that do exactly MonetDB's job, written for our one data type (4-byte whole numbers). Like MonetDB, they reserve memory while the clock runs and write out every matching pair, as two 8-byte positions (row numbers) in 2 lists:

| Contestant | How it joins | Memory | What it gives back |
|---|---|---|---|
| MonetDB | `BATjoin`, as in experiment 1: one hash table on all of the left table, 0.875 rows per bucket | Reserved inside the clock | Every matching pair, in 2 lists of 8-byte positions |
| Our simple join, MonetDB's job | One hash table on all of the left table, 1 row per bucket | Reserved inside the clock | Every matching pair, in 2 lists of 8-byte positions |
| Our radix join, MonetDB's job | The tuner's join at the tuner's pick | Reserved inside the clock | Every matching pair, in 2 lists of 8-byte positions |
| Tuner's join | As in experiment 1 | Reserved before the clock starts | A checksum only |

*Table 16a. The 4 joins that raced in MonetDB experiment 3.*

- The data and the 4 sizes were the same as in experiment 1. Each join had 1 untimed warm-up run, then 10 rounds, each in a new shuffled order.
- Every answer was checked after the clock stopped. The number of matches had to equal the tuner's, and so did a checksum over every pair.
- The program, `monetdb/exp3-fair-join/src/fair_race.c`, uses the tuner's own code (`tune.c`) and experiment 1's file that links our program to MonetDB, both without changes. Experiments 1 and 2 and their results stay as they were.
- The run took place on 2026-12-01 and lasted 50 seconds. Just before it, 6 settings were timed again and compared with the official run of experiment 4. The largest difference was 9%, so the laptop was not busy with other work.

<!-- widths: 16 16 23 23 22 -->

| Rows per table | MonetDB | Our simple join, MonetDB's job | Our radix join, MonetDB's job | Tuner's join, as in experiment 1 |
|---|---|---|---|---|
| 1,048,576 | 53.37 | 20.65 | 10.05 | 9.74 |
| 4,194,304 | 79.33 | 36.16 | 10.41 | 10.11 |
| 8,388,608 | 84.97 | 37.85 | 10.82 | 11.44 |
| 16,777,216 | 87.66 | 38.21 | 11.30 | 10.90 |

*Table 16b. MonetDB experiment 3, in ns per row, the average of 10 rounds.*

![Figure 13a. MonetDB experiment 3: time per row of MonetDB's join, of our simple and radix joins doing MonetDB's job, and of the tuner's join as in experiment 1. Average of 10 rounds.](figures/fig13a-fair-race.png)

Each ratio in the next table divides the times of 2 joins that differ in one thing only:

| Rows per table | MonetDB ÷ our simple join: MonetDB's own cost | Our simple ÷ our radix join: what partitioning gains | Our radix ÷ tuner's join: memory and writing pairs | MonetDB ÷ tuner's join: as in experiment 1 |
|---|---|---|---|---|
| 1,048,576 | 2.58 | 2.06 | 1.03 | 5.48 |
| 4,194,304 | 2.19 | 3.47 | 1.03 | 7.84 |
| 8,388,608 | 2.25 | 3.50 | 0.95 | 7.43 |
| 16,777,216 | 2.29 | 3.38 | 1.04 | 8.04 |

*Table 16c. MonetDB experiment 3: each ratio divides one average in Table 16b by another. The last column equals the other 3 multiplied together.*

- **Taking memory inside the clock and writing every pair cost little.** Doing MonetDB's job, our radix join took 0.95 to 1.04 times as long as the tuner's join. The tuner's join won only 22 of the 40 rounds. So the 2 differences named in experiment 1 explain at most 4% of its gap.
- **MonetDB's own cost: 2.19 to 2.58 times.** On the same job, with the same method (one big hash table, no partitioning), MonetDB took 2.19 to 2.58 times as long as our simple join and lost all 40 rounds. This factor is the price of MonetDB's general-purpose code. We have not split it further. This experiment cannot tell how much of it comes from working with many data types and how much from checking the inputs. The share due to MonetDB's own hash function and the layout of its hash table in memory is also unknown.
- **What partitioning gains, measured fairly: 2.06 to 3.50 times.** On MonetDB's job, our radix join was 2.06 times as fast as our simple join at 1,048,576 rows. From 4,194,304 to 16,777,216 rows it was 3.38 to 3.50 times as fast, and it won all 40 rounds. This answers the professor's question with MonetDB's own cost left out of the comparison.
- So the gap in experiment 1 (5.48 to 8.04 times in this run) comes mostly from 2 factors multiplied together: MonetDB's own cost of 2.19 to 2.58 times, and the gain from partitioning of 2.06 to 3.50 times.

Two limits apply to this run:

- At 1,048,576 rows MonetDB's 10 rounds were spread far apart. Of these, 5 took 41.48 to 43.11 ns per row, close to the 41.19 ns of experiment 1. The other 5 took 52.87 to 87.93 ns. We do not know what slowed those 5. With the median of the 10 rounds (the middle value when they are sorted from fastest to slowest), 47.99 ns, MonetDB's own cost at this size is 2.33 times. With the average, it is 2.58.
- MonetDB's averages in this run were 1.02 to 1.30 times those of experiment 1, for example 79.33 against 69.63 ns per row at 4,194,304 rows. One difference between the 2 runs: here, in every round, our 2 new joins reserve and give back up to about 540 MB of memory. We have not tested whether this slows MonetDB.

**What MonetDB tells us.** The 3 experiments separate the radix idea from the settings it is given and from MonetDB's own code. At the tuner's settings, Boncz's 2007 radix join took 0.93 to 1.03 times the tuner's time, so the old code is as fast as ours. With the paper's formula, the same code took 1.14 to 1.34 times as long. MonetDB's join today does no partitioning. On this data it took 4.48 to 7.88 times as long as the tuner's pick. Experiment 3 splits that gap. MonetDB's general-purpose code made it 2.19 to 2.58 times as slow as our own join on the same job. Not partitioning the tables made it 2.06 to 3.50 times as slow. Reserving memory and writing every pair cost at most 4%. So on the M5, partitioning the tables still makes the join faster, and the gain depends on the settings. Here, timing found settings that ran faster than those from the paper's formulas.
