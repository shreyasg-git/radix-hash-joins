#!/usr/bin/env bash
# Experiment 3: a fair race. MonetDB's join against our joins doing the same job, on THIS machine.
#   ./run.sh            4 sizes (1,048,576 to 16,777,216 rows), 10 rounds
#   ./run.sh --quick    checks that everything works, small sizes, 3 rounds; not a result
# The radix setting at each size is the tuner's pick, copied from the race's plan
# (RACE_PLAN=..., default: the committed Apple M5 race of 2026-11-24), as in experiment 1.
# Needs MonetDB in ../install (../setup.sh).
set -euo pipefail
cd "$(dirname "$0")"
if [[ $# -gt 1 || ( $# -eq 1 && "$1" != "--quick" ) ]]; then
  echo "usage: ./run.sh [--quick]"; exit 2
fi
race_plan="${RACE_PLAN:-../../tuner/paper-race/runs/apple-m5_2026-11-24_120145/plan.csv}"
make -s
./bin/fair_race --test
quick=""; rounds=10
if [[ "${1:-}" == "--quick" ]]; then quick="_quick"; rounds=3; fi
out="runs/$(./bin/fair_race --machine-tag)_$(date +%Y-%m-%d_%H%M%S)${quick}"
mkdir -p "$out"

# plan.csv, per size: MonetDB; our simple join doing MonetDB's job (1 row per
# bucket, close to MonetDB's 7/8); our radix join at the tuner's pick doing the
# same job; the tuner's join as in experiment 1.
{
  echo "rows_per_input,label,bits,passes,rows_per_bucket"
  if [[ -n "$quick" ]]; then picks=$'65536,tuner,8,1,0.125\n262144,tuner,8,1,0.125'
  else picks=$(awk -F, 'NR > 1 && $2 == "tuner"' "$race_plan" | sort -t, -k1,1n -u); fi
  while IFS=, read -r n _ bits passes load; do
    echo "$n,monetdb,0,0,0"
    echo "$n,simple-pairs,0,0,1"
    echo "$n,radix-pairs,$bits,$passes,$load"
    echo "$n,tuner,$bits,$passes,$load"
  done <<< "$picks"
} > "$out/plan.csv"
echo "tuner picks from: $race_plan" > "$out/source.txt"
echo "monetdb_commit=$(git -C ../source rev-parse HEAD 2>/dev/null || echo unknown)" >> "$out/source.txt"
pmset -g batt 2>/dev/null | head -2 >> "$out/source.txt" || true
echo "load_average_at_start=$(sysctl -n vm.loadavg 2>/dev/null || uptime)" >> "$out/source.txt"

# Keep the Mac awake while timing, as the experiment scripts do.
if command -v caffeinate >/dev/null; then caffeinate -i ./bin/fair_race "$out/plan.csv" "$out" "$rounds"
else ./bin/fair_race "$out/plan.csv" "$out" "$rounds"; fi
python3 summarize.py "$out"
