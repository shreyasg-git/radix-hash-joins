### 2.3 The tuner: picking settings by timing

The radix join has 3 settings, and each one changes its speed:

- **Bits:** how many pieces both tables are cut into. 10 bits means 2^10 = 1,024 pieces.
- **Passes:** in how many rounds the tables are cut: 1, 2 or 3.
- **Rows per bucket:** how full each piece's hash table is.

The paper picks the settings with formulas built from the cache sizes. The tuner picks them by timing the join. It does not read the cache sizes at all, because the timings already show their effect. Its rules are written down and frozen in `SPEC.md` (version 1): the join code, the data, one thread, the timing rules and the search steps. If a rule changes, that is a new version, and results from different versions are never compared.

**What the tuner makes as small as possible.** For one setting, the tuner runs the whole radix join: cut both tables, build a hash table for each piece, and look up every row. It divides the time by the number of rows and takes the median over the runs. That number, the time per row, is the setting's score, and lower is better. It plays the part of a "loss". Unlike a machine-learning model, the tuner does not learn step by step: it times each setting directly and keeps the one with the lowest score.

The search has 4 stages, at 3 table sizes: 1,048,576, 4,194,304 and 16,777,216 rows.

1. **Stage A, bits and passes.** Every number of bits from 1 to 18 (1 to 16 at 1,048,576 rows), in 1, 2 and 3 passes, plus no cutting at all, with 1/2 row per bucket. 3 runs each. That is 52 settings at 16,777,216 rows.
2. **Stage B, how full the buckets are.** The 4 fastest settings of stage A, each with 6 fill levels from 1/8 to 4 rows per bucket. 3 runs each, 24 settings.
3. **Stage C, the final race.** The 5 fastest settings of stage B, plus stage A's fastest and no cutting, 11 runs each.
4. **The rule.** Learn a rule from the winners at the 3 sizes. Test it at 8,388,608 rows, a size it never saw.

Our professor asked how the search behaves at 64 million rows. A second run, `./tune.sh --big`, does stages A to C, with the same number of runs, at 67,108,864 rows (64 × 1,048,576) only. It ran on 2026-12-01 and took 7.4 minutes. It does not change the rule, which still comes from the 3 sizes above. Before it, 6 settings were timed again and compared with experiment 4's official run; the largest difference was 8%, so the laptop was quiet.

![Figure 8. The curve the tuner makes as small as possible: stage A's time per row against the number of bits, at 1/2 row per bucket. One line per number of passes, one panel per table size; the last panel comes from the separate run at 67,108,864 rows. Circle: the lowest point. Dashed line: no cutting. Dotted line: the bits the paper's formula picks. Median of 3 runs per point.](figures/fig08-tuner-bits.png)

Figure 8 shows the whole curve, not only its lowest point:

- With 1 pass, the time per row falls steeply as the bits go up, because the pieces get small enough for the cache. At 16,777,216 rows it fell from 35.15 ns at 1 bit to 12.65 ns at 12 bits.
- Around the lowest point the curve is almost flat. At 16,777,216 rows every bit count from 9 to 13 scored between 12.65 and 13.65 ns, so the exact bit count matters little there.
- Past the flat part it rises again: 16.50 ns at 18 bits.
- More passes never helped. The lowest point of 2 passes was 14.53 to 14.77 ns, and of 3 passes 18.02 to 18.17 ns, against 11.82 to 12.65 ns for 1 pass.
- The paper's formula picks 7, 9 and 11 bits. On the 1-pass curve that is close to the bottom: 12.45 ns against the lowest 11.82 ns at 1,048,576 rows, 12.72 against 12.20 at 4,194,304, and 12.94 against 12.65 at 16,777,216. The formula's bits are not the problem; its second pass is (see the race below).
- At 67,108,864 rows the curve has the same shape, but higher and bumpier. With 1 pass it fell from 38.00 ns at 1 bit to its lowest, 13.89 ns, at 14 bits. Every bit count from 10 to 17 scored between 13.89 and 16.80 ns, but not in order: 10 bits took 14.70 ns, 11 bits 16.80 and 12 bits 15.33. Each point is the median of only 3 runs. More passes did not help here either: the lowest point was 15.15 ns with 2 passes and 18.62 ns with 3.
- At 67,108,864 rows the paper's formula picks 13 bits, close to the bottom of the 1-pass curve (14.23 ns). But it asks for 3 passes (13 / 6, rounded up), and 13 bits in 3 passes took 23.30 ns.

![Figure 9. Stage B: time per row against rows per bucket. At each fill level the line takes the fastest of the 4 bit counts that stage A passed on. Circle: the lowest point. Median of 3 runs per point. The 67,108,864-row line comes from the separate run.](figures/fig09-tuner-buckets.png)

Figure 9 shows the second setting. At the 3 training sizes the time per row went up with every step to fuller buckets. Going from 1/2 to 1/8 row per bucket lowered it from 11.79 to 10.05 ns at 1,048,576 rows, from 12.05 to 10.10 ns at 4,194,304 rows, and from 12.59 to 11.07 ns at 16,777,216 rows. At 4 rows per bucket it took 17.85 to 19.08 ns. The lowest point is at 1/8, the edge of what spec 1 tries. At 67,108,864 rows, 1/8 and 1/4 were close in stage B (13.65 and 13.44 ns), and from 1/4 up the time rose with every step, to 21.10 ns at 4 rows per bucket. In stage C, with 11 runs, 1/8 won: 13.21 ns against 14.99 ns for 1/4, both at 13 bits.

