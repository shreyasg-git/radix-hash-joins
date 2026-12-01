## 3. Design of our investigation

Each experiment is built from the same 4 parts. A program in the C language runs the joins, which match the rows of two tables that share a value. It writes every timing to CSV files, which are plain text tables. A Python script, a short program, reads those files, draws the charts and makes a PDF report. A shell script, a list of commands, runs everything in the right order. Web pages explain the results. Figure 14 shows how the parts connect.

![Figure 14. How the parts connect. The C programs write the measured numbers. Every part after them only reads them.](figures/fig14-pipeline.png)

### 3.1 Test data and answer checks

A row takes 8 bytes: a 4-byte key, the value the join matches on, and a 4-byte row number. With N rows per table, the left table holds the keys 0 to N-1. The right table holds the even numbers 0, 2, 4, and so on. Both tables are shuffled, starting from a fixed number called the seed (42), so every run receives the same rows in the same order. Keys are unique, and exactly half of the right rows have a match.

Each timed join is checked. The program counts the matches and adds up a checksum, one number built from every matching pair of row numbers. Both values are worked out in advance, without a join, and a wrong answer stops the run.

Every program also has a test mode (`--test`). It runs small cases and compares the answer with that of a nested-loop join, which tries every pair of rows. For example, the simple join has 107 cases, and the program that partitions tables has 238 (partitions are the small parts that the radix join splits each table into). The simple join puts the whole left table into one hash table, a row of numbered slots called buckets. The command `make check` repeats the tests under 2 checkers. AddressSanitizer finds memory errors. ThreadSanitizer finds two threads, lines of work inside one program, that use the same memory at once.

### 3.2 Keeping the timing fair

