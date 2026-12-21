# PageForge Lite: A Trace-Driven Study of Buffer Replacement Policies and Index Structures

**Course Project Report (Advanced DBMS, FCSE, GIK Institute) — December 21, 2026**

Hamza Ali (`2024203`, `u2024203@giki.edu.pk`) | Jazib Shahid (`2024251`, `u2024251@giki.edu.pk`) | Faseeh Ansari (`2024172`, `u2024172@giki.edu.pk`) | Hanzala Tariq (`2024394`, `u2024394@giki.edu.pk`)

**Abstract.** Database Management Systems (DBMS) hide slow secondary storage behind an in-memory buffer pool whose efficiency depends on both the page-replacement policy and the index structure driving page requests. We build PageForge Lite, a trace-driven C++17 simulator that evaluates four replacement policies—Least Recently Used (LRU), Clock, LRU-2, and Adaptive Replacement Cache (ARC)—behind one swappable interface alongside two page-based indexes, extendible hashing and a B+tree. Every index operation emits a stream of page accesses to the shared pool so eviction and indexing interact without a real disk. Across 48 experiments at 32 and 128 frames, LRU-2 leads pure traces (hit ratio 0.5718 and 0.7606 on skewed reads; 0.4140 and 0.5222 on mixed traffic) and ties ARC on scan resistance (0.3880), whereas ARC dominates every index run (up to 0.7758 on B+tree point lookups and 0.7291 on range scans). Hash lookups cost 2.00 accesses versus 6.00 for a height-6 B+tree. We recommend ARC with extendible hashing for edge and fast-lookup clients, and ARC with a B+tree for analytics, requiring at most 2c ghost identifiers and constant-time list updates.

**Index Terms:** buffer pool, page replacement, LRU-K, ARC, extendible hashing, B+tree, trace-driven simulation

## I. Introduction & Problem

See [report.pdf](report.pdf) for the formatted IEEE two-column paper. Key finding: LRU-2 leads pure traces (`0.5718` / `0.7606` on `zipf_reads`, `0.4140` / `0.5222` on `mixed`), while ARC dominates every index workload (up to `0.7758` on `idx_point` B+tree vs. LRU-2 `0.5360`, a `23.98`-point margin) and Extendible Hashing reduces absolute misses by `2.43x` over the height-6 B+tree (`3,380` vs. `8,218`).

## II. Validation & Summary Tables

### Buffer Pool Hit Ratios (Best in Bold)

| Trace | Frames | LRU | Clock | LRU-2 | ARC |
|---|---:|---:|---:|---:|---:|
| `zipf_reads` | 32 | 0.4700 | 0.4498 | **0.5718** | 0.5542 |
| `zipf_reads` | 128 | 0.7232 | 0.7130 | **0.7606** | 0.7410 |
| `scan_pollution` | 32 | 0.3400 | 0.3400 | **0.3880** | **0.3880** |
| `scan_pollution` | 128 | 0.3400 | 0.3400 | **0.3880** | **0.3880** |
| `mixed` | 32 | 0.3111 | 0.3024 | **0.4140** | 0.3955 |
| `mixed` | 128 | 0.4500 | 0.4353 | **0.5222** | 0.5040 |

### Index Workload Hit Ratios (Best in Bold)

| Index / Workload | Frames | LRU | Clock | LRU-2 | ARC |
|---|---:|---:|---:|---:|---:|
| `hash`, `idx_point` | 32 | 0.6594 | 0.6551 | 0.6336 | **0.6797** |
| `hash`, `idx_point` | 128 | 0.7618 | 0.7595 | 0.7042 | **0.7721** |
| `btree`, `idx_point` | 32 | 0.4926 | 0.4733 | 0.4157 | **0.5729** |
| `btree`, `idx_point` | 128 | 0.7420 | 0.7319 | 0.5360 | **0.7758** |
| `btree`, `idx_range` | 32 | 0.4654 | 0.4490 | 0.4008 | **0.5384** |
| `btree`, `idx_range` | 128 | 0.6843 | 0.6726 | 0.5273 | **0.7291** |

![Figure 2](graphs/ieee_fig2.png)

![Figure 3](graphs/ieee_fig3.png)

![Figure 4](graphs/ieee_fig4.png)

## Appendix A. Complete Results of the 48 Runs

| Workload / Index | Frames | LRU | Clock | LRU-2 | ARC |
|---|---:|---|---|---|---|
| `zipf_reads` | 32 | 2,350 / 2,650 / 0 (0.4700) | 2,249 / 2,751 / 0 (0.4498) | 2,859 / 2,141 / 0 (0.5718) | 2,771 / 2,229 / 0 (0.5542) |
| `zipf_reads` | 128 | 3,616 / 1,384 / 0 (0.7232) | 3,565 / 1,435 / 0 (0.7130) | 3,803 / 1,197 / 0 (0.7606) | 3,705 / 1,295 / 0 (0.7410) |
| `scan_pollution` | 32 | 850 / 1,650 / 0 (0.3400) | 850 / 1,650 / 0 (0.3400) | 970 / 1,530 / 0 (0.3880) | 970 / 1,530 / 0 (0.3880) |
| `scan_pollution` | 128 | 850 / 1,650 / 0 (0.3400) | 850 / 1,650 / 0 (0.3400) | 970 / 1,530 / 0 (0.3880) | 970 / 1,530 / 0 (0.3880) |
| `mixed` | 32 | 1,711 / 3,789 / 326 (0.3111) | 1,663 / 3,837 / 331 (0.3024) | 2,277 / 3,223 / 162 (0.4140) | 2,175 / 3,325 / 208 (0.3955) |
| `mixed` | 128 | 2,475 / 3,025 / 205 (0.4500) | 2,394 / 3,106 / 251 (0.4353) | 2,872 / 2,628 / 88 (0.5222) | 2,772 / 2,728 / 173 (0.5040) |
| `idx_point, hash` | 32 | 9,780 / 5,052 / 2,347 (0.6594) | 9,717 / 5,115 / 2,347 (0.6551) | 9,398 / 5,434 / 2,653 (0.6336) | 10,082 / 4,750 / 2,342 (0.6797) |
| `idx_point, hash` | 128 | 11,299 / 3,533 / 1,753 (0.7618) | 11,265 / 3,567 / 1,753 (0.7595) | 10,445 / 4,387 / 1,883 (0.7042) | 11,452 / 3,380 / 1,734 (0.7721) |
| `idx_point, B+tree` | 32 | 18,057 / 18,602 / 3,541 (0.4926) | 17,351 / 19,308 / 3,550 (0.4733) | 15,240 / 21,419 / 3,316 (0.4157) | 21,002 / 15,657 / 3,487 (0.5729) |
| `idx_point, B+tree` | 128 | 27,202 / 9,457 / 2,769 (0.7420) | 26,831 / 9,828 / 2,797 (0.7319) | 19,650 / 17,009 / 2,437 (0.5360) | 28,441 / 8,218 / 2,700 (0.7758) |
| `idx_range, B+tree` | 32 | 12,196 / 14,009 / 3,542 (0.4654) | 11,766 / 14,439 / 3,551 (0.4490) | 10,503 / 15,702 / 3,316 (0.4008) | 14,109 / 12,096 / 3,487 (0.5384) |
| `idx_range, B+tree` | 128 | 17,933 / 8,272 / 2,771 (0.6843) | 17,626 / 8,579 / 2,801 (0.6726) | 13,819 / 12,386 / 2,435 (0.5273) | 19,106 / 7,099 / 2,702 (0.7291) |
