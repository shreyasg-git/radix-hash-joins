## 6. Reproducibility

### 6.1 Machine details

A core is one of the processor's workers, and a thread is one line of work that a core runs. A cache is a small, fast memory next to the processor. A cache line is the block of data moved between main memory (the large, slow memory) and the cache in one step. The processor divides memory into blocks called memory pages. The compiler turns source code into a runnable program.

| | Apple M5 MacBook Pro | AMD Ryzen laptop |
|---|---|---|
| Used for | Every final result except experiment 6 | First runs of experiments 1 and 2, and experiment 6 |
| Processor | Apple M5: 4 fast cores and 6 slower cores | AMD Ryzen 7 7840HS: 8 cores, 16 threads |
| Main memory | 32 GB | Not recorded |
| Caches | First: 128 KiB per fast core. Second: 16 MiB, shared by the 4 fast cores | First: 32 KiB per core. Second: 1 MiB per core. Third: 16 MiB |
| Cache line, memory page | 128 bytes, 16 KiB | 64 bytes, 4 KiB |
| Operating system | macOS 26.6.2 | Linux inside Windows (WSL2), Linux version 6.18.54.1 |
| Compiler | Apple LLVM 21.0.0 (clang-2100.1.1.101) | GCC 11.4.0 |

*Table 17. The 2 computers. Each results folder also has a `system.txt` with the computer's details at the time of the run.*

A separate document, the appendix (`report/radix-hash-joins-appendix.docx`), draws the M5's cores and caches together with its main memory. Every size is listed there as well.

### 6.2 Installation and database setup

On the Mac, in the Terminal app:

1. Install the C compiler and `make`, which runs the build steps, with `xcode-select --install`.
2. Install Python 3 and the add-ons that the report scripts (short programs) need, with `python3 -m pip install numpy matplotlib scipy reportlab pypdf`. If these add-ons are missing, the live lab script installs them into a local `.venv` folder.
3. Get the code with `git clone https://github.com/shreyasg-git/radix-hash-joins.git`, then enter its folder with `cd radix-hash-joins/m5-pro`.
4. Build with `make` and test with `make test`. A further command, `make check`, repeats the tests under checkers for memory errors and for threads that use the same memory at once.

MonetDB, the database system built by two of the paper's authors, is needed only for section 2.4:

1. Install Homebrew, a tool that installs programs on a Mac. The 4 build tools that `monetdb/setup.sh` needs (cmake, bison, pkgconf, xxhash) are installed by that script.
2. Run `cd monetdb && ./setup.sh`. The script downloads MonetDB at commit f17907b909, a saved version in its history, and builds it into `monetdb/install/`. Nothing is installed anywhere else.
3. There is no database to create. Our programs start MonetDB's core, the part that stores and joins data, inside themselves. The core runs in memory, with nothing on disk.

### 6.3 Scripts

The complete code is available at [github.com/shreyasg-git/radix-hash-joins](https://github.com/shreyasg-git/radix-hash-joins), with the M5 work in the `m5-pro/` folder. Until they are added to `main`, the main line of saved versions, the race and the MonetDB experiments stay on separate lines called branches: `m5-pro-artifacts` and `m5-pro-monetdb`. The race times the paper's formulas against our tuner, which picks settings by timing.

<!-- widths: 15 22 50 13 -->

| What | Folder / files | Command (from `m5-pro/`) | Time on the M5 |
|---|---|---|
| Experiments 1 to 5 | `src/`, `results/` | `scripts/run_experiments.sh` | about 18 minutes |
| Experiment 4b | `src/radix_join.c`<br>`results/`<br>`04b-radix-join-small-tables/` | `make`<br>`./bin/radix_join \`<br>`results/04b-radix-join-small-tables \`<br>`--sizes 1000,2000,4000,8000,16000,\`<br>`32000,64000,100000,250000,500000,1000000 \`<br>`--bits 0,1,2,3,4,5,6,7,8,9,10,11,12,\`<br>`13,14,15,16,17,18 --passes 1,2 --repeats 15` | about 15 seconds |
| A quick check of all of them | `results-quick/` | `QUICK=1 scripts/run_experiments.sh` | a few minutes |
| Reports 1 to 7 | `analysis/`, `reports/` | `scripts/make_reports.sh` | |
| Experiment 6, parts 1 and 2 | `src/hash_join.c`<br>`analysis/`<br>`analyze_hash_join.py` | Run in Ubuntu Linux inside Windows (WSL2), from the radix-hash-joins folder.<br>`gcc -O2 -std=c11 src/hash_join.c \`<br>`-o hash_join`<br>`./hash_join results/expt6-original`<br>`python3 analysis/analyze_hash_join.py \`<br>`results/expt6-original` | |
| Experiment 6, part 3 | `src/`<br>`distributed_hash_join.c`<br>`analysis/`<br>`distributed_hash_join_analysis.py` | Run in Ubuntu Linux inside Windows (WSL2), from the radix-hash-joins folder.<br>`gcc -O2 -std=c11 \`<br>`src/distributed_hash_join.c \`<br>`-o distributed_hash_join`<br>`./distributed_hash_join \`<br>`results/expt6-controlled`<br>`python3 \`<br>`analysis/distributed_hash_join_analysis.py \`<br>`results/expt6-controlled` | |
| Live lab | `live/` | `scripts/live.sh` | 2 to 7 seconds per experiment |
| The tuner | `tuner/` | `cd tuner && ./tune.sh` | 2 minutes |
| The tuner at 67,108,864 rows | `tuner/` | `cd tuner && ./tune.sh --big` | 7.4 minutes |
| The race | `tuner/paper-race/` | `cd tuner/paper-race && ./run.sh` | about 30 seconds |
| MonetDB experiment 1 | `monetdb/exp1-monetdb-join/` | `cd monetdb/exp1-monetdb-join && ./run.sh` | about 30 seconds |
| MonetDB experiment 2 | `monetdb/exp2-boncz-radix/` | `cd monetdb/exp2-boncz-radix && ./run.sh` | about 12 seconds |
| MonetDB experiment 3 | `monetdb/exp3-fair-join/` | `cd monetdb/exp3-fair-join && ./run.sh` | about 1 minute |
| This report | `report/` | `python3 report/make_diagrams.py && python3 report/make_paper_figures.py && node report/build_docx.js` (needs the docx add-on for Node, which runs the last step: `npm install docx`). Writes the report and its appendix. | |

*Table 18. What to run.*
