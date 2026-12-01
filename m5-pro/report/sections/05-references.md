## 5. References

1. P. Boncz, S. Manegold and M. L. Kersten. *Database Architecture Optimized for the New Bottleneck: Memory Access.* Proceedings of VLDB 1999, pages 54 to 65. [vldb.org/conf/1999/P5.pdf](https://www.vldb.org/conf/1999/P5.pdf)
2. MonetDB source code. [github.com/MonetDB/MonetDB](https://github.com/MonetDB/MonetDB). We used commit [f17907b909](https://github.com/MonetDB/MonetDB/commit/f17907b90959fbde85465eafd5f28ae41ea393a0) (version 56.0.0).
3. MonetDB's radix module `radix.mx`, last built at commit [33a91903a7](https://github.com/MonetDB/MonetDB/commit/33a91903a7e02567b0316e7b646074f81fdf0fd7), switched off at commit [892ef9b796](https://github.com/MonetDB/MonetDB/commit/892ef9b796a73c8e35f3e257a4b910865bb6af0f) ("Merged GDK-2 branch"), deleted at commit [0adbe4238f](https://github.com/MonetDB/MonetDB/commit/0adbe4238f1c0cdf8fc8344dcb8b5edcbf8bd9ba).
4. G. L. Steele Jr., D. Lea and C. H. Flood. *Fast Splittable Pseudorandom Number Generators.* OOPSLA 2014. The source of our hash function, mix (the SplitMix64 finalizer). [doi.org/10.1145/2660193.2660195](https://doi.org/10.1145/2660193.2660195)
5. Our code, results and reports: [github.com/shreyasg-git/radix-hash-joins](https://github.com/shreyasg-git/radix-hash-joins).
