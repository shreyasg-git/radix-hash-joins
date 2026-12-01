## 6. Reproducibility

### 6.1 Machine details

| | Apple M5 MacBook Pro | AMD Ryzen laptop |
|---|---|---|
| Used for | Every final result except experiment 6 | First runs of experiments 1 and 2, and experiment 6 |
| Processor | Apple M5: 4 fast cores and 6 slower cores | AMD Ryzen 7 7840HS: 8 cores, 16 threads |
| Memory | 32 GB | Not recorded |
| Caches | First: 128 KiB per fast core. Second: 16 MiB, shared by the 4 fast cores | First: 32 KiB per core. Second: 1 MiB per core. Third: 16 MiB |
| Cache line, memory page | 128 bytes, 16 KiB | 64 bytes, 4 KiB |
| Operating system | macOS 26.6.2 | Linux inside Windows (WSL2), kernel 6.18.54.1 |
| Compiler | Apple LLVM 21.0.0 (clang-2100.1.1.101) | GCC 11.4.0 |

*Table 17. The 2 machines. Each results folder also has a `system.txt` with the machine's details at the time of the run.*

A separate document, the appendix (`report/radix-hash-joins-appendix.docx`), draws the M5's cores, caches and main memory, and lists every size.

### 6.2 Installation and database setup

On the Mac:

1. Install the C compiler and `make`: `xcode-select --install`.
2. Install Python 3 and the report packages: `python3 -m pip install numpy matplotlib scipy reportlab pypdf`. The live lab installs them into a local `.venv` folder if they are missing.
3. Get the code: `git clone https://github.com/shreyasg-git/radix-hash-joins.git`, then `cd radix-hash-joins/m5-pro`.
4. Build and test: `make` and `make test`. `make check` runs the tests again under the memory and thread checkers.

MonetDB (only for section 2.4):

1. Install Homebrew. `monetdb/setup.sh` installs the 4 build tools it needs (cmake, bison, pkgconf, xxhash).
2. `cd monetdb && ./setup.sh`. It downloads MonetDB at commit f17907b909 and builds it into `monetdb/install/`. Nothing is installed anywhere else.
3. No database needs to be created. Our programs start MonetDB's core inside themselves, in memory, with nothing on disk.

### 6.3 Scripts

All code is at [github.com/shreyasg-git/radix-hash-joins](https://github.com/shreyasg-git/radix-hash-joins). The M5 work is in the `m5-pro/` folder. The race and the MonetDB experiments are on the branches `m5-pro-artifacts` and `m5-pro-monetdb`, until they are merged into `main`.

<!-- widths: 15 22 50 13 -->

| What | Folder / files | Command (from `m5-pro/`) | Time on the M5 |
|---|---|---|
| Experiments 1 to 5 | `src/`, `results/` | `scripts/run_experiments.sh` | about 18 minutes |
| Experiment 4b | `src/radix_join.c`<br>`results/`<br>`04b-radix-join-small-tables/` | `make`<br>`./bin/radix_join \`<br>`results/04b-radix-join-small-tables \`<br>`--sizes 1000,2000,4000,8000,16000,\`<br>`32000,64000,100000,250000,500000,1000000 \`<br>`--bits 0,1,2,3,4,5,6,7,8,9,10,11,12,\`<br>`13,14,15,16,17,18 --passes 1,2 --repeats 15` | about 15 seconds |
| A quick check of all of them | `results-quick/` | `QUICK=1 scripts/run_experiments.sh` | a few minutes |
| Reports 1 to 7 | `analysis/`, `reports/` | `scripts/make_reports.sh` | |
| Experiment 6, parts 1 and 2 | `src/hash_join.c`<br>`analysis/`<br>`analyze_hash_join.py` | Run in Ubuntu/WSL2 from the radix-hash-joins folder.<br>`gcc -O2 -std=c11 src/hash_join.c \`<br>`-o hash_join`<br>`./hash_join results/expt6-original`<br>`python3 analysis/analyze_hash_join.py \`<br>`results/expt6-original` | |
| Experiment 6, part 3 | `src/`<br>`distributed_hash_join.c`<br>`analysis/`<br>`distributed_hash_join_analysis.py` | Run in Ubuntu/WSL2 from the radix-hash-joins folder.<br>`gcc -O2 -std=c11 \`<br>`src/distributed_hash_join.c \`<br>`-o distributed_hash_join`<br>`./distributed_hash_join \`<br>`results/expt6-controlled`<br>`python3 \`<br>`analysis/distributed_hash_join_analysis.py \`<br>`results/expt6-controlled` | |
| Live lab | `live/` | `scripts/live.sh` | 2 to 7 seconds per experiment |
| The tuner | `tuner/` | `cd tuner && ./tune.sh` | 2 minutes |
| The tuner at 67,108,864 rows | `tuner/` | `cd tuner && ./tune.sh --big` | 7.4 minutes |
| The race | `tuner/paper-race/` | `cd tuner/paper-race && ./run.sh` | about 30 seconds |
| MonetDB experiment 1 | `monetdb/exp1-monetdb-join/` | `cd monetdb/exp1-monetdb-join && ./run.sh` | about 30 seconds |
| MonetDB experiment 2 | `monetdb/exp2-boncz-radix/` | `cd monetdb/exp2-boncz-radix && ./run.sh` | about 12 seconds |
| MonetDB experiment 3 | `monetdb/exp3-fair-join/` | `cd monetdb/exp3-fair-join && ./run.sh` | about 1 minute |
| This report | `report/` | `python3 report/make_diagrams.py && python3 report/make_paper_figures.py && node report/build_docx.js` (needs the docx package for Node: `npm install docx`). Writes the report and its appendix. | |

*Table 18. What to run.*
