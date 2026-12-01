### 2.3 The tuner: picking settings by timing

The radix join matches the rows of two tables that share a key. It first partitions both tables: it splits them into small parts, called partitions, that fit in the cache, the small fast memory next to the processor. Then it joins the partitions one pair at a time. It has 3 settings, and each one changes how fast it runs:

- **Bits:** these set how many partitions both tables are split into. The program computes a hash for each row, a number made from its key. Written in binary, the hash is a row of zeros and ones, and its last few binary digits (bits) choose the row's partition. With 10 bits there are 2^10 = 1,024 partitions (2 multiplied by itself 10 times).
- **Passes:** how many times the program goes through the whole table to partition it: 1, 2 or 3. With 1 pass the table is partitioned once. With 2 passes each partition is partitioned again.
- **Rows per bucket:** how full each partition's hash table is. A hash table is a row of numbered slots called buckets. 1/8 row per bucket means 8 buckets for every row, and 4 rows per bucket means 4 rows share each bucket on average.

The paper computes these settings with formulas that start from the sizes of the computer's caches. Our tuner is a program that tries settings, times each one and keeps the fastest. It never reads the cache sizes, because the caches already show up in the times. We wrote the tuner's rules in a file (`SPEC.md`) and froze them as version 1, called spec 1. The rules fix the join code, the data, how the join is timed and the steps of the search. They also say that the join runs as one thread, a single line of work. Any change to a rule makes a new version, and results from different versions are never compared.

**What the tuner makes as small as possible.** To score one setting, the tuner runs the whole radix join with it. It partitions both tables, builds a hash table for each partition of the left table (the first of the two tables), and looks up every row of the right table. It divides the time by the number of rows, which gives nanoseconds (ns, billionths of a second) per row. It runs each setting more than once and takes the median, the middle time when the runs are sorted from fastest to slowest. This time per row is the setting's score, and lower is better. Machine-learning programs, which learn settings from data, call such a score a "loss" and lower it in small steps. The tuner does not take small steps: it times each setting directly and keeps the one with the lowest score.

The search runs in 4 stages, at 3 table sizes: 1,048,576, 4,194,304 and 16,777,216 rows.

1. **Stage A, bits and passes.** The tuner tries every number of bits from 1 to 18 (1 to 16 at 1,048,576 rows), each in 1, 2 and 3 passes. It adds one setting with no partitioning at all, where one hash table holds the whole left table. All of these use 1/2 row per bucket, which means 2 buckets for every row. Every setting runs 3 times. At 16,777,216 rows this makes 52 settings in total.
2. **Stage B, how full the buckets are.** The tuner takes the 4 fastest settings of stage A and tries each with 6 levels of fullness, from 1/8 to 4 rows per bucket. This makes 24 settings, again with 3 runs each.
3. **Stage C, the final race.** The 5 fastest settings of stage B race against stage A's fastest and against no partitioning. Each gets 11 runs, and the fastest wins.
4. **The rule.** From the winners at the 3 sizes, the tuner works out a rule for choosing the settings at other sizes. The rule is then tested at 8,388,608 rows, a size kept back from the search.

Our professor asked how the search behaves at 64 million rows. So we made a second, separate run (`./tune.sh --big`). It does stages A to C with the same number of runs, but only at 67,108,864 rows (64 × 1,048,576). It ran on 2026-12-01 and took 7.4 minutes. The rule stays as it was and still comes from the 3 sizes above. Before this run, we timed 6 settings again and compared them with the official run of experiment 4. The largest difference was 8%, so no other work was slowing the laptop down.

![Figure 8. The score the tuner makes as small as possible: stage A's time per row for each number of bits, at 1/2 row per bucket. One line for each number of passes, one small chart for each table size; the last chart comes from the separate run at 67,108,864 rows. Circle: the lowest point. Dashed line: no partitioning. Dotted line: the bits that the paper's formula picks. Each point is the median of 3 runs.](figures/fig08-tuner-bits.png)

Figure 8 shows the whole curve, not only its lowest point:

