## 3. Design of our investigation

Every experiment is built from the same 4 parts. A C program runs the joins and writes every timing to CSV files, which are plain text tables. A Python script reads those files and makes the charts and a PDF report. A shell script runs everything in the right order. Web pages explain the results. Figure 14 shows how they connect.

![Figure 14. How the parts connect. The C programs write the raw numbers; everything after them only reads.](figures/fig14-pipeline.png)

### 3.1 Test data and answer checks

Every row is 8 bytes: a 4-byte key and a 4-byte row number. The left table has the keys 0 to N-1. The right table has the even numbers 0, 2, 4, and so on. Both tables are shuffled with a fixed seed (42), so every run gets the same rows in the same order. Every key is unique, and exactly half of the right rows have a match.

Every timed join is checked. The program counts the matches and adds up a checksum, a number made from every matching pair of row numbers. Both values are worked out ahead of time, without a join. A wrong answer stops the run.

Every program also has a test mode (`--test`) that runs small cases and compares the answer with a nested-loop join, which simply tries every pair of rows. For example, the simple join has 107 cases and radix partitioning has 238. `make check` runs the tests again under 2 checkers: one finds memory errors (AddressSanitizer), and one finds two threads touching the same memory at once (ThreadSanitizer).

### 3.2 Keeping the timing fair

- **Warm-up first.** Every setting runs once without being timed, so one-time costs are left out.
- **Many runs, medians.** In experiments 1 to 6, every setting runs 7 to 30 times. We report the median, the middle value, because one slow run cannot move it.
- **A new order every round.** Each round runs every setting once, in a newly shuffled order. A slow moment then hits all settings alike.
- **Memory set up before the clock starts.** From experiment 3 on, every buffer is created and written once before timing.
- **The same conditions.** The laptop is plugged in and kept awake (`caffeinate`), and the program asks for the highest priority class.
- **Compare inside one run.** Whole runs can shift by 5% to 18% (section 2.2), so times are compared only inside one run.

### 3.3 Experiment programs (C)

**`src/scan_benchmark.c` (experiment 1).** Reads 200,000 bytes one at a time, with a gap of 1 to 1,024 bytes between reads. It times a "flushed" scan, where the data was pushed out of the cache first, and an "immediate repeat" scan of data that was just read. On the M5 it pushes the data out by reading a 512 MiB buffer, and it checks at start-up that this works.

**`src/hash_join.c` (experiments 2 and 2b).** The simple hash join: build one hash table on the left table, then look up every row of the right table. Build-time switches pick the bucket rule (`-DQUARTER_BUCKETS`) and add the 17 sizes and the collision counts (`-DCOLLISION_STATS`). The Makefile builds 4 versions from this one file.

**`src/radix_partition.c` (experiment 3).** Cuts 16,777,216 rows into 2^B pieces in 1 to 3 passes, and times the count step and the copy step of each pass. After the warm-up it checks that every row is in the right piece and that no row is lost.

**`src/radix_join.c` (experiment 4).** Runs the simple join and the radix join on the same data, with the same hash table code. The radix join cuts both tables, then joins each pair of pieces with a small hash table. `--timing per-partition` switches back to the old timing of flaw 1.

**`src/parallel_join.c` (experiment 5).** Both joins with 1 to 8 threads. In the simple join all threads fill one shared hash table. In the radix join each thread counts its share of rows first, so all threads can copy without locks. `--insert cas-release` switches back to the old insert of flaw 2.

**Experiment 6 programs (Ryzen laptop).** Parts 1 and 2 use the top-level `src/hash_join.c`. Part 3 uses `src/distributed_hash_join.c`, which changes the input key distribution so that mean chain length increases with input size.

**`include/common.h`.** Code shared by experiments 3 to 5: the row layout, the hash function, the data maker, the clock, the hash table, and a function that sets up memory before timing.

### 3.4 Run scripts

**`scripts/run_experiments.sh`.** Builds every program, runs every test, then runs every experiment in order. It skips an experiment that already finished, so it can start again after a stop. It saves the machine's details next to each result. `QUICK=1` runs small sizes in a few minutes, to check that everything works.

**`scripts/make_reports.sh`.** Builds the 8 PDF reports in `reports/` from the CSV files in `results/`.

