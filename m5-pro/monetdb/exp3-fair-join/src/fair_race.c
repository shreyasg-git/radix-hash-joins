/* Experiment 3: a fair race. MonetDB's join against our joins doing the same job.
 *
 * Experiment 1 raced MonetDB's whole BATjoin against the tuner's join, but the
 * two did not do the same work: MonetDB gets the memory for its hash table and
 * its answer inside the join and writes every matching pair into two lists;
 * the tuner's join uses memory set up before the clock starts and only adds
 * each pair to a checksum. Here every contestant except "tuner" does
 * MonetDB's job:
 *
 *   monetdb       MonetDB's whole BATjoin on new columns, as in experiment 1.
 *                 Writes the matching pairs into two lists of 8-byte positions.
 *   simple-pairs  Our simple hash join doing the same job the same way: one
 *                 hash table on all of R (rows_per_bucket from the plan; 1 is
 *                 close to MonetDB's 7/8), every piece of memory taken inside
 *                 the clock, every pair written into two lists of 8-byte numbers.
 *   radix-pairs   Our radix join at the plan's setting, doing the same job:
 *                 memory taken inside the clock, every pair written out.
 *   tuner         The tuner's join exactly as in experiment 1 (checksum only,
 *                 memory set up before the clock), to connect to old results.
 *
 * Nobody makes a checksum inside the clock (except "tuner", whose join does
 * it as part of the join). Every answer is checked after the clock stops:
 * the number of pairs and a checksum over them must equal the tuner's answer.
 * Memory taken inside the clock is given back after the clock stops, as
 * MonetDB's answer lists are.
 *
 * Measured like the race: per size, every setting gets 1 untimed warm-up,
 * then ROUNDS rounds, each running every setting once in a newly shuffled
 * order. A wrong answer stops the run.
 *
 *   ./bin/fair_race PLAN_CSV OUT_DIR ROUNDS
 *   ./bin/fair_race --test        checks the two pair-writing joins on small sizes
 *   ./bin/fair_race --machine-tag
 *
 * PLAN_CSV lines: rows_per_input,label,bits,passes,rows_per_bucket. */
#include "monetdb_config.h"
#include "gdk.h"

#define main tuner_main
#include "../../../tuner/src/tune.c"
#undef main

#include "../../exp1-monetdb-join/src/monetdb_glue.h"

#define MAX_PLAN 64

enum { MONETDB, SIMPLE_PAIRS, RADIX_PAIRS, TUNER };
static const char *const LABELS[] = {"monetdb", "simple-pairs", "radix-pairs", "tuner"};

typedef struct {
    size_t n;
    int kind;
    Knobs k;
    double sum;
} Entry;

/* ---------- the pair-writing joins ---------------------------------------- */

/* The answer as MonetDB gives it: position lists, 8 bytes per entry (MonetDB's oid). */
typedef struct {
    uint64_t *s_row, *r_row;
    size_t count;
} Pairs;

/* Memory taken inside the clock, given back after it stops. */
typedef struct {
    void *p[16];
    int n;
} Allocs;

static void *grab(Allocs *a, size_t bytes) {
    if (a->n == 16) die("too many allocations");
    void *p = malloc(bytes ? bytes : 1);
    if (!p) die("out of memory");
    return a->p[a->n++] = p;
}

static void give_back(Allocs *a) {
    for (int i = 0; i < a->n; ++i) free(a->p[i]);
    a->n = 0;
}

/* The tuner's build_probe (../../../tuner/src/tune.c), writing each matching pair
 * into the two lists instead of adding it to a checksum. */
static inline void build_probe_pairs(const Rec *r, size_t rn, const Rec *s, size_t sn, unsigned shift, double load,
                                     uint32_t *buckets, uint32_t *next, Pairs *out) {
    const size_t nb = buckets_for(rn, load), mask = nb - 1;
    for (size_t i = 0; i < nb; ++i) buckets[i] = EMPTY;
    for (size_t i = 0; i < rn; ++i) {
        size_t b = (mix(r[i].key) >> shift) & mask;
        next[i] = buckets[b];
        buckets[b] = (uint32_t)i;
    }
    uint64_t *so = out->s_row, *ro = out->r_row;
    size_t c = out->count;
    for (size_t i = 0; i < sn; ++i) {
        uint32_t key = s[i].key;
        for (uint32_t x = buckets[(mix(key) >> shift) & mask]; x != EMPTY; x = next[x]) {
            if (r[x].key == key) {
                so[c] = s[i].row;
                ro[c] = r[x].row;
                ++c;
            }
        }
    }
    out->count = c;
}