- With 1 pass, the time per row falls fast as the bits go up, because the partitions become small enough to fit in the cache. At 16,777,216 rows it fell from 35.15 ns at 1 bit to 12.65 ns at 12 bits.
- Near its lowest point the curve is almost flat. At 16,777,216 rows, every number of bits from 9 to 13 scored between 12.65 and 13.65 ns. So inside that range, the exact number of bits makes little difference.
- After the flat part the curve rises again, to 16.50 ns at 18 bits.
- More passes never helped. Across the 3 sizes, the lowest point with 2 passes was 14.53 to 14.77 ns, and with 3 passes 18.02 to 18.17 ns. With 1 pass it was 11.82 to 12.65 ns.
- The paper's formula picks 7, 9 and 11 bits for the 3 sizes. These lie close to the bottom of the 1-pass curve. At 1,048,576 rows the formula's bits scored 12.45 ns against the lowest, 11.82 ns. At 4,194,304 rows they scored 12.72 against 12.20, and at 16,777,216 rows 12.94 against 12.65. So the formula's number of bits is close to the best. Its problem is the second pass it asks for (see the race below).
- The curve at 67,108,864 rows has the same shape, but it lies higher and is less smooth. With 1 pass it fell from 38.00 ns at 1 bit to its lowest, 13.89 ns, at 14 bits. Every number of bits from 10 to 17 scored between 13.89 and 16.80 ns, but the scores did not rise in step with the bits: 10 bits took 14.70 ns, 11 bits 16.80 and 12 bits 15.33. Each point is the median of only 3 runs. More passes did not help at this size either: the lowest point was 15.15 ns with 2 passes and 18.62 ns with 3.
- For 67,108,864 rows, the paper's formula picks 13 bits, close to the bottom of the 1-pass curve (14.23 ns). But the formula also asks for 3 passes (13 / 6, rounded up; the race below explains this rule), and 13 bits in 3 passes took 23.30 ns.

![Figure 9. Stage B: time per row for each number of rows per bucket. At each level of fullness, the line shows the fastest of the 4 bit settings that stage A passed on. Circle: the lowest point. Each point is the median of 3 runs. The 67,108,864-row line comes from the separate run.](figures/fig09-tuner-buckets.png)

Figure 9 covers how full the buckets are. At the 3 sizes the tuner searched, every step toward fuller buckets made the time per row longer. Going from 1/2 to 1/8 row per bucket lowered it from 11.79 to 10.05 ns at 1,048,576 rows, and from 12.05 to 10.10 ns at 4,194,304 rows. At 16,777,216 rows it fell from 12.59 to 11.07 ns. With 4 rows per bucket the time was 17.85 to 19.08 ns. The lowest point is at 1/8 row per bucket, the emptiest level that spec 1 tries.

At 67,108,864 rows, 1/8 and 1/4 row per bucket were close in stage B (13.65 and 13.44 ns). From 1/4 upward the time rose with every step, up to 21.10 ns at 4 rows per bucket. In stage C, with 11 runs, 1/8 won at 13.21 ns against 14.99 ns for 1/4, both at 13 bits.

| Rows per table | No partitioning (ns) | Best after stage A (ns) | Best after stage B (ns) | Final, stage C (ns) | Final setting | Final against no partitioning |
|---|---|---|---|---|---|---|
| 1,048,576 | 17.05 | 11.82 | 10.05 | 9.92 | 11 bits, 1 pass, 1/8 row per bucket | 1.72x as fast |
| 4,194,304 | 26.54 | 12.20 | 10.10 | 10.27 | 12 bits, 1 pass, 1/8 row per bucket | 2.58x as fast |
| 16,777,216 | 29.46 | 12.65 | 11.07 | 11.00 | 10 bits, 1 pass, 1/8 row per bucket | 2.68x as fast |
| 67,108,864 | 41.36 | 13.89 | 13.44 | 13.21 | 13 bits, 1 pass, 1/8 row per bucket | 3.13x as fast |

*Table 12. How the search lowered the time per row on the M5. The no-partitioning time and the final time come from stage C (11 runs). Stages A and B use only 3 runs, so stage C's time can come out a little higher than stage B's, as at 4,194,304 rows. The search at the first 3 sizes took 2 minutes. The last row is the separate run (`./tune.sh --big`), which took 7.4 minutes.*

**At 67,108,864 rows:**

- The fastest setting was 13 bits, 1 pass and 1/8 row per bucket. It took 13.21 ns per row, 3.13 times as fast as no partitioning (41.36 ns).
- Both joins took longer per row than at 16,777,216 rows, but the join without partitioning slowed down more. Its time rose from 29.46 to 41.36 ns (1.40 times as long), while the tuned join went from 11.00 to 13.21 ns (1.20 times as long). So the gain from partitioning grew again, from 2.68 to 3.13 times as fast.
- Near the winner, the scores were close together. In stage C, 5 other settings, with 10 to 14 bits and 1/8 to 1/2 row per bucket, scored between 13.35 and 16.74 ns. That is within the noise of the winner (the normal differences between runs of one setting), so they count as "tied".
- The runs differed from each other more than at the smaller sizes. Across its 11 runs in stage C, 10 bits at 1/8 row per bucket took between 12.28 and 35.27 ns.

