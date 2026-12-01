### 2.2 One machine for experiments 1 to 5, and 2 flaws we fixed

The first runs took place on 3 computers, each with its own processor and cache (the small fast memory next to the processor). To compare times, we reran experiments 1 to 5 on one computer, the Apple M5.

| Experiment | First run on | Rerun on |
|---|---|---|
| 1. Reads with gaps (stride scan) | AMD Ryzen 7 7840HS laptop, Linux inside Windows (WSL2) | Apple M5 |
| 2. Simple join | AMD Ryzen 7 7840HS laptop, Linux inside Windows (WSL2) | Apple M5 |
| 3. Partitioning (splitting each table into small parts, called partitions) | Apple M5 | Apple M5 |
| 4. Simple join against radix join | Cloud server with 2 virtual processors (Intel Xeon) | Apple M5 |
| 5. Threads | Cloud server with 2 virtual processors (Intel Xeon) | Apple M5 |
| 6. Data in use and chain length | AMD Ryzen 7 7840HS laptop, Ubuntu inside Windows (WSL2) | Not rerun |

*Table 9. Where each experiment ran first.*

Every program was copied into the folder `m5-pro/` and run from there. The originals and their results stay unchanged next to it, so the two sets can be compared. Four parts had to change for macOS, the Mac's operating system:

| What | On Linux | On the M5 (macOS) | Why |
|---|---|---|---|
| Emptying the cache | The `CLFLUSH` command | Read a separate 512 MiB block (a MiB is about a million bytes), pushing the old data out | Apple's command did nothing we could measure: random reads took 2.6 ns (data in the cache) before and after it, and 34.3 ns (data in main memory, the large slow memory) after the big block. |
| Keeping the program on one core (one of the processor's workers) | Tie it to one core | Ask for the highest priority level | macOS does not let a program choose its core. The highest level runs on the fast cores. |
| Clock | `CLOCK_MONOTONIC` | `CLOCK_UPTIME_RAW` | Counts in nanoseconds (ns, billionths of a second) on macOS. It moves in steps of 41.7 ns. |
| Cache line (block moved into the cache in one step) | 64 bytes | 128 bytes | macOS reports this size. |

*Table 10. What changed for the Mac.*

During the rerun we found 2 flaws. One was in the radix join, which first partitions both tables. The other was in the threads program, where threads (lines of work running at once) fill one hash table (numbered slots for rows). Both old ways can still be switched on, to show the difference.

| Flaw | What went wrong | Effect | Fix |
|---|---|---|---|
| 1. The radix join read the clock while it was being timed | It read the clock twice for every partition, and those reads were counted as join time. | Up to 10.4% added (100,000 rows, 14 bits: 1.525 against 1.382 ms, thousandths of a second). The best setting moved by 2 bits at 3 of 7 sizes, always within noise (the normal spread between runs). | Time all partitions together, once. Old way: `--timing per-partition`. |
| 2. The threaded join waited after every row it put in | Each row made the processor first finish all earlier memory writes, even with 1 thread. | With 1 thread, filling the hash table took 526 ms instead of 78 ms. 8 threads looked 6.51 times as fast as 1, not 3.89 times. | One atomic swap per row (a step no other thread can interrupt), no waiting. Old way: `--insert cas-release`. |

*Table 11. The 2 flaws, measured the same evening, old way and new way one after the other.*

A whole run can also shift. Rerun 15 minutes later, both joins in experiment 5 were 5% to 18% faster. The ratio between them hardly moved: at 4 threads the radix join was first 2.3, then 2.35 times as fast as the simple join (one hash table for the whole left table). So we compare times only within one run, and ratios across runs.