- **Warm-up first.** Each setting is run once without timing, so that one-time work, such as loading the program and its data, is left out.
- **Many runs, medians.** In experiments 1 to 6, every setting runs 7 to 30 times. We report the median, the middle time when the runs are sorted, since one slow run cannot move it.
- **A new order every round.** In each round every setting runs once, in a newly shuffled order. A slow moment thus affects all settings alike.
- **Memory set up before the clock starts.** From experiment 3 onward, every block of memory is created and written once before timing begins. The clock then skips the work of getting new memory.
- **The same conditions.** The laptop stays connected to power, and the macOS command `caffeinate` keeps it awake. The program also asks for the highest priority class, which macOS runs on the fast cores (the processor's fastest workers).
- **Compare inside one run.** Because whole runs can shift by 5% to 18% (section 2.2), times are compared only within a single run.

### 3.3 Experiment programs (C)

**`src/scan_benchmark.c` (experiment 1).** It reads 200,000 bytes one at a time, with a gap of 1 to 1,024 bytes between reads. Two scans are timed. The "flushed" scan reads data first removed from the cache, the small fast memory next to the processor. The "immediate repeat" scan reads data that was just read. On the M5 the data is removed by reading a separate 512 MiB block, and at start-up the program checks that this works.

**`src/hash_join.c` (experiments 2 and 2b).** The simple hash join builds one hash table on the left table, then looks up every right row in it. Switches set when the code is compiled into a runnable program choose the bucket rule, the number of buckets per row (`-DQUARTER_BUCKETS`). They also add the 17 sizes and the counts of collisions, two different keys in one bucket (`-DCOLLISION_STATS`). The Makefile, the file of build steps, builds 4 versions from this single file.

**`src/radix_partition.c` (experiment 3).** It splits 16,777,216 rows into 2^B partitions (2 multiplied by itself B times) in 1 to 3 passes. A row's partition comes from the last B binary digits (bits) of its hash, a number computed from its key. Within each pass, one trip through the table, the program times the count step, which counts the rows per partition, and the copy step. After the warm-up, the program checks that every row is in the right partition and that no row has been lost.

**`src/radix_join.c` (experiment 4).** The simple join and the radix join run here on the same data, with the same hash table code. The radix join first partitions both tables, so that each partition fits in the cache. Then it joins each pair of partitions with a small hash table. The option `--timing per-partition` restores the old timing of flaw 1, which counted clock reads as join time.

**`src/parallel_join.c` (experiment 5).** Both joins run with 1 to 8 threads. In the simple join, all threads fill one shared hash table. Each thread of the radix join first counts its share of the rows. The counts tell every thread where its rows go, so all threads can copy without locks, which would make them wait for each other. With `--insert cas-release`, the program returns to the old insert of flaw 2, which waited after every insert.

**Experiment 6 programs (Ryzen laptop).** Parts 1 and 2 use the `src/hash_join.c` in the project's top folder. Part 3 uses `src/distributed_hash_join.c`, which spreads the input keys so that the average chain, the list of rows in one bucket, grows with the input size.

**`include/common.h`.** This file holds the code shared by experiments 3 to 5. It contains the row layout, the hash function, the code that makes the test data, and the clock. The hash table is defined here too, along with a function that prepares memory before timing.

### 3.4 Run scripts

**`scripts/run_experiments.sh`.** It compiles every program and runs every test, then runs every experiment in order. An experiment that has already finished is skipped, so the script can resume after a stop. The machine's details are saved next to each result. With `QUICK=1` it runs small sizes in a few minutes, to check that everything works.

**`scripts/make_reports.sh`.** It builds the 8 PDF reports in `reports/` from the CSV files in `results/`.

**`scripts/live.sh`.** The live lab asks for settings and runs one experiment, then shows a report within seconds (section 3.8).

### 3.5 Analysis and report scripts (Python)

**`analysis/report_lib.py`.** Shared helpers read results and compute medians and bootstrap confidence intervals. Such an interval shows how far a result could move by chance. The helpers find it by redrawing the runs at random, over and over. The same file sets the chart styles and makes the PDF files, and the fonts are in `analysis/fonts`.

**One script per experiment.** The scripts are `report_stride_scan.py`, `report_simple_hash_join.py`, `analyze_partition.py`, `analyze_radix_join.py` and `analyze_parallel.py`. Each one checks the results and writes `summary.csv` and the charts. Its PDF contains numbers computed from the data. `analyze_radix_join.py` also fits the cost model of experiment 4, a simple formula for the join's time, to the measured times.

**Experiment 6.** `analysis/analyze_hash_join.py` draws charts of the total time and of its split into the build step (filling the hash table) and the look-up step. It also plots the look-up time per right row. For the keys spread so that chains grow, `analysis/distributed_hash_join_analysis.py` draws charts of the times and of the collision counts.

**`analysis/final_analysis.py`.** It builds report 7, which compares the paper's claims with our evidence.

**`analysis/live_summary.py`.** For every setting, it prints the numbers of a live run beside those of the official run.

### 3.6 The tuner and the race

**`tuner/src/tune.c`.** This one C file is the whole tuner, our program that tries many settings, times each one, and keeps the fastest. It holds the join, the data, the clock, the answer check and the 4 search stages. Every frozen rule of the spec, the tuner's written rules, appears as a fixed value in the file, and the tuner uses no file outside `tuner/`.

**`tuner/SPEC.md`.** Version 1 of the frozen rules. It states what is tuned and what is fixed, how the search works, and when a new version is needed.

**`tuner/tune.sh` and `tuner/report.py`.** Together they compile, test and run the tuner, then make its PDF. If 2 machines used the same version of the rules, `report.py` can place them side by side. `./tune.sh --big` runs the same search (stages A to C, same number of runs) at 67,108,864 rows only, with no size kept back to test the rule. This profile, a named set of sizes and run counts, was added after spec 1 was frozen and changes nothing in the official run. `SPEC.md` lists it under "Profiles".

**`tuner/paper-race/src/race.c`, `plan.py`, `run.sh`, `report.py`.** These files form the race, which times the paper's formulas against the tuner's picks. `race.c` uses the tuner's own `tune.c` without changes, so only the settings differ. `plan.py` works out the paper's 2 formulas for every size and writes each step of the arithmetic to `plan.txt`.

### 3.7 MonetDB programs

**`monetdb/setup.sh`.** MonetDB is the database system built by two of the paper's authors. This script downloads its code at one fixed commit, a saved version in its history, and builds it inside the folder. Apart from 4 build tools from Homebrew, a tool that installs programs on a Mac, nothing is installed elsewhere.

**`monetdb/exp1-monetdb-join/`.** The file `monetdb_glue.h` starts MonetDB's core, the part that stores and joins data, inside our program, with nothing on disk. It also turns the tuner's rows into MonetDB columns, since MonetDB stores each column on its own. The 4 steps are `step1_hello.c` to `step4_race.c`. Step 4 is run by `run.sh`, and `summarize.py` makes its table.

**`monetdb/exp3-fair-join/`.** The 4 joins that compete in MonetDB experiment 3 are run by `src/fair_race.c`. It uses the tuner's `tune.c` and experiment 1's `monetdb_glue.h` without changes. To these it adds our simple and radix joins, which ask for their memory while the clock runs and write every pair into 2 lists. Its test mode, `./bin/fair_race --test`, checks those 2 joins against the tuner's answer at 8 sizes from 1 to 65,536 rows. The script `run.sh` builds the plan, the list of runs, from the tuner's picks in the race. The same script runs it and then calls `summarize.py`, which writes the averages and the 4 ratios.

**`monetdb/exp2-boncz-radix/`.** Our copy of Boncz's 2007 radix join is `boncz_radix.h`. Each function in it names the line of the original it comes from. For comparison, `fetch-original.sh` saves the original 2007 file. The 3 steps are `step1_check.c` to `step3_race.c`, and `run.sh` and `summarize.py` do the same jobs as in experiment 1.

### 3.8 Live lab (`scripts/live.sh`)

Our professor asks how each setting was chosen. The live lab lets us change a setting during a meeting and show the result in seconds. It first asks which experiment to run (1 to 5, or a test of the bucket count). It then asks for each setting in turn, with the value used when nothing is typed in [brackets]. It runs the same C program as the official run and builds the same PDF report. The new numbers are printed next to the official run's, with the change in percent.

Each live run saves its CSV files and its report in its own folder, `live/<experiment>/<date and time>/`, together with the exact command, so the official `results/` and `reports/` folders never change. `scripts/live.sh 4 again` repeats experiment 4 with the settings typed last time.