- **The rule it learned:** partition in 1 pass so that each partition of the left table holds about 2,048 rows, and use 1/8 row per bucket. As a formula, bits = log2(rows / 2,048), rounded to a whole number. Here log2(x) is the number of bits B for which 2^B equals x.
- **The test at 8,388,608 rows:** the rule picked 12 bits, but 11 bits was the fastest. The rule's pick took 1.002 times as long as the fastest, which counts as a tie.
- **At 67,108,864 rows the rule picks 15 bits**, 2 more than the winner. We never timed 15 bits at 1/8 row per bucket, because stage A did not pass 15 bits on to stages B and C. In stage A, at 1/2 row per bucket, 15 bits took 15.36 ns, 1.11 times as long as the 13.89 ns for 14 bits. We have not raced the rule's pick against the winner at this size.
- **How full the buckets are mattered more than the bits.** Going from 1/2 to 1/8 row per bucket made the join 1.14 to 1.19 times as fast. Changing the bits mattered less: at 16,777,216 rows, every number of bits from 9 to 12 came within 5% of the fastest.
- **A limit:** 1/8 row per bucket is the emptiest level that spec 1 tries, so an even emptier level might be faster. Testing that needs a new version of the rules, spec version 2.

**The race: the paper's formulas against the tuner.** The paper gives 2 formulas for the settings [1]:

- Bits (page 63 of the paper): use the smallest number of bits B for which one partition of the left table, together with its hash table, fits in the first cache (L1), the smallest and fastest cache. On the M5 the first cache holds 131,072 bytes, and a row with its entry in the hash table takes 12 bytes. At 16,777,216 rows, 16,777,216 x 12 / 131,072 = 1,536, so the table must be split into at least 1,536 partitions. log2(1,536) = 10.58, which rounds up to B = 11.
- Passes (page 60 of the paper): B / 6, rounded up. The processor divides memory into blocks called pages, and keeps a short list of the pages it used recently so that it can find them fast. This list is its TLB. The paper's computer kept 64 pages on that list. While partitioning, the program sends each row to the partition its bits choose, so it writes to all the partitions in turn. With more partitions than the list holds, the processor loses time finding their pages. Since 64 = 2^6, one pass may make at most 64 partitions, which is 6 bits. For B = 11, 11 / 6 = 1.83, so 2 passes are needed.

We timed both picks with the same join code. First came 1 warm-up run, which is not recorded, so that the program and its data are loaded before timing starts. Then came 10 rounds. Each round ran every setting once, in a new order each time.

| Rows per table | Tuner's pick (ns per row) | Paper's formula (ns per row) | Paper ÷ tuner | Paper's bits in 1 pass ÷ tuner |
|---|---|---|---|---|
| 1,048,576 | 11 bits, 1 pass: 10.51 | 7 bits, 2 passes: 15.82 | 1.51 | 1.09 |
| 4,194,304 | 12 bits, 1 pass: 10.96 | 9 bits, 2 passes: 15.23 | 1.39 | 1.04 |
| 8,388,608 | 12 bits, 1 pass: 11.71 | 10 bits, 2 passes: 15.33 | 1.31 | 1.03 |
| 16,777,216 | 10 bits, 1 pass: 11.69 | 11 bits, 2 passes: 14.91 | 1.27 | 1.02 |

*Table 13. The race. Each time is the average of 10 rounds. Both picks use 1/8 row per bucket, because the paper has no rule for how full the buckets should be.*

![Figure 10. The race: time per row of the tuner's pick, of the paper's formula, and of the paper's bits in 1 partitioning pass. The join without partitioning was timed in the same rounds. Each value is the average of 10 rounds.](figures/fig10-tuner-race.png)

The tuner's pick won all 40 of 40 rounds (10 rounds at each of the 4 sizes). In Figure 10 the paper's formula is slower than the tuner's pick by 3.22 to 5.31 ns per row. Most of this gap comes from 1 rule, at most 6 bits per pass, which forces a second pass. When the tables were partitioned with the paper's bits in 1 pass instead, the paper's pick took 1.02 to 1.09 times as long as the tuner's (0.22 to 1.00 ns per row more), and the tuner still won 32 of 40 rounds. In the same rounds, the join without any partitioning took 19.89 to 23.29 ns per row.
