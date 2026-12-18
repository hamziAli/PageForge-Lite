# PageForge Lite — Buffer Pool & Page-Based Index Simulator

[![Standard](https://img.shields.io/badge/C%2B%2B-17-00599C?logo=cplusplus)](https://en.cppreference.com/w/cpp/17)
[![Tests](https://img.shields.io/badge/Tests-15%20GoogleTest%20%2B%20CLI%20Passing-2ea44f)](tests/tests.cpp)
[![Sanitizers](https://img.shields.io/badge/ASan%20%2B%20UBSan-Clean-2ea44f)](CMakeLists.txt)
[![Experiments](https://img.shields.io/badge/Experiments-48%20Runs%20Verified-blue)](results/results.csv)

**PageForge Lite** is a C++17 database storage engine simulator built for **Advanced DBMS (CS342, GIK Institute)**. It simulates a fixed-frame database buffer pool behind a single swappable replacement-policy interface (**LRU**, **Clock**, **LRU-2**, **ARC**) and routes every bucket/node page touch of two in-memory indexes (**Extendible Hash** and **B+Tree**) through the same buffer pool to measure hits, misses, evictions, dirty write-backs, and hit ratios.

---

## Table of Contents

- [Architecture](#architecture)
- [Module Breakdown (4-Member Structure)](#module-breakdown-4-member-structure)
  - [Module 1 — Buffer Pool Core, CLI & LRU](#module-1--buffer-pool-core-cli--lru)
  - [Module 2 — Clock, LRU-2 & ARC Policies](#module-2--clock-lru-2--arc-policies)
  - [Module 3 — Extendible Hash Index](#module-3--extendible-hash-index)
  - [Module 4 — B+Tree Index & Verification Suite](#module-4--btree-index--verification-suite)
- [Build & Run](#build--run)
- [CLI Specification & Output Formats](#cli-specification--output-formats)
- [Verification & Test Suite](#verification--test-suite)
- [Experiments & Key Findings (48 Runs)](#experiments--key-findings-48-runs)
- [Client Recommendations](#client-recommendations)
- [Deliverables & Viva Guides](#deliverables--viva-guides)
- [Repository Layout](#repository-layout)
- [Edge Cases & Design Decisions](#edge-cases--design-decisions)

---

## Architecture

Every trace line in `sim` and every index page touch in `index_sim` flows through the identical `BufferPool::Access(page, write)` loop, while `ReplacementPolicy` abstracts eviction and access tracking so all four policies swap without changing the simulator loop:

```mermaid
flowchart LR
    T["Trace File (.trace)<br/>sim CLI"] -->|"Access(page, write)"| BP["BufferPool<br/>(hits, misses, evictions, dirty write-backs)"]
    O["Operations File (.ops)<br/>index_sim CLI"] -->|"I / G / D / S"| IDX["ExtendibleHash / BPlusTree<br/>(Buckets & Nodes = Page IDs)"]
    IDX -->|"AccessSink(page, R/W)"| BP
    BP <-->|"OnMiss / Evict / Remove / RecordAccess / Size"| POL["ReplacementPolicy Interface"]
    POL --> P1["LruPolicy"]
    POL --> P2["ClockPolicy"]
    POL --> P3["Lru2Policy"]
    POL --> P4["ArcPolicy"]
```

---

## Module Breakdown (4-Member Structure)

### Module 1 — Buffer Pool Core, CLI & LRU
*Files: [`src/sim.cpp`](src/sim.cpp), [`src/buffer_pool.h`](src/buffer_pool.h), `ReplacementPolicy` & `LruPolicy` in [`src/policy.h`](src/policy.h)*

- **Trace Reader (`src/sim.cpp`)**: Streams `<page_id> <R|W>` lines, ignores blank lines and `#` comments, validates `frames >= 1` and access flags cleanly, and outputs a single CSV summary line.
- **Buffer Pool Loop (`BufferPool::Access`)**:
  - **Hit**: increments `hits_`, marks `dirty_[page] = true` on `W`, notifies `policy_->RecordAccess(page)`.
  - **Miss**: increments `misses_`, calls `policy_->OnMiss(page)`, evicts `victim = policy_->Evict()` when `policy_->Size() >= frames_` (incrementing `evictions_`, flushing dirty victims to increment `writebacks_`, and calling `policy_->Remove(victim)`), then loads the page and calls `policy_->RecordAccess(page)`.
  - Pages remaining in the pool at program exit are **not** flushed or counted as write-backs.
- **Policy Interface (`ReplacementPolicy`)**: Exposes `RecordAccess(page)`, `Evict()`, `Remove(page)`, `Size()`, and the optional `OnMiss(page)` hook (a no-op for LRU/Clock/LRU-2, required by ARC so `p` adaptation and ghost trimming precede `Evict()`).
- **LRU (`LruPolicy`)**: Doubly linked `std::list<int>` (LRU front $\rightarrow$ MRU back) paired with an `std::unordered_map` iterator index for $O(1)$ promotion and eviction.

---

### Module 2 — Clock, LRU-2 & ARC Policies
*Files: `ClockPolicy`, `Lru2Policy`, `ArcPolicy`, `MakePolicy` in [`src/policy.h`](src/policy.h)*

| Policy | Resident Metadata | Eviction Rule | Complexity / Access | Scan Resistant? |
|---|---|---|---|---|
| **LRU** | Doubly linked list + map | Least recently used page | $O(1)$ | No |
| **Clock** | Ring array + 1 ref bit + hand | Hand sweeps `1 -> 0`, evicts first `0` | $O(1)$ amortized | No |
| **LRU-2** | Last 2 timestamps + access count | `< 2` accesses first (earliest 1st access), else oldest 2nd-recent | $O(N)$ scan in `Evict()` | Yes (pure traces) |
| **ARC** | `T1`, `T2` + ghosts `B1`, `B2` + decimal `p` | Megiddo–Modha adaptive `REPLACE(x, p)` | $O(1)$ | Yes (adaptive) |

#### ARC Hand-Trace on `tiny.trace` ($c = 3$, LRU $\rightarrow$ MRU)

Sequence: `1R 2R 3W 1R 4R 2R 5W 1R 2R 3R 4W 5R 1R 6R 2R 1W 3R 7R 1R 2R 3R 4R 5R 1R`

| Step | Access | Event | `p` | `T1` | `T2` | `B1` | `B2` | H / M / Ev / WB |
|---:|---|---|---:|---|---|---|---|---|
| 1 | `1 R` | Miss | `0` | `[1]` | `[]` | `[]` | `[]` | `0 / 1 / 0 / 0` |
| 2 | `2 R` | Miss | `0` | `[1, 2]` | `[]` | `[]` | `[]` | `0 / 2 / 0 / 0` |
| 3 | `3 W` | Miss | `0` | `[1, 2, 3]` | `[]` | `[]` | `[]` | `0 / 3 / 0 / 0` |
| 4 | `1 R` | Hit `T1 -> T2` | `0` | `[2, 3]` | `[1]` | `[]` | `[]` | `1 / 3 / 0 / 0` |
| 5 | `4 R` | Miss, Evict `T1 -> B1: 2` | `0` | `[3, 4]` | `[1]` | `[2]` | `[]` | `1 / 4 / 1 / 0` |
| 6 | `2 R` | `B1` hit, Evict `T1 -> B1: 3` (wb) | `1` | `[4]` | `[1, 2]` | `[3]` | `[]` | `1 / 5 / 2 / 1` |
| 7 | `5 W` | Miss, Evict `T2 -> B2: 1` | `1` | `[4, 5]` | `[2]` | `[3]` | `[1]` | `1 / 6 / 3 / 1` |
| 8 | `1 R` | `B2` hit, Evict `T1 -> B1: 4` | `0` | `[5]` | `[2, 1]` | `[3, 4]` | `[]` | `1 / 7 / 4 / 1` |
| 9 | `2 R` | Hit `T2` | `0` | `[5]` | `[1, 2]` | `[3, 4]` | `[]` | `2 / 7 / 4 / 1` |
| 10 | `3 R` | `B1` hit, Evict `T2 -> B2: 1` | `1` | `[5]` | `[2, 3]` | `[4]` | `[1]` | `2 / 8 / 5 / 1` |
| 11 | `4 W` | `B1` hit, Evict `T2 -> B2: 2` | `2` | `[5]` | `[3, 4]` | `[]` | `[1, 2]` | `2 / 9 / 6 / 1` |
| 12 | `5 R` | Hit `T1 -> T2` | `2` | `[]` | `[3, 4, 5]` | `[]` | `[1, 2]` | `3 / 9 / 6 / 1` |
| 13 | `1 R` | `B2` hit, Evict `T2 -> B2: 3` | `1` | `[]` | `[4, 5, 1]` | `[]` | `[2, 3]` | `3 / 10 / 7 / 1` |
| 14 | `6 R` | Miss, Evict `T2 -> B2: 4` (wb) | `1` | `[6]` | `[5, 1]` | `[]` | `[2, 3, 4]` | `3 / 11 / 8 / 2` |
| 15 | `2 R` | `B2` hit, Evict `T1 -> B1: 6` | `0` | `[]` | `[5, 1, 2]` | `[6]` | `[3, 4]` | `3 / 12 / 9 / 2` |
| 16 | `1 W` | Hit `T2` | `0` | `[]` | `[5, 2, 1]` | `[6]` | `[3, 4]` | `4 / 12 / 9 / 2` |
| 17 | `3 R` | `B2` hit, Evict `T2 -> B2: 5` (wb) | `0` | `[]` | `[2, 1, 3]` | `[6]` | `[4, 5]` | `4 / 13 / 10 / 3` |
| 18 | `7 R` | Drop `B2:4`, Miss, Evict `T2 -> B2: 2` | `0` | `[7]` | `[1, 3]` | `[6]` | `[5, 2]` | `4 / 14 / 11 / 3` |
| 19 | `1 R` | Hit `T2` | `0` | `[7]` | `[3, 1]` | `[6]` | `[5, 2]` | `5 / 14 / 11 / 3` |
| 20 | `2 R` | `B2` hit, Evict `T1 -> B1: 7` | `0` | `[]` | `[3, 1, 2]` | `[6, 7]` | `[5]` | `5 / 15 / 12 / 3` |
| 21 | `3 R` | Hit `T2` | `0` | `[]` | `[1, 2, 3]` | `[6, 7]` | `[5]` | `6 / 15 / 12 / 3` |
| 22 | `4 R` | Drop `B2:5`, Miss, Evict `T2 -> B2: 1` (wb) | `0` | `[4]` | `[2, 3]` | `[6, 7]` | `[1]` | `6 / 16 / 13 / 4` |
| 23 | `5 R` | Drop `B1:6`, Miss, Evict `T1 -> B1: 4` | `0` | `[5]` | `[2, 3]` | `[7, 4]` | `[1]` | `6 / 17 / 14 / 4` |
| 24 | `1 R` | `B2` hit, Evict `T1 -> B1: 5` | `0` | `[]` | `[2, 3, 1]` | `[7, 4, 5]` | `[]` | **`6 / 18 / 15 / 4`** |

---

### Module 3 — Extendible Hash Index
*Files: `ExtendibleHash` in [`src/indexes.h`](src/indexes.h), hash runner in [`src/index_sim.cpp`](src/index_sim.cpp)*

- **Configuration**: Bucket capacity = `4` keys, `hash(k) = k`, low `global_depth` bits index the directory. Starts with directory on page `0` (`global_depth = 1`), buckets on pages `1` and `2` (`local_depth = 1`), next page ID = `3` (startup pages emit no accesses).
- **Access Rules**:
  - **Get**: `0 R`, `bucket R`.
  - **Insert**: `0 R`; if key exists or bucket has space, `bucket W` and stop; otherwise split and retry from `0 R`.
  - **Split**: If `local_depth == global_depth`, double directory first and increment `global_depth`. Allocate `new_page`, move keys with bit `local_depth` = `1` to `new_bucket`, repoint matching directory entries, increment both local depths, and emit `old_page W`, `new_page W`, `0 W` in order.
  - **Delete**: `0 R`, then `bucket W` if found (erase) else `bucket R`. Buckets never merge and directory never shrinks.
- **Invariant Check**: `VerifyInvariants()` verifies directory size $2^{\text{global\_depth}}$, bucket capacities, low-bit alignment, and directory reference counts $2^{\text{global\_depth} - \text{local\_depth}}$.

---

### Module 4 — B+Tree Index & Verification Suite
*Files: `BPlusTree` in [`src/indexes.h`](src/indexes.h), btree runner in [`src/index_sim.cpp`](src/index_sim.cpp), [`tests/tests.cpp`](tests/tests.cpp), [`CMakeLists.txt`](CMakeLists.txt)*

- **Configuration**: Max `4` keys per node. Child selected by counting keys `<= k` (equal keys go right). Starts as an empty root leaf on page `1`, next page ID = `2`.
- **Access Rules**:
  - **Get**: `R` every node from root down to leaf.
  - **Insert**: `R` internal nodes, `W` leaf; stop if duplicate; if leaf reaches `5` keys, split `3/2` (`new_leaf W`), copy `right.keys[0]` up, and propagate `W parent` bottom-up (`2 / middle-up / 2` internal split with `new_node W`, creating `new_root W` last if root splits).
  - **Delete**: Lazy delete (`R` internal nodes, `W` leaf if found else `R`; no borrow/merge).
  - **Range Scan (`S lo hi`)**: Descend to leaf for `lo` like `Get`, count keys in `[lo, hi]`; while all keys in current leaf are `<= hi` and `next_leaf != -1`, read `next_leaf R` and continue; stop at first key `> hi`.
- **Invariant Check**: `VerifyInvariants()` checks uniform depth, sorted keys $\le 4$, separator bounds across subtrees, and unbroken ascending `next_leaf` chain across all `936` nodes.

---

## Build & Run

### Option A: CMake + GoogleTest (Linux / macOS / CMake environments)

`CMakeLists.txt` automatically discovers system GoogleTest (`find_package(GTest)`), downloads `v1.14.0` if online, or falls back cleanly to the built-in C++17 STL `TEST(...)` compatibility shim when offline.

```bash
# Standard Release build + CTest
cmake -S . -B build
cmake --build build
ctest --test-dir build --output-on-failure

# AddressSanitizer Debug build
cmake -S . -B build-asan -DPAGEFORGE_ASAN=ON -DCMAKE_BUILD_TYPE=Debug
cmake --build build-asan
bash tests/run_tests.sh build-asan
```

### Option B: Direct `g++` Build (Windows MSYS2 UCRT64 / Linux / WSL)

```powershell
# Windows PowerShell (with MSYS2 g++ on PATH)
mkdir build -Force | Out-Null
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic src/sim.cpp -o build/sim.exe
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic src/index_sim.cpp -o build/index_sim.exe
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic tests/tests.cpp -o build/pageforge_tests.exe

# Run unit + integration tests
C:\msys64\usr\bin\bash.exe tests/run_tests.sh build
```

```bash
# Linux / WSL AddressSanitizer + UndefinedBehaviorSanitizer build
mkdir -p build-asan
g++ -std=c++17 -fsanitize=address,undefined -fno-omit-frame-pointer -g -O1 -Wall -Wextra -Wpedantic src/sim.cpp -o build-asan/sim
g++ -std=c++17 -fsanitize=address,undefined -fno-omit-frame-pointer -g -O1 -Wall -Wextra -Wpedantic src/index_sim.cpp -o build-asan/index_sim
g++ -std=c++17 -fsanitize=address,undefined -fno-omit-frame-pointer -g -O1 -Wall -Wextra -Wpedantic tests/tests.cpp -o build-asan/pageforge_tests
bash tests/run_tests.sh build-asan
```

---

## CLI Specification & Output Formats

### Buffer Pool Simulator (`sim`)

```bash
./build/sim <trace_file> <frames> <lru|clock|lru2|arc>
```

Prints exactly one line:

```text
<policy>,<frames>,<hits>,<misses>,<evictions>,<writebacks>,<hit_ratio>
```

### Index Simulator (`index_sim`)

```bash
./build/index_sim <ops_file> <hash|btree> <frames> <lru|clock|lru2|arc> [--dump]
```

With `--dump`, prints every page access (`<page_id> <R|W>`) first, followed by:
1. Structure line:
   - Hash: `hash,<global_depth>,<buckets>,<splits>,<doublings>,<gets_found>,<accesses>`
   - B+Tree: `btree,<height>,<nodes>,<leaf_splits>,<internal_splits>,<gets_found>,<range_keys>,<accesses>`
2. Buffer pool summary line (same format as `sim`).

---

## Verification & Test Suite

[`tests/tests.cpp`](tests/tests.cpp) contains **15 unit and integration tests**, and [`tests/run_tests.sh`](tests/run_tests.sh) verifies end-to-end CLI outputs and error handling.

### Brief Table 5 (`tiny.trace`, 3 frames)

| Policy | Hits | Misses | Evictions | Write-backs | Hit Ratio | Status |
|---|---:|---:|---:|---:|---:|---|
| **LRU** | 4 | 20 | 17 | 4 | `0.1667` | Exact match |
| **Clock** | 3 | 21 | 18 | 4 | `0.1250` | Exact match |
| **LRU-2** | 9 | 15 | 12 | 3 | `0.3750` | Exact match |
| **ARC** | 6 | 18 | 15 | 4 | `0.2500` | Exact match |

### Tiny Index Checks (`--dump` & Structure Lines)

- **Extendible Hash (`idx_tiny_hash.ops`)**: `hash,3,4,2,2,1,30` — all 30 accesses match [`expected/idx_tiny_hash_page_accesses.txt`](expected/idx_tiny_hash_page_accesses.txt) line by line.
- **B+Tree (`idx_tiny_btree.ops`)**: `btree,3,9,5,1,1,8,56` — all 56 accesses match [`expected/idx_tiny_btree_page_accesses.txt`](expected/idx_tiny_btree_page_accesses.txt) line by line.
- **Large Invariants & ASan/UBSan**: Verified all 48 workloads clean under `-fsanitize=address,undefined` and cross-checked against an independent Python exact-rational reference simulator.

---

## Experiments & Key Findings (48 Runs)

Reproduce all 48 runs (`3 traces x 4 policies x 2 frame sizes` + `idx_point x 2 indexes x 4 policies x 2 frame sizes` + `idx_range x btree x 4 policies x 2 frame sizes`), regenerate all graphs, and rebuild the PDF report:

```bash
bash run_experiments.sh build       # writes results/results.csv
python report/make_graphs.py        # generates report/graphs/fig*.png
python report/make_report.py        # generates report/report.md & report/report.pdf
```

### Visual Results

![Figure 1: Hit ratio by policy on buffer-pool traces](report/graphs/fig1_buffer_traces.png)

![Figure 2: Point lookups - extendible hash vs B+tree hit ratio](report/graphs/fig2_idx_point.png)

![Figure 3: Range scans and scan resistance](report/graphs/fig3_range_scan.png)

![Figure 4: Absolute misses on idx_point - hash vs B+tree](report/graphs/fig4_misses.png)

### Key Takeaways

- **Pure buffer traces (`zipf_reads`, `scan_pollution`, `mixed`)**: **LRU-2** wins (`0.5718` / `0.7606` on `zipf_reads`, `0.4140` / `0.5222` on `mixed` with fewest write-backs `162` / `88`, and ties ARC on `scan_pollution` at `0.3880`) because requiring two references filters one-hit wonders.
- **Index workloads (`idx_point`, `idx_range`)**: **ARC** wins every single run (`0.6797` / `0.7721` Hash `idx_point`; `0.5729` / `0.7758` B+Tree `idx_point`; `0.5384` / `0.7291` B+Tree `idx_range`), beating LRU-2 by up to **24 hit-ratio points**. During the 2,000-insert build, split writes touch pages twice in quick succession so LRU-2 pins cold build pages and evicts hot lookup leaves; ARC's ghost lists (`B1`/`B2`) self-correct `p`.
- **Hash vs B+Tree on `idx_point`**: Both find `3,620` keys, but Extendible Hash makes **`14,832` total accesses** (`710` buckets, depth `12`) vs B+Tree's **`36,659` accesses** (`936` nodes, height `6`) — **`3,380` vs `8,218` misses** (~2.4x fewer page loads) under ARC at `128` frames. Only the B+Tree answers range scans (`4,112` keys on `idx_range`).

---

## Client Recommendations

| Client | Frames & Workloads | Recommendation | Combined Metrics & Cost |
|---|---|---|---|
| **Edge Device** | `32` frames (`zipf_reads`, `idx_point`) | **ARC + Extendible Hash** | `12,853 / 19,832` hits (`0.648`) vs LRU-2+Hash `12,257` (`0.618`, ~600 fewer misses). Cost: $\le 64$ ghost IDs + $O(1)$ list ops. |
| **Fast-Lookup App** | `128` frames (`zipf_reads`, `mixed`, `idx_point`) | **ARC + Extendible Hash** | Fewest absolute misses (`3,380` vs B+tree `8,218`) and `0.708` combined hit ratio. Cost: $\le 256$ ghost IDs; trades off range scans. |
| **Analytics User** | `128` frames (`scan_pollution`, `idx_range`) | **ARC + B+Tree** | Required for ordered leaf range scans (`4,112` keys); ties best scan resistance (`0.3880`) and leads `idx_range` (`0.7291` vs LRU-2 `0.5273`). |

**Simulation Limitation**: Counts every page miss identically, ignoring wall-clock time, sequential vs random storage latency, OS/storage prefetching, write-back batching, and concurrent transaction pinning/latching.

---

## Deliverables & Viva Guides

- **Experiment Report (5 pages)**: [`report/report.pdf`](report/report.pdf) ([source](report/report.md), [generator](report/make_report.py))
- **48-Run Raw Data**: [`results/results.csv`](results/results.csv)
- **4-Student Viva Preparation Guide**: [`viva prep.pdf`](viva%20prep.pdf)
- **15-Minute Live Demo Runbook**: [`live demo guide.pdf`](live%20demo%20guide.pdf)

*(Before final submission, fill in your teammates' names and roll numbers in `TEAM` inside [`report/make_report.py`](report/make_report.py) and re-run `python report/make_report.py`.)*

---

## Repository Layout

| Path | Purpose |
|---|---|
| [`CMakeLists.txt`](CMakeLists.txt) | C++17 build, ASan option, GoogleTest auto-integration & CTest |
| [`src/buffer_pool.h`](src/buffer_pool.h) | Shared `BufferPool` loop (hits, misses, evictions, dirty write-backs) |
| [`src/policy.h`](src/policy.h) | `ReplacementPolicy` interface + `LruPolicy`, `ClockPolicy`, `Lru2Policy`, `ArcPolicy` |
| [`src/indexes.h`](src/indexes.h) | `ExtendibleHash` and `BPlusTree` routed through `AccessSink` + invariant checks |
| [`src/sim.cpp`](src/sim.cpp) | Trace simulator CLI (`./sim`) |
| [`src/index_sim.cpp`](src/index_sim.cpp) | Index simulator CLI (`./index_sim`) |
| [`tests/tests.cpp`](tests/tests.cpp) | 15 GoogleTest-compatible unit & integration tests |
| [`tests/run_tests.sh`](tests/run_tests.sh) | Cross-platform unit + CLI + `--dump` verification script |
| [`run_experiments.sh`](run_experiments.sh) | Runs all 48 Section 6 experiments into `results/results.csv` |
| [`traces/`](traces/) & [`expected/`](expected/) | Instructor buffer traces, index operation files, and `--dump` expected outputs |
| [`report/`](report/) | Graph/PDF generators (`make_graphs.py`, `make_report.py`), PNGs, `report.md`, `report.pdf` |

---

## Edge Cases & Design Decisions

- Empty trace prints `hit_ratio` `0.0000`; `frames` must be $\ge 1$ (invalid inputs exit cleanly with non-zero status).
- Negative keys in `ExtendibleHash` use two's-complement unsigned low bits, with 32-bit shift guards.
- `BPlusTree::RangeScan` continues past an empty leaf created by lazy deletion (vacuously satisfies "every key $\le hi$").
- `ArcPolicy::Evict()` falls back to `T1` if `T2` is empty and compares `|T1| == p_` with `1e-9` tolerance on `B2` hits.