/* The whole join, MonetDB's job: every buffer is taken here. Keys are unique in
 * R, so S has at most one match per row and n entries per list are enough. */
static Pairs pairs_join(const Rec *rin, const Rec *sin, size_t n, Knobs k, Allocs *a) {
    Pairs out = {grab(a, n * sizeof(uint64_t)), grab(a, n * sizeof(uint64_t)), 0};
    if (k.bits == 0) {
        uint32_t *buckets = grab(a, buckets_for(n, k.load) * sizeof(uint32_t));
        uint32_t *next = grab(a, n * sizeof(uint32_t));
        build_probe_pairs(rin, n, sin, n, 0, k.load, buckets, next, &out);
        return out;
    }
    const size_t parts = (size_t)1 << k.bits;
    Rec *ra = grab(a, n * sizeof(Rec)), *rb = k.passes > 1 ? grab(a, n * sizeof(Rec)) : NULL;
    Rec *sa = grab(a, n * sizeof(Rec)), *sb = k.passes > 1 ? grab(a, n * sizeof(Rec)) : NULL;
    size_t *bound[4];
    for (int i = 0; i < 4; ++i) bound[i] = grab(a, (parts + 1) * sizeof(size_t));
    const size_t *rbd, *sbd;
    const Rec *r = partition(rin, n, k.bits, k.passes, ra, rb, bound[0], bound[1], &rbd);
    const Rec *s = partition(sin, n, k.bits, k.passes, sa, sb, bound[2], bound[3], &sbd);
    size_t biggest = 0;
    for (size_t p = 0; p < parts; ++p)
        if (rbd[p + 1] - rbd[p] > biggest) biggest = rbd[p + 1] - rbd[p];
    uint32_t *buckets = grab(a, buckets_for(biggest, k.load) * sizeof(uint32_t));
    uint32_t *next = grab(a, (biggest ? biggest : 1) * sizeof(uint32_t));
    for (size_t p = 0; p < parts; ++p)
        build_probe_pairs(r + rbd[p], rbd[p + 1] - rbd[p], s + sbd[p], sbd[p + 1] - sbd[p], k.bits, k.load, buckets,
                          next, &out);
    return out;
}

static Result pairs_result(const Pairs *p) {
    Result res = {p->count, 0};
    for (size_t i = 0; i < p->count; ++i) res.checksum += pair_hash((uint32_t)p->r_row[i], (uint32_t)p->s_row[i]);
    return res;
}

static void check(const Result got, const Work *w, const char *who, Knobs k) {
    if (got.matches != w->expected.matches || got.checksum != w->expected.checksum) {
        fprintf(stderr, "fair_race: wrong answer from %s at %zu rows (%u bits, %u passes, %g rows per bucket)\n", who,
                w->n, k.bits, k.passes, k.load);
        exit(EXIT_FAILURE);
    }
}

static double pairs_measure(Work *w, Knobs k) {
    Allocs a = {{0}, 0};
    const uint64_t t0 = now_ns();
    const Pairs p = pairs_join(w->r, w->s, w->n, k, &a);
    const uint64_t t1 = now_ns();
    check(pairs_result(&p), w, "a pair-writing join", k);
    give_back(&a);
    return (double)(t1 - t0) / (double)w->n;
}

/* MonetDB's whole BATjoin on new columns. Only the join is timed; the answer
 * is checked afterwards from its two position lists. */
static double monetdb_measure(Work *w, char *method, size_t len) {
    BAT *rk = key_column(w->r, w->n), *sk = key_column(w->s, w->n), *out_s = NULL, *out_r = NULL;
    if (rk == NULL || sk == NULL) die("cannot make MonetDB columns");
    MT_thread_setalgorithm(NULL, NULL);
    const uint64_t t0 = now_ns();
    if (BATjoin(&out_s, &out_r, sk, rk, NULL, NULL, false, BUN_NONE) != GDK_SUCCEED) die("BATjoin failed");
    const uint64_t t1 = now_ns();
    snprintf(method, len, "%s", MT_thread_getalgorithm() ? MT_thread_getalgorithm() : "?");
    const Knobs none = {0, 0, 0};
    check(checksum_of(out_s, out_r, w->r, w->s), w, "MonetDB", none);
    BBPreclaim(out_s);
    BBPreclaim(out_r);
    BBPreclaim(rk);
    BBPreclaim(sk);
    return (double)(t1 - t0) / (double)w->n;
}

