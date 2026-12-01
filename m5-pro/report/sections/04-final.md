## 4. Final thoughts

### 4.1 Future work

1. **Count cache misses.** macOS and Linux inside Windows (WSL2) do not let a program read the processor's miss counters. On plain Linux, our radix partitioning and radix join programs (experiments 3 and 4) already record cache and address-cache (TLB) misses; the other 4 programs would need the same code. The counts would explain jumps we can only see in the timings, such as the rise in experiment 6 from 13.54 to 61.69 ns per look-up between 32 KiB and 1 MiB, while the rows compared per look-up stayed near 4.
2. **Test the page size.** Linux lets a program use 2 MiB memory pages instead of 4 KiB ones. The paper's limit on bits per pass comes from the address cache (TLB) and the number of cache lines. Bigger pages need far fewer address-cache entries for the same memory, so the limit could move. macOS does not offer this.
3. **Let the tuner search Boncz's settings.** At the tuner's settings, Boncz's 2007 join was faster up to 8,388,608 rows. The tuner's settings were found for the tuner's join, not for his. Running the tuner's search on his join is the next step (MonetDB experiment 2, step 4).
4. **Tuner spec version 2.** The tuner's best fill level, 1/8 row per bucket, was the smallest one spec 1 tries. Version 2 would try 1/16 and below.
5. **Uneven and repeated keys.** All our keys are unique and spread evenly. With uneven keys, some pieces get much bigger than others, and Boncz's guess of equal piece sizes would fail more often.
6. **The paper's full cost model.** Our model in experiment 4 was fitted to timings of our own join. The authors' model predicts the time from the cache sizes and the measured cost of each kind of miss, without timing the join first.
7. **Newer ways to cut tables.** Since 1999, cutting has been improved with small write buffers per piece. They attack the same problem as the paper's extra passes, and could be compared with it.
8. **MonetDB through SQL, and its own cost.** Time MonetDB through a SQL query, including its pipeline engine. Split MonetDB's own cost of 2.19 to 2.58 times (MonetDB experiment 3) into its parts: checking the inputs, handling many data types, and its hash function and table layout.
9. **Pin threads, and more machines.** Repeat experiment 5 on Linux with each thread pinned to a fast core. Run the tuner on other machines and compare them with `tuner/report.py`.
10. **Rerun experiment 6 on the M5.** It ran only on the Ryzen laptop, so its times cannot be compared with the rest of this report.
11. **Race the rule at 67,108,864 rows.** The tuner's rule picks 15 bits there, and the search's winner was 13 bits. 15 bits at 1/8 row per bucket was never timed, so a race of the 2 would test the rule at a size 4 times bigger than any it learned from.

### 4.2 Learnings

**About databases**

- The slow part of a join on big tables is waiting for memory, not computing. The same number of reads took about 20 times as long when each read needed its own cache line.
- Cutting the tables into pieces only pays once the hash table no longer fits in the cache. At 1,000 and 2,000 rows the simple join was about twice as fast as any radix setting (experiment 4b). At 100,000 rows it was a tie; at 32,000,000 rows the radix join was 2.45 times as fast.
- On today's hardware, 1 pass is enough for up to 17 bits. The paper's rule of at most 6 bits per pass made the join 1.27 to 1.51 times as slow.
- How full the hash table is matters. The 4-rows-per-bucket rule made the simple join 2.5 times as slow at 2,000,000 rows (experiment 2b).
- Longer chains alone do not explain why look-ups slow down. In experiment 6 the rows compared per look-up stayed near 4 at 32 KiB, 1 MiB and 16 MiB, while the time per look-up rose from 13.54 to 61.69 to 146.22 ns.
- A real database can drop a better idea for simpler code. MonetDB switched off its radix join in 2007 and now builds one big hash table. On our data its join took 4.48 to 7.88 times as long as our tuned radix join. Doing exactly MonetDB's job, our own join without cutting was 2.19 to 2.58 times as fast as MonetDB's, and cutting made ours another 2.06 to 3.50 times as fast (MonetDB experiment 3).
- Old code can still be fast. Boncz's 2007 radix join took 0.93 to 0.98 times our join's time up to 8,388,608 rows.

**About running experiments**

- Check that "empty the cache" really empties it. Apple's flush instruction did nothing we could measure (2.6 ns per read before and after), so we had to find another way.
- Know your clock. The M5's clock moves in steps of 41.7 ns, so the usual way of measuring the clock's own cost gave 0 ns.
- Never read the clock inside the thing you are timing. It added up to 10.4% to the radix join.
- Check the 1-thread time before trusting a speedup. A slow 1-thread build made a 3.89 times speedup look like 6.51 times.
- Warm up, repeat, shuffle the order each round, and report the median.
- Whole runs can shift by 5% to 18%. Compare times only inside one run, and ratios across runs.
- Keep the old behaviour behind a switch, so the before and after can be shown side by side.
- Write the rules down before measuring, and freeze them (the tuner's `SPEC.md`). Then a result cannot be bent to fit.
- Check every answer. A fast join that gives a wrong answer is useless.
- Work in small steps. Each MonetDB experiment went in 3 or 4 steps, and each step was checked before the next.
- Do not claim what you did not test. We removed one such claim from our own notes.
