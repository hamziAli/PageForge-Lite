# PageForge Lite: Buffer Pool Policies and Page-Based Indexes

**Advanced DBMS Project Report (Part 5) - CS342, GIK Institute**

Hamza Ali - 2024203  
Jazib Shahid - 2024251  
Faseeh Ansari - 2024172  
Hanzala Tariq - 2024394

## 1. Setup and method

We implemented a C++17 buffer-pool simulator with four replacement policies behind one interface (LRU, Clock, LRU-2 and ARC), plus two page-based indexes - an extendible hash and a B+tree - whose every bucket/node touch is fed through the same pool. Correctness was checked before any experiment: on tiny.trace with 3 frames we reproduce the brief exactly (LRU 0.1667, Clock 0.1250, LRU-2 0.3750, ARC 0.2500), and both --dump streams match the supplied expected page-access files line by line, with structure lines hash,3,4,2,2,1,30 and btree,3,9,5,1,1,8,56. We then ran the 48 prescribed runs: four policies x three buffer traces x {32, 128} frames, idx_point on both indexes, and idx_range on the B+tree. Table 1 reports hits, misses, hit ratio and write-backs for every run; Figures 1-4 plot the patterns discussed below. One result frames the whole report: LRU-2 wins every pure buffer trace, while ARC wins every index workload, so no policy is universally best and the client recommendations in Section 5 depend on each client's workload mix.

## 2. Results

**Table 1: All 48 runs (hits, misses, hit ratio, write-backs).**

*zipf_reads (5,000 accesses)*

| Frames | Policy | Hits | Misses | Hit ratio | Write-backs |
|---|---|---|---|---|---|
| 32 | LRU | 2,350 | 2,650 | 0.4700 | 0 |
| 32 | Clock | 2,249 | 2,751 | 0.4498 | 0 |
| 32 | LRU-2 | 2,859 | 2,141 | 0.5718 | 0 |
| 32 | ARC | 2,771 | 2,229 | 0.5542 | 0 |
| 128 | LRU | 3,616 | 1,384 | 0.7232 | 0 |
| 128 | Clock | 3,565 | 1,435 | 0.7130 | 0 |
| 128 | LRU-2 | 3,803 | 1,197 | 0.7606 | 0 |
| 128 | ARC | 3,705 | 1,295 | 0.7410 | 0 |

*scan_pollution (2,500 accesses)*

| Frames | Policy | Hits | Misses | Hit ratio | Write-backs |
|---|---|---|---|---|---|
| 32 | LRU | 850 | 1,650 | 0.3400 | 0 |
| 32 | Clock | 850 | 1,650 | 0.3400 | 0 |
| 32 | LRU-2 | 970 | 1,530 | 0.3880 | 0 |
| 32 | ARC | 970 | 1,530 | 0.3880 | 0 |
| 128 | LRU | 850 | 1,650 | 0.3400 | 0 |
| 128 | Clock | 850 | 1,650 | 0.3400 | 0 |
| 128 | LRU-2 | 970 | 1,530 | 0.3880 | 0 |
| 128 | ARC | 970 | 1,530 | 0.3880 | 0 |

*mixed (5,500 accesses)*

| Frames | Policy | Hits | Misses | Hit ratio | Write-backs |
|---|---|---|---|---|---|
| 32 | LRU | 1,711 | 3,789 | 0.3111 | 326 |
| 32 | Clock | 1,663 | 3,837 | 0.3024 | 331 |
| 32 | LRU-2 | 2,277 | 3,223 | 0.4140 | 162 |
| 32 | ARC | 2,175 | 3,325 | 0.3955 | 208 |
| 128 | LRU | 2,475 | 3,025 | 0.4500 | 205 |
| 128 | Clock | 2,394 | 3,106 | 0.4353 | 251 |
| 128 | LRU-2 | 2,872 | 2,628 | 0.5222 | 88 |
| 128 | ARC | 2,772 | 2,728 | 0.5040 | 173 |

*idx_point - extendible hash (14,832 accesses)*

| Frames | Policy | Hits | Misses | Hit ratio | Write-backs |
|---|---|---|---|---|---|
| 32 | LRU | 9,780 | 5,052 | 0.6594 | 2,347 |
| 32 | Clock | 9,717 | 5,115 | 0.6551 | 2,347 |
| 32 | LRU-2 | 9,398 | 5,434 | 0.6336 | 2,653 |
| 32 | ARC | 10,082 | 4,750 | 0.6797 | 2,342 |
| 128 | LRU | 11,299 | 3,533 | 0.7618 | 1,753 |
| 128 | Clock | 11,265 | 3,567 | 0.7595 | 1,753 |
| 128 | LRU-2 | 10,445 | 4,387 | 0.7042 | 1,883 |
| 128 | ARC | 11,452 | 3,380 | 0.7721 | 1,734 |

*idx_point - B+tree (36,659 accesses)*

