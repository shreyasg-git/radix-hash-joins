## Appendix A. The Apple M5, piece by piece

This appendix goes with our project report, *Radix Hash-Join*. Every number in the report, except experiment 6, comes from one laptop: a MacBook Pro (model Mac17,2) with Apple's M5 chip, 32 GB of main memory and macOS 26.6.2. The chip is the plain M5, not the M5 Pro or the M5 Max. Figure A1 shows its parts. Every size in it is what macOS reports about itself (the `sysctl` command). The same values are saved next to every result, in `results/*/system.txt`.

![Figure A1. The Apple M5: its 10 cores, the caches each core owns or shares, and the main memory they all share. Every size is what macOS reports. Lines are cache lines of 128 bytes.](figures/figA1-m5-machine.png)

**Cores.** A core is one worker inside the chip: it runs 1 program thread at a time. The M5 has 10 cores, and all 10 are real (physical) cores. No core pretends to be 2, so macOS counts 10 physical and 10 logical cores (`hw.physicalcpu` and `hw.logicalcpu`). The cores come in 2 groups:

- 4 fast cores. macOS calls them "Super" (`hw.perflevel0`).
- 6 slower cores that use less power. macOS calls them "Efficiency" (`hw.perflevel1`).

**Which cache belongs to which core.** A cache is a small, fast copy of recently used memory, kept next to the cores. The M5 has 2 levels of cache:

- **Level 1 (L1): one set per core.** Every core has 2 L1 caches of its own: one for the program's instructions (code) and one for data. No other core uses them. Our joins care about the data cache.
- **Level 2 (L2): one per group.** The 4 fast cores share one L2 of 16 MiB. The 6 slower cores share another L2 of 6 MiB. A fast core cannot keep data in the slower cores' L2, and the reverse.
- **No third level is reported.** macOS has no `hw.l3cachesize` on this machine. Apple does not publish the size of any further cache in front of main memory, and we did not measure one, so Figure A1 does not draw one.

**Page-address cache (TLB).** A program uses addresses, and the processor must translate each one to a place in the memory chips, one 16 KiB page at a time. Each core keeps its most recent translations in a small table, the TLB. macOS does not report its size, so we measured it on a fast core (`report/probes/tlb_probe.c`): a chain of reads, one per page, gets slower once it touches more pages than the TLB holds.

- The first level holds 160 pages (2.5 MiB). With more pages, each read cost 1.37 to 1.44 ns more.
- The second level holds 3,072 pages (48 MiB). With more pages, each read cost 5.38 to 5.51 ns more in total.
- We did not measure the slower cores.

**Main memory.** All 10 cores share the 32 GB of main memory (LPDDR5, made by Samsung). It is 2,048 times as big as the fast cores' L2, and much slower to reach. A read from a random place took 34.3 ns from main memory, against 2.6 ns when the data was in the cache (the report's section 1). That is about 13 times as long.

| Part | Belongs to | Size | In 128-byte lines |
|---|---|---|---|
| L1 data, fast core | 1 fast core | 128 KiB | 1,024 |
| L1 code, fast core | 1 fast core | 192 KiB | 1,536 |
| L1 data, slower core | 1 slower core | 64 KiB | 512 |
| L1 code, slower core | 1 slower core | 128 KiB | 1,024 |
| L2, fast group | the 4 fast cores | 16 MiB | 131,072 |
| L2, slower group | the 6 slower cores | 6 MiB | 49,152 |
| TLB, first level | 1 fast core (measured) | 160 pages | |
| TLB, second level | 1 fast core (measured) | 3,072 pages | |
| Main memory | all 10 cores | 32 GB | 268,435,456 |
| Cache line | the unit every level moves | 128 bytes | 1 |
| Memory page | the unit main memory is handed out in | 16 KiB | 128 |

*Table A1. The M5's memory, from the smallest part to the biggest, as macOS reports it, except the TLB, which we measured. KiB = 1,024 bytes, MiB = 1,024 KiB.*

To read these values on the M5, run `sysctl hw.perflevel0 hw.perflevel1 hw.cachelinesize hw.pagesize hw.memsize`. The `perflevel0` lines are the fast cores and the `perflevel1` lines are the slower cores. For each group, `l1dcachesize` is the L1 data cache, `l1icachesize` the L1 code cache, `l2cachesize` the L2 and `cpusperl2` the number of cores that share it.

**Cache lines.** Caches and main memory never move single bytes. They move whole cache lines of 128 bytes. One line holds 16 rows of our tables, because every row is 8 bytes: a 4-byte key and a 4-byte row number (the report's section 3.1). Experiment 1 found the line size by timing: reads got slower as the gap between them grew, up to 128 bytes, and then stayed flat (the report's Figure 3).

**Where the report uses these numbers.**

- Our timed runs ask macOS for the highest priority, which runs on the fast cores (the report's Table 10). So the cache limits in the report are the fast cores' caches: L1 data of 128 KiB (1,024 lines) and L2 of 16 MiB (131,072 lines). These are the dotted lines in the report's Figures 4, 5 and 7.
- The TLB lines in the report's Figure 4 sit where the number of pieces passes the number of pages each level holds: TLB1 at 7.3 bits (160 pages) and TLB2 at 11.6 bits (3,072 pages).
- The paper's formula for the number of bits uses the L1 data cache: 131,072 bytes (the report's section 2.3).
- With 8 threads (experiment 5), at least 4 threads ran on slower cores. Those cores have half the L1 data cache (64 KiB) and share a smaller L2 (6 MiB).