/* ---------- test ------------------------------------------------------------ */

/* The two pair-writing joins must give the tuner's answer at every size and
 * setting tried, including sizes where pieces are empty or uneven. */
static void self_test_pairs(void) {
    const size_t sizes[] = {1, 2, 3, 7, 64, 1000, 4097, 65536};
    int cases = 0;
    for (size_t i = 0; i < sizeof sizes / sizeof sizes[0]; ++i) {
        const size_t n = sizes[i];
        Work w = work_new(n);
        generate(w.r, w.s, n, SEED);
        w.expected = expected_result(n);
        for (unsigned bits = 0; bits <= max_bits_for(n) + 2 && bits <= 12; ++bits)
            for (unsigned passes = bits ? 1 : 0; passes <= (bits ? (bits < 3 ? bits : 3) : 0); ++passes)
                for (size_t l = 0; l < sizeof LOADS / sizeof LOADS[0]; ++l) {
                    const Knobs k = {bits, passes, LOADS[l]};
                    Allocs a = {{0}, 0};
                    const Pairs p = pairs_join(w.r, w.s, n, k, &a);
                    check(pairs_result(&p), &w, "the test", k);
                    give_back(&a);
                    ++cases;
                }
        work_free(&w);
    }
    printf("fair_race --test: %d cases, every answer right\n", cases);
}

/* ---------- the race -------------------------------------------------------- */