| Frames | Policy | Hits | Misses | Hit ratio | Write-backs |
|---|---|---|---|---|---|
| 32 | LRU | 18,057 | 18,602 | 0.4926 | 3,541 |
| 32 | Clock | 17,351 | 19,308 | 0.4733 | 3,550 |
| 32 | LRU-2 | 15,240 | 21,419 | 0.4157 | 3,316 |
| 32 | ARC | 21,002 | 15,657 | 0.5729 | 3,487 |
| 128 | LRU | 27,202 | 9,457 | 0.7420 | 2,769 |
| 128 | Clock | 26,831 | 9,828 | 0.7319 | 2,797 |
| 128 | LRU-2 | 19,650 | 17,009 | 0.5360 | 2,437 |
| 128 | ARC | 28,441 | 8,218 | 0.7758 | 2,700 |

*idx_range - B+tree (26,205 accesses)*

| Frames | Policy | Hits | Misses | Hit ratio | Write-backs |
|---|---|---|---|---|---|
| 32 | LRU | 12,196 | 14,009 | 0.4654 | 3,542 |
| 32 | Clock | 11,766 | 14,439 | 0.4490 | 3,551 |
| 32 | LRU-2 | 10,503 | 15,702 | 0.4008 | 3,316 |
| 32 | ARC | 14,109 | 12,096 | 0.5384 | 3,487 |
| 128 | LRU | 17,933 | 8,272 | 0.6843 | 2,771 |
| 128 | Clock | 17,626 | 8,579 | 0.6726 | 2,801 |
| 128 | LRU-2 | 13,819 | 12,386 | 0.5273 | 2,435 |
| 128 | ARC | 19,106 | 7,099 | 0.7291 | 2,702 |

![Figure 1](graphs/fig1_buffer_traces.png)

![Figure 2](graphs/fig2_idx_point.png)

![Figure 3](graphs/fig3_range_scan.png)

![Figure 4](graphs/fig4_misses.png)

## 3. Why each policy wins or loses

**LRU** is the baseline and behaves exactly as theory predicts. On zipf_reads it reaches 0.4700 at 32 frames and 0.7232 at 128, because recency is a decent proxy for the skewed hot set. Its weakness is scan pollution: on scan_pollution it scores 0.3400 at both sizes, since each 300-page sequential scan walks through the pool evicting the 30 hot pages, which must then be reloaded - and a bigger pool does not help because the scan (300 pages) exceeds even 128 frames. The same one-hit-wonder problem hurts it on mixed (0.3111 / 0.4500), where scan and cold pages displace reusable ones. On index workloads LRU is respectable but never best (hash 0.6594 / 0.7618; B+tree 0.4926 / 0.7420): the directory/root and upper levels are touched by every operation and stay resident, but leaf pages compete purely on recency with no frequency signal.

