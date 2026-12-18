#!/usr/bin/env bash
# Runs all 48 experiments from brief Section 6 and writes results/results.csv:
#   4 policies x {zipf_reads, scan_pollution, mixed} x {32,128} frames = 24
#   idx_point with hash and btree x 4 policies x {32,128}               = 16
#   idx_range with btree x 4 policies x {32,128}                        =  8
# Usage: ./run_experiments.sh [build_dir]
set -euo pipefail
if [ -d /usr/bin ] && ! command -v dirname >/dev/null 2>&1; then
    PATH="$PATH:/usr/bin"
fi
cd "$(dirname "$0")"
BUILD="${1:-build}"
mkdir -p results
OUT=results/results.csv

echo "run,workload,index,frames,policy,structure_line,hits,misses,evictions,writebacks,hit_ratio" > "$OUT"
run=0

# emit <workload> <index> <frames> <policy> <structure_line> <pool_line>
emit() {
    run=$((run + 1))
    local struct pool hits misses evictions writebacks ratio
    struct=$(printf '%s' "$5" | tr -d '\r')
    pool=$(printf '%s' "$6" | tr -d '\r')
    # pool line: policy,frames,hits,misses,evictions,writebacks,hit_ratio
    IFS=, read -r _ _ hits misses evictions writebacks ratio <<< "$pool"
    echo "$run,$1,$2,$3,$4,\"$struct\",$hits,$misses,$evictions,$writebacks,$ratio" >> "$OUT"
    echo "run $run: $1 $2 $3 frames $4 -> $pool"
}

for trace in zipf_reads scan_pollution mixed; do
    for frames in 32 128; do
        for policy in lru clock lru2 arc; do
            emit "$trace" "none" "$frames" "$policy" "" \
                "$("$BUILD/sim" "traces/$trace.trace" "$frames" "$policy")"
        done
    done
done

for index in hash btree; do
    for frames in 32 128; do
        for policy in lru clock lru2 arc; do
            out="$("$BUILD/index_sim" traces/idx_point.ops "$index" "$frames" "$policy" | tr -d '\r')"
            emit "idx_point" "$index" "$frames" "$policy" \
                "$(echo "$out" | head -1)" "$(echo "$out" | tail -1)"
        done
    done
done

for frames in 32 128; do
    for policy in lru clock lru2 arc; do
        out="$("$BUILD/index_sim" traces/idx_range.ops btree "$frames" "$policy" | tr -d '\r')"
        emit "idx_range" "btree" "$frames" "$policy" \
            "$(echo "$out" | head -1)" "$(echo "$out" | tail -1)"
    done
done

echo "wrote $run runs to $OUT"
