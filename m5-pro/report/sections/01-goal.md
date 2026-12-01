## 1. Goal of the project

A join matches the rows of two tables that share a value, called the key. For example, it matches each order with the customer who placed it. Joins are one of the most common steps in a database, and one of the slowest.

In 1999, Boncz, Manegold and Kersten showed that the slow part of a join had changed. The processor was no longer the problem. The problem was waiting for data to come from main memory. Their paper is *Database Architecture Optimized for the New Bottleneck: Memory Access* (VLDB 1999) [1].

A computer keeps a small, fast copy of recently used data next to the processor. This is the cache. On our laptop, a read from a random place took 2.6 ns when the data was in the cache, and 34.3 ns when it had to come from main memory (measured in experiment 1). A program that keeps missing the cache spends most of its time waiting.

The paper's answer is the radix hash join. It cuts both tables into small pieces first, using a few bits of each key's hash. Each piece is small enough to fit in the cache. Then it joins the pieces one pair at a time.

![Figure 1. How a radix hash join works. Both tables are cut on the same bits, so matching rows always land in pieces with the same number.](figures/fig01-radix-join.png)

Our project asks 3 questions:

1. Does the paper's main finding still hold on a 2026 laptop, an Apple M5 MacBook Pro?
2. Which settings make the radix join fastest on this laptop? Can a program find them by timing the join, instead of using the paper's formulas?
3. How does our join compare with MonetDB, the database the paper's authors built?

We measure every join in nanoseconds (ns) per row. One nanosecond is one billionth of a second. Lower is better.
