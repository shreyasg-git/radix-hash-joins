## 1. Goal of the project

A database keeps its data in tables made of rows. A database join matches the rows of two tables that share a value, known as the key. An order, for example, is matched with the customer who placed it. Joins are among the most common steps in a database and also among the slowest.

A computer keeps its data in main memory, which is large but slow. The processor (CPU) does the computing, on data it fetches from main memory.

In 1999, Boncz, Manegold and Kersten showed that the slow part of a join had changed. The main problem was now the wait for data to travel from main memory to the CPU. The processor itself was no longer the bottleneck, the step that limits the speed. Their paper is titled *Database Architecture Optimized for the New Bottleneck: Memory Access* (Very Large Data Bases conference, VLDB 1999) [1].

The CPU cache is the main focus. A cache is a small, fast memory next to the processor that keeps a copy of recently used data. The first cache (L1) is the smallest and fastest. The second cache (L2) is bigger and slower. A cache miss means the data is not in the cache, so the processor waits for main memory. On a MacBook M5 Pro, a read from a random location took 2.6 nanoseconds (ns, billionths of a second) when the data was in the cache and 34.3 ns when it had to be fetched from main memory (measured in experiment 1). A program with frequent cache misses spends most of its time waiting.

A join finds matches with a hash table. A hash is a number the program computes from a key, and the same key always gives the same number. A hash table is a row of numbered slots called buckets. Each row goes into the bucket whose number comes from its key's hash. To find a key, the program goes straight to that one bucket.

The simple join puts every row of the first table, the left table, into one hash table (the build step). For every row of the second table, the right table, it then goes to that row's bucket and finds the rows with the same key (the look-up step). On big tables the hash table is far bigger than the cache, so most look-ups wait for main memory.

The paper's answer is the radix hash join, or radix join. It first splits both tables into small parts called partitions, each small enough to fit in the cache. This step is called partitioning. It then joins partition 0 of one table with partition 0 of the other, partition 1 with partition 1, and so on. Each pair is joined like a simple join.

A computer stores numbers in binary, as rows of 0s and 1s, and each binary digit is a bit. The radix join uses the last few bits of each key's hash to choose the row's partition. Each extra bit doubles the number of partitions: 1 bit gives 2 partitions, and 10 bits give 1,024. Rows with the same key have the same hash, so they land in partitions with the same number. The number of bits is one of the join's settings.

![Figure 1. How a radix hash join works. Both tables are partitioned on the same bits, so matching rows always land in partitions with the same number.](figures/fig01-radix-join.png)

This project asks 3 questions:

1. Is the main finding of the paper still true on a 2026 laptop, an Apple M5 MacBook Pro?
2. Which settings make the radix join fastest on this laptop? The paper works them out with formulas. Can a program find them by timing the join?
3. How fast is our join compared with MonetDB, the database system built by the paper's authors?

Every join is measured in nanoseconds (ns) per row: the total time divided by the number of rows. A lower value means a faster join.
