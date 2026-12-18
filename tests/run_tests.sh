#!/usr/bin/env bash
# End-to-end checks against the brief's expected values and the instructor
# expected/ page-access files. Usage: tests/run_tests.sh [build_dir]
set -euo pipefail
if [ -d /usr/bin ] && ! command -v dirname >/dev/null 2>&1; then
    PATH="$PATH:/usr/bin"
fi
cd "$(dirname "$0")/.."
BUILD="${1:-build}"

fail=0
check() {  # check <description> <expected> <actual>
    local actual
    actual=$(printf '%s' "$3" | tr -d '\r')
    if [ "$2" = "$actual" ]; then
        echo "ok   $1 = $actual"
    else
        echo "FAIL $1: got '$actual', want '$2'"
        fail=1
    fi
}

"$BUILD/pageforge_tests"

check "tiny lru"   "lru,3,4,20,17,4,0.1667"   "$("$BUILD/sim" traces/tiny.trace 3 lru)"
check "tiny clock" "clock,3,3,21,18,4,0.1250" "$("$BUILD/sim" traces/tiny.trace 3 clock)"
check "tiny lru2"  "lru2,3,9,15,12,3,0.3750"  "$("$BUILD/sim" traces/tiny.trace 3 lru2)"
check "tiny arc"   "arc,3,6,18,15,4,0.2500"   "$("$BUILD/sim" traces/tiny.trace 3 arc)"

# Structure lines (buffer pool line depends on frames/policy; use 128/lru).
check "hash structure" "hash,3,4,2,2,1,30" \
    "$("$BUILD/index_sim" traces/idx_tiny_hash.ops hash 128 lru | head -1)"
check "btree structure" "btree,3,9,5,1,1,8,56" \
    "$("$BUILD/index_sim" traces/idx_tiny_btree.ops btree 128 lru | head -1)"

# --dump must match the instructor expected page-access files exactly.
# (Strip CR for Windows builds and drop trailing structure + buffer pool lines.)
dump_only() { tr -d '\r' | head -n -2; }
if "$BUILD/index_sim" traces/idx_tiny_hash.ops hash 128 lru --dump | dump_only \
        | diff -u <(grep -v "^#" expected/idx_tiny_hash_page_accesses.txt | tr -d '\r') - > /dev/null; then
    echo "ok   hash --dump matches expected/idx_tiny_hash_page_accesses.txt"
else
    echo "FAIL hash --dump differs from expected file:"
    "$BUILD/index_sim" traces/idx_tiny_hash.ops hash 128 lru --dump | dump_only \
        | diff -u <(grep -v "^#" expected/idx_tiny_hash_page_accesses.txt | tr -d '\r') - || true
    fail=1
fi
if "$BUILD/index_sim" traces/idx_tiny_btree.ops btree 128 lru --dump | dump_only \
        | diff -u <(grep -v "^#" expected/idx_tiny_btree_page_accesses.txt | tr -d '\r') - > /dev/null; then
    echo "ok   btree --dump matches expected/idx_tiny_btree_page_accesses.txt"
else
    echo "FAIL btree --dump differs from expected file:"
    "$BUILD/index_sim" traces/idx_tiny_btree.ops btree 128 lru --dump | dump_only \
        | diff -u <(grep -v "^#" expected/idx_tiny_btree_page_accesses.txt | tr -d '\r') - || true
    fail=1
fi

# Verify CLI error paths return non-zero cleanly.
if "$BUILD/sim" traces/tiny.trace 0 lru >/dev/null 2>&1; then
    echo "FAIL sim accepted frames=0"; fail=1
else
    echo "ok   sim rejects frames=0"
fi
if "$BUILD/index_sim" traces/idx_tiny_hash.ops hash 32 lru --badflag >/dev/null 2>&1; then
    echo "FAIL index_sim accepted --badflag"; fail=1
else
    echo "ok   index_sim rejects invalid flag"
fi

[ "$fail" -eq 0 ] && echo "ALL TESTS PASSED" || { echo "TESTS FAILED"; exit 1; }