**`scripts/live.sh`.** The live lab: it asks for settings, runs one experiment, and shows a report in seconds (section 3.8).

### 3.5 Analysis and report scripts (Python)

**`analysis/report_lib.py`.** Shared helpers for reading results, medians, bootstrap confidence intervals, chart styles and PDF creation. Fonts are in `analysis/fonts`.

**One script per experiment.** `report_stride_scan.py`, `report_simple_hash_join.py`, `analyze_partition.py`, `analyze_radix_join.py` and `analyze_parallel.py`. They check results, write `summary.csv` and charts, and build PDFs with numbers computed from the data. `analyze_radix_join.py` also fits experiment 4's cost model.

**Experiment 6.** `analysis/analyze_hash_join.py` generates execution-time, phase-breakdown and probe-cost graphs. `analysis/distributed_hash_join_analysis.py` generates timing and collision-statistics graphs for the controlled distribution.

**`analysis/final_analysis.py`.** Report 7 compares the paper's claims with our evidence.

**`analysis/live_summary.py`.** Prints a live run's numbers next to the official run's, setting by setting.

### 3.6 The tuner and the race

**`tuner/src/tune.c`.** The whole tuner in one C file: the join, the data, the clock, the answer check and the 4 search stages. Every frozen rule of the spec is a fixed value in this file. It touches no file outside `tuner/`.

**`tuner/SPEC.md`.** The frozen rules, version 1: what is tuned, what is fixed, how the search works, and when a new version is needed.

**`tuner/tune.sh` and `tuner/report.py`.** Build, test and run the tuner, then make its PDF. `report.py` can also put 2 machines side by side, if both used the same spec version. `./tune.sh --big` runs the same search (stages A to C, same number of runs) at 67,108,864 rows only, with no held-out size. It was added after spec 1 was frozen and changes nothing in the official run; `SPEC.md` lists it under "Profiles".

**`tuner/paper-race/src/race.c`, `plan.py`, `run.sh`, `report.py`.** The race. `race.c` includes the tuner's own `tune.c` without changes, so only the settings differ. `plan.py` works out the paper's 2 formulas for every size, and writes each step of the arithmetic to `plan.txt`.

### 3.7 MonetDB programs

**`monetdb/setup.sh`.** Downloads MonetDB's code at one fixed commit and builds it inside the folder. Nothing is installed elsewhere, except 4 build tools from Homebrew.

**`monetdb/exp1-monetdb-join/`.** `monetdb_glue.h` starts MonetDB's core inside our program, with nothing on disk, and turns the tuner's rows into MonetDB columns. `step1_hello.c` to `step4_race.c` are the 4 steps. `run.sh` runs step 4 and `summarize.py` makes its table.

**`monetdb/exp3-fair-join/`.** `src/fair_race.c` runs the 4 contestants of MonetDB experiment 3. It includes the tuner's `tune.c` and experiment 1's `monetdb_glue.h` without changes, and adds our simple and radix joins that take their memory inside the clock and write every pair into 2 lists. `./bin/fair_race --test` checks those 2 joins against the tuner's answer at 8 sizes from 1 to 65,536 rows. `run.sh` builds the plan from the race's tuner picks, runs it and calls `summarize.py`, which writes the averages and the 4 ratios.

**`monetdb/exp2-boncz-radix/`.** `boncz_radix.h` is our copy of Boncz's 2007 radix join. Each function names the line of the original it comes from. `fetch-original.sh` saves the original 2007 file for comparison. `step1_check.c` to `step3_race.c` are the 3 steps, with `run.sh` and `summarize.py` as in experiment 1.

### 3.8 Live lab (`scripts/live.sh`)

Our professor asks how each setting was chosen. The live lab lets us change a setting during a meeting and show the result in seconds. It asks which experiment to run (1 to 5, or a test of the bucket count), then asks for each setting, with the default in [brackets]. It runs the same C program as the official run, builds the same PDF report, and prints the new numbers next to the official run's, with the change in percent. Each live run saves its CSV files, its report and the exact command in its own folder, `live/<experiment>/<date and time>/`, so the official `results/` and `reports/` folders never change. `scripts/live.sh 4 again` runs experiment 4 again with the settings typed last time.
