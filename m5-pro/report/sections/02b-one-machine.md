### 2.2 One machine for experiments 1 to 5, and 2 flaws we fixed

The first runs used 3 computers:

| Experiment | First run on | Rerun on |
|---|---|---|
| 1. Stride scan | AMD Ryzen 7 7840HS laptop, Linux inside Windows (WSL2) | Apple M5 |
| 2. Simple hash join | AMD Ryzen 7 7840HS laptop, Linux inside Windows (WSL2) | Apple M5 |
| 3. Radix partitioning | Apple M5 | Apple M5 |
| 4. Simple against radix join | Cloud server with 2 virtual processors (Intel Xeon) | Apple M5 |
| 5. Threads | Cloud server with 2 virtual processors (Intel Xeon) | Apple M5 |
| 6. Working-set size and chain growth | AMD Ryzen 7 7840HS laptop, Ubuntu inside Windows (WSL2) | Not rerun |

*Table 9. Where each experiment ran first.*

We copied every program into the folder `m5-pro/` and ran it there. The original programs and results stay unchanged next to it, so the two can be compared. Four things had to change for macOS:

| What | On Linux | On the M5 (macOS) | Why |
|---|---|---|---|
| Emptying the cache | The `CLFLUSH` instruction | Read a separate 512 MiB buffer | Apple's flush instruction did nothing we could measure: random reads took 2.6 ns before and after it, and 34.3 ns after reading the big buffer. |
| Keeping the program on one core | Pin it to a core | Ask for the highest priority class | macOS does not let a program pick its core. The highest class runs on the fast cores. |
| Clock | `CLOCK_MONOTONIC` | `CLOCK_UPTIME_RAW` | Counts in nanoseconds on macOS. It moves in steps of 41.7 ns. |
| Cache line size | 64 bytes | 128 bytes | Read from macOS. |

*Table 10. What changed for the Mac.*

While rerunning, we found 2 flaws in the radix join and threads programs. Both old behaviours can still be switched on, to show the difference.

| Flaw | What went wrong | Effect | Fix |
|---|---|---|---|
| 1. The radix join read the clock inside its own timing | It read the clock twice for every piece, and those reads were counted as join time. | Up to 10.4% added (100,000 rows, 14 bits: 1.525 ms against 1.382 ms). The best setting moved by 2 bits at 3 of 7 sizes, always within noise. | Time the whole loop once. Old way: `--timing per-partition`. |
| 2. The threaded join waited after every insert | Each insert asked the processor to finish all earlier memory writes first, even with 1 thread. | The 1-thread build took 526 ms instead of 78 ms. The 8-thread speedup looked like 6.51x instead of 3.89x. | One atomic swap per insert, no waiting. Old way: `--insert cas-release`. |

*Table 11. The 2 flaws, measured the same evening, old way and new way one after the other.*

We also saw that a whole run can shift. A second run of experiment 5, 15 minutes after the first, was 5% to 18% faster for both joins. The ratio between them barely moved (radix over simple at 4 threads: 2.3 and 2.35). So we compare times only inside one run, and ratios across runs.
