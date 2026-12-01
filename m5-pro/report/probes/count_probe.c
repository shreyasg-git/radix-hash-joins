/* Why is cutting on 1 bit slower than on 0 or 2 bits? The counting sweep adds 1 to the
 * counter of each row's piece. This times that loop with different patterns of piece numbers. */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#define N (16u << 20)
static uint64_t rng = 88172645463325252ull;
static uint64_t next(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }
__attribute__((noinline)) static void count(const uint32_t *piece, size_t *counter) {
    for (size_t i = 0; i < N; i++) ++counter[piece[i]];
}
int main(void) {
    pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0);
    uint32_t *piece = malloc(N * sizeof *piece);
    size_t *counter = calloc(1 << 20, sizeof *counter);
    struct { const char *name; int kind, bits; } tests[] = {
        {"0 bits: always the same counter", 0, 0}, {"1 bit, random", 1, 1}, {"1 bit, alternating 0,1,0,1", 2, 1},
        {"1 bit, in runs of 8", 3, 1}, {"2 bits, random", 1, 2}, {"3 bits, random", 1, 3}, {"4 bits, random", 1, 4},
        {"6 bits, random", 1, 6}, {"9 bits, random", 1, 9}};
    for (size_t t = 0; t < sizeof tests / sizeof *tests; t++) {
        for (size_t i = 0; i < N; i++)
            piece[i] = tests[t].kind == 0 ? 0 : tests[t].kind == 1 ? (uint32_t)(next() & ((1u << tests[t].bits) - 1))
                     : tests[t].kind == 2 ? (uint32_t)(i & 1) : (uint32_t)((i / 8) & 1);
        double best = 1e9;
        for (int r = 0; r < 7; r++) {
            uint64_t t0 = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
            count(piece, counter);
            uint64_t t1 = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
            if ((t1 - t0) / (double)N < best) best = (t1 - t0) / (double)N;
        }
        printf("%-34s %.2f ns per row\n", tests[t].name, best);
    }
    return counter[0] == 12345;
}