static int read_plan(const char *path, Entry *e) {
    FILE *f = fopen(path, "r");
    if (!f) die("cannot read the plan");
    char line[256], label[32];
    int count = 0;
    if (!fgets(line, sizeof line, f)) die("the plan is empty");
    while (fgets(line, sizeof line, f)) {
        if (count == MAX_PLAN) die("too many settings in the plan");
        Entry x;
        memset(&x, 0, sizeof x);
        unsigned long long n;
        if (sscanf(line, "%llu,%31[^,],%u,%u,%lf", &n, label, &x.k.bits, &x.k.passes, &x.k.load) != 5)
            die("a plan line does not have 5 fields");
        x.n = (size_t)n;
        x.kind = -1;
        for (int i = 0; i < 4; ++i)
            if (!strcmp(label, LABELS[i])) x.kind = i;
        if (x.kind < 0) die("a plan label is not monetdb, simple-pairs, radix-pairs or tuner");
        if (x.kind != MONETDB && (x.k.bits > max_bits_for(x.n) || x.k.passes > x.k.bits || (x.k.bits && !x.k.passes) ||
                                  x.k.load < LOADS[0] - 1e-12))
            die("a plan setting is outside what the tuner's join supports");
        if (x.kind == SIMPLE_PAIRS && x.k.bits) die("simple-pairs must have 0 bits");
        e[count++] = x;
    }
    fclose(f);
    if (!count) die("the plan has no settings");
    return count;
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "--machine-tag")) {
        char tag[64];
        machine_tag(tag, sizeof tag);
        printf("%s\n", tag);
        return 0;
    }
    if (argc == 2 && !strcmp(argv[1], "--test")) {
        self_test_pairs();
        return 0;
    }
    if (argc != 4) {
        fprintf(stderr, "usage: %s PLAN_CSV OUT_DIR ROUNDS | --test | --machine-tag\n", argv[0]);
        return 2;
    }
    const int rounds = atoi(argv[3]);
    if (rounds < 1 || rounds > 100) die("ROUNDS must be 1 to 100");
    static Entry plan[MAX_PLAN];
    const int np = read_plan(argv[1], plan);
    const char *dir = argv[2];
    if (mkdir(dir, 0755) && errno != EEXIST) die("cannot create the output folder");

    char cpu[256], prio[128], a1[96], method[160] = "", seconds[512] = "";
    cpu_name(cpu, sizeof cpu);
    set_priority(prio, sizeof prio);
    struct utsname u;
    uname(&u);
    if (start_monetdb() != 0) return EXIT_FAILURE;
    printf("A fair race: MonetDB's join against our joins doing the same job, on %s (%s %s)\n", cpu, u.sysname,
           u.release);
    printf("Thread: %s. Every setting: 1 untimed warm-up, then %d rounds in shuffled order.\n", prio, rounds);

    FILE *trials = open_csv(dir, "trials.csv",
                            "rows_per_input,label,bits,passes,rows_per_bucket,round,position,ns_per_row,method");
    const uint64_t t_start = now_ns();
    uint64_t state = SEED;
    for (int i = 0; i < np;) {
        const size_t n = plan[i].n;
        int j = i;
        while (j < np && plan[j].n == n) ++j;
        const int m = j - i;
        const uint64_t t0 = now_ns();
        Work w = work_new(n);
        generate(w.r, w.s, n, SEED);
        w.expected = expected_result(n);
        printf("\n== %zu rows per input: %d settings x %d rounds\n", n, m, rounds);
        for (int k = i; k < j; ++k) { /* warm-up, not recorded */
            if (plan[k].kind == MONETDB) monetdb_measure(&w, method, sizeof method);
            else if (plan[k].kind == TUNER) measure(&w, plan[k].k);
            else pairs_measure(&w, plan[k].k);
        }
        int order[MAX_PLAN];
        for (int r = 0; r < rounds; ++r) {
            for (int k = 0; k < m; ++k) order[k] = i + k;
            for (int k = m; k > 1; --k) {
                int x = (int)(rng_next(&state) % (uint64_t)k);
                int t = order[k - 1]; order[k - 1] = order[x]; order[x] = t;
            }
            for (int pos = 0; pos < m; ++pos) {
                Entry *e = &plan[order[pos]];
                double ns;
                const char *how;
                if (e->kind == MONETDB) {
                    ns = monetdb_measure(&w, method, sizeof method);
                    how = method;
                } else if (e->kind == TUNER) {
                    ns = measure(&w, e->k);
                    how = "tuner's join: checksum only, memory set up before the clock";
                } else {
                    ns = pairs_measure(&w, e->k);
                    how = "pairs written out, memory taken inside the clock";
                }
                e->sum += ns;
                fprintf(trials, "%zu,%s,%u,%u,%g,%d,%d,%.4f,%s\n", n, LABELS[e->kind], e->k.bits, e->k.passes,
                        e->k.load, r + 1, pos + 1, ns, how);
            }
        }
        fflush(trials);
        work_free(&w);
        const double s = (double)(now_ns() - t0) / 1e9;
        for (int k = i; k < j; ++k)
            printf("  %-13s %-44s average %6.2f ns per row\n", LABELS[plan[k].kind],
                   plan[k].kind == MONETDB ? "MonetDB BATjoin" : knob_text(plan[k].k, a1, sizeof a1),
                   plan[k].sum / rounds);
        printf("  %.1f s for this size\n", s);
        snprintf(seconds + strlen(seconds), sizeof seconds - strlen(seconds), "seconds_%zu=%.1f\n", n, s);
        i = j;
    }
    fclose(trials);

    const double total = (double)(now_ns() - t_start) / 1e9;
    char path[1024], date[64];
    snprintf(path, sizeof path, "%s/machine.txt", dir);
    FILE *mf = fopen(path, "w");
    if (!mf) die("cannot write machine.txt");
    const time_t now = time(NULL);
    strftime(date, sizeof date, "%Y-%m-%d %H:%M:%S", localtime(&now));
    fprintf(mf, "tuner_spec=%d\nmonetdb_version=%s\ndate=%s\ncpu=%s\nos=%s %s %s\nlogical_cpus=%ld\nram_bytes=%zu\n"
                "compiler=%s\nthread=%s\nrounds=%d\nwarmup=1 untimed join per setting\n%sseconds_total=%.1f\n",
            SPEC_VERSION, GDKversion(false), date, cpu, u.sysname, u.release, u.machine, sysconf(_SC_NPROCESSORS_ONLN),
            ram_bytes(),
#ifdef __VERSION__
            __VERSION__,
#else
            "unknown",
#endif
            prio, rounds, seconds, total);
    fclose(mf);
    printf("\nTotal time: %.0f s. Files: %s/\n", total, dir);
    return 0;
}
