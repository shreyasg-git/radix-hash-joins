## 4. Final thoughts

### 4.1 Future work

1. **Count cache misses.** A cache miss means the data is not in the cache, the small fast memory next to the processor, so the processor waits for main memory. Neither macOS nor Linux inside Windows (WSL2) lets a program read the processor's miss counters. On plain Linux, our programs that partition tables (split them into the small parts called partitions) and run the radix join (experiments 3 and 4) already count misses in the cache and in the processor's short list of recent memory pages (its TLB). The other 4 programs would need the same code. Such counts would explain jumps now seen only in the timings. In experiment 6, for example, as the hash table and its rows grew from 32 KiB to 1 MiB (1 KiB is 1,024 bytes; 1 MiB, about a million), the time per look-up rose from 13.54 to 61.69 ns (billionths of a second), while the rows compared per look-up stayed near 4.
2. **Test the page size.** Memory is divided into blocks called pages. Linux lets a program replace 4 KiB pages with 2 MiB ones. The paper limits how many bits (binary digits) of the hash, the number computed from each key, one pass (one trip through the table) may use. The TLB size and the number of cache lines, the blocks moved between main memory and the cache, set this limit. Bigger pages need far fewer TLB entries for the same memory, so the limit could move. macOS does not offer this.
3. **Let the tuner search Boncz's settings.** The tuner is our program that times many settings and keeps the fastest. With its settings, Boncz's 2007 radix join from MonetDB, the database system built by the paper's authors, was faster than ours up to 8,388,608 rows. Those settings were found for the tuner's join alone. The next step is to run the tuner's search on his join (MonetDB experiment 2, step 4).
4. **Tuner spec version 2.** The tuner's written rules are frozen as spec 1. The best fill level it found, 1/8 row per bucket (8 buckets, the hash table's slots, for every row), was also the smallest that spec 1 tries. Version 2 would try 1/16 and below.
5. **Uneven and repeated keys.** In our tests every key, the value the join matches on, appears once, and the keys are evenly spread. With uneven keys, a partition could be far bigger than the others, and Boncz's assumption of equal partition sizes would fail more often.
6. **The paper's full cost model.** A cost model is a formula that predicts a join's time. The model in experiment 4 was built to match timings of our own join. The authors' model predicts the time from the cache sizes and the measured cost of each kind of miss, so the join does not have to be timed first.
7. **Newer ways to partition tables.** Since 1999, partitioning has been made faster by giving each partition a small write buffer, where its rows collect before being copied out. These buffers meet the same problem as the paper's extra passes, and the two could be compared.
8. **MonetDB through SQL, and its own cost.** MonetDB should also be timed through a SQL query (the language for asking a database for data), with its pipeline engine, the part that runs a query's steps, included. In MonetDB experiment 3, it took 2.19 to 2.58 times as long as our simple join (one hash table, no partitioning) on the same job. Its own cost could be split into parts: its input checks, its code for many data types, and its hash function and table layout.
9. **Pin threads, and more machines.** Experiment 5 should be repeated on Linux with each thread, one line of work in a program, pinned (fixed) to a fast core, one of the processor's workers. The tuner could also run on other machines, which `tuner/report.py` would compare.
10. **Rerun experiment 6 on the M5.** This experiment ran only on the Ryzen laptop, a different machine, so its times cannot be compared with the rest of this report.
11. **Race the rule at 67,108,864 rows.** The tuner's rule, made from its search, picks the bits from the table size. At this size it picks 15 bits, whereas the search was won by 13 bits. The setting of 15 bits at 1/8 row per bucket was never timed. A race between the 2 would test the rule at a size 4 times bigger than any it was made from.

### 4.2 Learnings

**About databases**

- When each read needed its own cache line, the same number of reads took about 20 times as long. On big tables, the slow part of a join is the wait for memory, and the computing is the smaller cost.
- At 1,000 and 2,000 rows the simple join was about twice as fast as any radix setting (experiment 4b). The two were tied at 100,000 rows. At 32,000,000 rows, the radix join was 2.45 times as fast. Partitioning saves time only once the hash table no longer fits in the cache.
- Under the paper's rule of at most 6 bits per pass, the join took 1.27 to 1.51 times as long as the tuner's pick. On today's hardware, 1 pass is enough for up to 17 bits.
- At 2,000,000 rows, a rule of 4 rows per bucket made the simple join take 2.5 times as long as with our first rule (experiment 2b). How full the hash table is changes the time.
- Rows in one bucket form a list, the chain. In experiment 6, the rows compared per look-up stayed near 4 at 32 KiB, 1 MiB and 16 MiB, while the time per look-up rose from 13.54 to 61.69 to 146.22 ns. Longer chains alone therefore do not explain the slower look-ups.
- MonetDB switched off its radix join in 2007 and now builds one big hash table. On our data, its join took 4.48 to 7.88 times as long as our radix join at the tuner's settings. When both did exactly MonetDB's job (MonetDB experiment 3), our own join without partitioning was 2.19 to 2.58 times as fast as MonetDB's. Partitioning made ours another 2.06 to 3.50 times as fast. A real database can trade a faster idea for simpler code.
- Up to 8,388,608 rows, Boncz's 2007 radix join took 0.93 to 0.98 times as long as our join. Old code can still be fast.

**About running experiments**

- Apple's flush instruction, meant to remove data from the cache, had no measurable effect (2.6 ns per read before and after), so we had to find another method. Any step that claims to "empty the cache" must be checked.
- On the M5 the clock moves in steps of 41.7 ns, so the usual way of measuring the cost of reading the clock gave 0 ns. The clock's smallest step has to be known.
- Reading the clock inside the code being timed added up to 10.4% to the radix join's measured time. The clock should never be read there.
- A slow 1-thread build step made a gain of 3.89 times from threads look like 6.51 times. Such a gain should be trusted only after the 1-thread time has been checked.
- Each test needs a warm-up run that is not recorded, then repeated rounds. The order should be shuffled in every round, and the median (the middle time) reported.
- All times in a repeated run can shift by 5% to 18%. Times should therefore be compared only within one run, and ratios across runs.
- The old behaviour should stay available behind a switch, an option set at start-up, so that results before and after a change can be shown together.
- Rules should be written down and frozen before any measurement (the tuner's `SPEC.md`). Then no one can change them after seeing a result, to make it fit.
- Every answer needs to be checked, because a fast join that gives a wrong answer is useless.
- Each MonetDB experiment was done in 3 or 4 steps, and every step was checked before the next. Work should go forward in small steps.
- We removed one untested claim from our own notes. A claim should be made only if it was tested.