**Clock** tracks LRU closely but is consistently a little worse, as expected from a one-bit approximation of recency: zipf_reads 0.4498 / 0.7130, mixed 0.3024 / 0.4353, and the highest write-backs on mixed (331 at 32 frames, 251 at 128, against LRU-2's 162 / 88), because its cruder victim choice evicts dirty pages more often. On scan_pollution it ties LRU exactly (0.3400, identical hits and misses): a scan page gets its reference bit set on load, so the hand gives scan pages a second chance just as it does hot pages, and the hot set is flushed either way. On indexes Clock is again second-worst or near it (B+tree idx_point 0.4733 / 0.7319; idx_range 0.4490 / 0.6726). Its only virtue is cost: one bit per frame and no list maintenance, which matters only if memory for metadata is extremely tight - and even then the hit-ratio loss costs far more page loads than the bits saved.

**LRU-2** is the best policy on every pure buffer trace, by a wide margin. Requiring two accesses before a page is protected filters out one-hit wonders: zipf_reads 0.5718 / 0.7606 (about 10 points above LRU at 32 frames), mixed 0.4140 / 0.5222 with by far the fewest write-backs (162 / 88), and scan_pollution 0.3880 at both sizes, tying ARC - scan pages are seen once, so they are evicted before the twice-seen hot pages and the hot set survives each scan (970 hits vs LRU's 850). But LRU-2 is the worst policy on every index workload, dramatically so on the B+tree: idx_point 0.4157 / 0.5360 and idx_range 0.4008 / 0.5273, some 16-24 points below ARC. The cause is the shape of index access. During the 2,000-insert build phase, internal and leaf pages are touched twice in quick succession (split writes, separator propagation) and then go cold, yet LRU-2 protects them because they have a second access; meanwhile a leaf loaded by a lookup has only one access, so it becomes a preferred victim and is often evicted before the skewed lookup stream reuses it. LRU-2's history, deleted on eviction, cannot distinguish 'touched twice during construction' from 'genuinely hot', and with a height-6 tree generating 36,659 accesses the pool churns through exactly the pages it should keep.

**ARC** is second on the buffer traces (zipf_reads 0.5542 / 0.7410; mixed 0.3955 / 0.5040; tied best on scan_pollution at 0.3880) and first on every index workload (hash idx_point 0.6797 / 0.7721; B+tree idx_point 0.5729 / 0.7758; idx_range 0.5384 / 0.7291). Its ghost lists B1/B2 let it learn whether recency (T1) or frequency (T2) is paying off and adapt the target p accordingly. On scans, ghost hits tell it the evicted hot pages were valuable, so it shifts protection toward T2 and the hot set survives - hence the tie with LRU-2. On indexes it adapts to the two-level structure of the access stream: upper levels and the directory are re-referenced constantly and settle in T2, while one-off leaves cycle through T1 without displacing them; crucially, unlike LRU-2, a page evicted prematurely leaves a ghost entry, so if it is requested again ARC corrects p instead of repeating the mistake. That self-correction is why ARC's margin over LRU-2 grows with tree height and access volume (Figure 2).

## 4. Extendible hash vs B+tree

On idx_point (2,000 inserts, then 4,000 skewed lookups, 3,620 found by both) the two indexes differ mainly in how many page accesses they generate: the hash produces 14,832 accesses (2.47 per operation: directory plus bucket, occasionally split writes) and finishes with 710 buckets at global depth 12, while the B+tree produces 36,659 accesses (6.11 per operation: a root-to-leaf path in a height-6 tree) across 936 nodes. Hit ratios at 128 frames under ARC look similar (hash 0.7721, B+tree 0.7758), but Figure 4 shows why the ratio alone misleads: the B+tree still misses 8,218 times against the hash's 3,380, i.e. about 2.4x as many page loads for the same answers, because every lookup pays for the internal levels even when they hit. The hash is therefore the cheaper point-lookup structure whenever the pool can hold the directory and hot buckets. Only the B+tree, however, can answer range scans: its leaves are linked in key order, so idx_range returns 4,112 keys by walking leaves, whereas hash buckets are scattered by low-order bits and a range query would have to visit every bucket. That ordering is exactly what the analytics client is paying for.

## 5. Recommendations per client

**Edge device (32 frames; zipf_reads + idx_point): ARC with the extendible hash.** LRU-2 wins the trace alone (0.5718 vs ARC 0.5542) but loses the index workload by more (hash 0.6336 vs 0.6797), and the index generates three times as many accesses; combined, ARC+hash serves 12,853 of 19,832 accesses from memory (0.648) against LRU-2+hash's 12,257 (0.618) - roughly 600 fewer page loads on a device where each load is expensive. The cost is metadata: ARC keeps ghost lists of up to 2c page IDs (64 IDs at c = 32, trivial next to 32 frames of pages) and does O(1) list work per access, with more implementation complexity than LRU-2's two timestamps per resident page. At this scale that cost is negligible and the adaptation is worth it.

**Fast-lookup application (128 frames; zipf_reads, mixed, idx_point): ARC with the extendible hash.** Again LRU-2 takes the pure traces (zipf 0.7606, mixed 0.5222) but collapses on the index (hash 0.7042 vs ARC 0.7721; B+tree 0.5360 vs 0.7758), and point lookups are this client's raison d'etre. ARC+hash gives the fewest absolute misses of any combination on idx_point (3,380 at 128 frames; Figure 4) and the best combined hit ratio across the three workloads (0.708 vs LRU-2+hash 0.676). We recommend hash over B+tree despite the B+tree's marginally higher hit ratio under ARC (0.7758 vs 0.7721), because it needs 2.4x fewer page loads for identical answers. Cost: ghost lists up to 256 page IDs and O(1) adaptation per access - irrelevant at 128 frames - in exchange for giving up range scans, which this client does not need.

**Analytics user (128 frames; scan_pollution + idx_range): ARC with the B+tree.** This client needs range scans, which only the B+tree supports, and needs scans not to flush hot pages. ARC ties LRU-2 for best scan resistance (0.3880 vs LRU/Clock 0.3400) and dominates idx_range (0.7291 vs LRU-2 0.5273, LRU 0.6843), because its ghost lists learn to protect the frequently re-referenced upper levels and hot leaves while scan pages cycle through T1. LRU-2, the trace champion, would be a poor choice here despite the scan tie, since the range workload is where it fails worst. Cost: the same bounded ghost-list metadata (<= 2c IDs) and per-access list updates; the real price is the B+tree's access volume (26,205 accesses on idx_range), accepted because ordered leaf traversal is the only way to answer the client's queries.

In short, LRU-2 is the best policy for trace-like, scan-heavy streams with one-hit wonders, and if a future client had no index workload we would recommend it; but all three clients here run indexes, where ARC's adaptivity wins by margins (up to 24 hit-ratio points) that dwarf its small metadata cost. The index choice then follows the query shape: hash for point lookups, B+tree for ranges.

## 6. Limitation

The simulation counts page accesses but ignores time and disk behaviour: every miss costs the same whether it is a random read, a sequential scan read that a real disk or SSD would prefetch cheaply, or a dirty write-back that could be batched and overlapped with computation. Real systems also have concurrent transactions, pinning, and latching, which constrain which pages may be evicted at all. Our rankings are therefore statements about access counts under the stated rules, not predictions of wall-clock latency; a policy that wins on misses (ARC) would very likely still win in practice, but the size of its advantage, and the true cost of write-backs on mixed, can only be measured on real storage.
