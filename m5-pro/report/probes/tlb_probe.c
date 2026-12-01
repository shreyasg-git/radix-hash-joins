/* How many 16 KiB pages can the M5 reach quickly? A chain of dependent reads visits N
 * places in a random cycle. "spread": every place is on its own page (N pages, N lines).
 * "packed": the same N lines, but 128 per page (N/128 pages). The data in both is the same
 * number of cache lines, so the difference between them is the cost of finding the page. */
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/mman.h>
#include <time.h>
#define PAGE 16384
#define LINE 128
static uint64_t rng = 88172645463325252ull;
static uint64_t next(void) { rng ^= rng << 13; rng ^= rng >> 7; rng ^= rng << 17; return rng; }
static double chase(char *base, size_t n, int spread, size_t steps) {
    size_t *order = malloc(n * sizeof *order);
    for (size_t i = 0; i < n; i++) order[i] = i;
    for (size_t i = n - 1; i > 0; i--) { size_t j = next() % (i + 1), t = order[i]; order[i] = order[j]; order[j] = t; }
    #define ADDR(k) (spread ? base + (k) * PAGE + ((k) % (PAGE / LINE)) * LINE : base + (k) * LINE)
    for (size_t i = 0; i < n; i++) *(char **)ADDR(order[i]) = ADDR(order[(i + 1) % n]);
    char *p = ADDR(order[0]);
    for (size_t i = 0; i < n * 4; i++) p = *(char **)p; /* warm up */
    uint64_t t0 = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
    for (size_t i = 0; i < steps; i++) p = *(char **)p;
    uint64_t t1 = clock_gettime_nsec_np(CLOCK_UPTIME_RAW);
    free(order);
    if (!p) puts("");
    return (double)(t1 - t0) / steps;
}
int main(void) {
    pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0); /* prefer the fast cores */
    size_t max = 65536;
    char *base = mmap(NULL, max * PAGE, PROT_READ | PROT_WRITE, MAP_PRIVATE | MAP_ANON, -1, 0);
    size_t ns[] = {16, 32, 64, 96, 128, 160, 192, 256, 320, 384, 512, 768, 1024, 1536, 2048, 2560, 3072, 3584,
                   4096, 5120, 6144, 7168, 8192, 10240, 12288, 16384, 24576, 32768, 49152, 65536};
    printf("pages_or_lines,spread_ns,packed_ns,difference_ns\n");
    for (size_t k = 0; k < sizeof ns / sizeof *ns; k++) {
        double s = 1e9, q = 1e9;
        for (int r = 0; r < 5; r++) {
            double a = chase(base, ns[k], 1, 4000000), b = chase(base, ns[k], 0, 4000000);
            if (a < s) s = a; if (b < q) q = b;
        }
        printf("%zu,%.2f,%.2f,%.2f\n", ns[k], s, q, s - q);
        fflush(stdout);
    }
}