| Rows per table | No cutting (ns) | Best after stage A (ns) | Best after stage B (ns) | Final, stage C (ns) | Final setting | Final against no cutting |
|---|---|---|---|---|---|---|
| 1,048,576 | 17.05 | 11.82 | 10.05 | 9.92 | 11 bits, 1 pass, 1/8 row per bucket | 1.72x as fast |
| 4,194,304 | 26.54 | 12.20 | 10.10 | 10.27 | 12 bits, 1 pass, 1/8 row per bucket | 2.58x as fast |
| 16,777,216 | 29.46 | 12.65 | 11.07 | 11.00 | 10 bits, 1 pass, 1/8 row per bucket | 2.68x as fast |
| 67,108,864 | 41.36 | 13.89 | 13.44 | 13.21 | 13 bits, 1 pass, 1/8 row per bucket | 3.13x as fast |

*Table 12. How the search lowered the time per row on the M5. No cutting and the final number come from stage C (11 runs). Stages A and B use 3 runs, so stage C's number can be a little higher than stage B's, as at 4,194,304 rows. The search at the first 3 sizes took 2 minutes. The last row is the separate run (`./tune.sh --big`), which took 7.4 minutes.*

**At 67,108,864 rows:**

- The fastest setting was 13 bits, 1 pass, 1/8 row per bucket: 13.21 ns per row, 3.13 times as fast as no cutting (41.36 ns).
- Both joins took longer per row than at 16,777,216 rows, but the join without cutting slowed down more: from 29.46 to 41.36 ns (1.40 times), against 11.00 to 13.21 ns (1.20 times) for the tuned join. So the gain from cutting grew again, from 2.68 to 3.13 times.
- The search was flat near the top. 5 other settings, from 10 to 14 bits at 1/8 to 1/2 row per bucket, scored within the noise of the winner in stage C ("tied"), between 13.35 and 16.74 ns.
- The runs were noisier than at the smaller sizes. In stage C, 10 bits at 1/8 row per bucket took between 12.28 and 35.27 ns in its 11 runs.

- **The rule it learned:** cut so that each piece of the left table holds about 2,048 rows, in 1 pass, with 1/8 row per bucket. In numbers: bits = log2(rows / 2,048), rounded.
- **The test at 8,388,608 rows:** the rule picked 12 bits, and the fastest was 11 bits. The rule's pick took 1.002 times as long, a tie.
- **At 67,108,864 rows the rule picks 15 bits**, 2 more than the winner. 15 bits at 1/8 row per bucket was not timed, because stage A did not pass 15 bits on to stages B and C. In stage A, at 1/2 row per bucket, 15 bits took 15.36 ns against 13.89 ns for 14 bits (1.11 times as long). We have not raced the rule's pick against the winner at this size.
- **How full the buckets are mattered more than the bits.** Going from 1/2 to 1/8 row per bucket made the join 1.14 to 1.19 times as fast. At 16,777,216 rows, every bit count from 9 to 12 came within 5% of the fastest.
- **A limit:** 1/8 is the smallest fill level spec 1 tries, so an even smaller one might be faster. Testing that needs spec version 2.

**The race: the paper's formulas against the tuner.** The paper gives 2 formulas [1]:

- Bits (page 63): the smallest B for which one piece of the left table, plus its hash table, fits in the first cache. On the M5 the first cache is 131,072 bytes, and a row with its hash table entry takes 12 bytes. At 16,777,216 rows: 16,777,216 x 12 / 131,072 = 1,536, and log2(1,536) = 10.58, so B = 11.
- Passes (page 60): B / 6, rounded up. The paper's computer could keep the addresses of 64 memory pages at a time, and 64 = 2^6, so one pass may cut into at most 64 pieces. At B = 11: 11 / 6 = 1.83, so 2 passes.

We timed both with the same join code, 1 warm-up run and then 10 rounds, each round in a new order.

| Rows per table | Tuner's pick (ns per row) | Paper's formula (ns per row) | Paper ÷ tuner | Paper's bits in 1 pass ÷ tuner |
|---|---|---|---|---|
| 1,048,576 | 11 bits, 1 pass: 10.51 | 7 bits, 2 passes: 15.82 | 1.51 | 1.09 |
| 4,194,304 | 12 bits, 1 pass: 10.96 | 9 bits, 2 passes: 15.23 | 1.39 | 1.04 |
| 8,388,608 | 12 bits, 1 pass: 11.71 | 10 bits, 2 passes: 15.33 | 1.31 | 1.03 |
| 16,777,216 | 10 bits, 1 pass: 11.69 | 11 bits, 2 passes: 14.91 | 1.27 | 1.02 |

*Table 13. The race, averages of 10 rounds. Both use 1/8 row per bucket, because the paper has no rule for it.*

![Figure 10. The race: time per row of the tuner's pick, the paper's formula, and the paper's bits in 1 pass. No cutting was timed in the same rounds. Average of 10 rounds.](figures/fig10-tuner-race.png)

The tuner's pick won all 40 of 40 rounds. In Figure 10 the paper's formula sits 3.22 to 5.31 ns per row above the tuner's pick. Most of that gap comes from 1 rule, at most 6 bits per pass, which forces a second pass. With the paper's bits in 1 pass, the paper's pick took 1.02 to 1.09 times as long as the tuner's (0.22 to 1.00 ns per row more), and the tuner still won 32 of 40 rounds. Not cutting at all took 19.89 to 23.29 ns per row in the same rounds.
