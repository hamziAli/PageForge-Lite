#!/usr/bin/env python3
"""Build IEEE two-column report.pdf and report.md from ../results/results.csv."""
import csv
import html
import os
import pathlib
import shutil
import subprocess
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
CSV_PATH = os.path.join(BASE, "..", "results", "results.csv")
with open(CSV_PATH, newline="", encoding="utf-8") as f:
    rows = list(csv.DictReader(f))
for r in rows:
    for k in ("frames", "hits", "misses", "evictions", "writebacks"):
        r[k] = int(r[k])
    r["hit_ratio"] = float(r["hit_ratio"])

POL = ["lru", "clock", "lru2", "arc"]
LBL = {"lru": "LRU", "clock": "Clock", "lru2": "LRU-2", "arc": "ARC"}

TEAM = [
    ("Hamza Ali", "2024203", "u2024203@giki.edu.pk"),
    ("Jazib Shahid", "2024251", "u2024251@giki.edu.pk"),
    ("Faseeh Ansari", "2024172", "u2024172@giki.edu.pk"),
    ("Hanzala Tariq", "2024394", "u2024394@giki.edu.pk"),
]

# Retrieve current git hash if available
try:
    GIT_HASH = subprocess.check_output(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=os.path.join(BASE, ".."),
        text=True,
    ).strip()
except Exception:
    GIT_HASH = "98ec870"


def get(wl, ix, frames, pol):
    return next(
        x for x in rows
        if x["workload"] == wl and x["index"] == ix
        and x["frames"] == frames and x["policy"] == pol
    )


def bold_best_row(wl, ix, frames):
    vals = [get(wl, ix, frames, p)["hit_ratio"] for p in POL]
    best = max(vals)
    cells = []
    for v in vals:
        s = f"{v:.4f}"
        cells.append(f"<b>{s}</b>" if abs(v - best) < 1e-9 else s)
    return cells


def bold_best_row_md(wl, ix, frames):
    vals = [get(wl, ix, frames, p)["hit_ratio"] for p in POL]
    best = max(vals)
    return [f"**{v:.4f}**" if abs(v - best) < 1e-9 else f"{v:.4f}" for v in vals]


ABSTRACT_TEXT = (
    "Database Management Systems (DBMS) hide slow secondary storage behind an in-memory "
    "buffer pool whose efficiency depends on both the page-replacement policy and the index "
    "structure driving page requests. We build PageForge Lite, a trace-driven C++17 simulator "
    "that evaluates four replacement policies—Least Recently Used (LRU), Clock, LRU-2, and "
    "Adaptive Replacement Cache (ARC)—behind one swappable interface alongside two "
    "page-based indexes, extendible hashing and a B+tree. Every index operation emits a stream "
    "of page accesses to the shared pool so eviction and indexing interact without a real disk. "
    "Across 48 experiments at 32 and 128 frames, LRU-2 leads pure traces (hit ratio 0.5718 and "
    "0.7606 on skewed reads; 0.4140 and 0.5222 on mixed traffic) and ties ARC on scan resistance "
    "(0.3880), whereas ARC dominates every index run (up to 0.7758 on B+tree point lookups and "
    "0.7291 on range scans). Hash lookups cost 2.00 accesses versus 6.00 for a height-6 B+tree. "
    "We recommend ARC with extendible hashing for edge and fast-lookup clients, and ARC with a "
    "B+tree for analytics, requiring at most 2c ghost identifiers and constant-time list updates."
)
assert 150 <= len(ABSTRACT_TEXT.split()) <= 200, f"Abstract word count={len(ABSTRACT_TEXT.split())}"

# Compute exact index totals from results.csv
HASH_PT_TOTAL = get("idx_point", "hash", 128, "arc")["hits"] + get("idx_point", "hash", 128, "arc")["misses"]
BTREE_PT_TOTAL = get("idx_point", "btree", 128, "arc")["hits"] + get("idx_point", "btree", 128, "arc")["misses"]
BTREE_RG_TOTAL = get("idx_range", "btree", 128, "arc")["hits"] + get("idx_range", "btree", 128, "arc")["misses"]

# ---------- Build HTML for IEEE 2-column PDF ----------
fig2_uri = pathlib.Path(os.path.join(BASE, "graphs", "ieee_fig2.png")).resolve().as_uri()
fig3_uri = pathlib.Path(os.path.join(BASE, "graphs", "ieee_fig3.png")).resolve().as_uri()
fig4_uri = pathlib.Path(os.path.join(BASE, "graphs", "ieee_fig4.png")).resolve().as_uri()

ARCH_SVG = """
<svg viewBox="0 0 740 165" xmlns="http://www.w3.org/2000/svg" style="width:100%;max-width:680px;height:auto;display:block;margin:0 auto;">
  <defs>
    <marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M 0 1 L 10 5 L 0 9 z" fill="#222"/>
    </marker>
  </defs>
  <rect x="8" y="20" width="132" height="44" rx="4" fill="#f8fafc" stroke="#222" stroke-width="1.2"/>
  <text x="74" y="39" text-anchor="middle" font-family="Times New Roman, serif" font-size="11" font-weight="bold">Trace file (.trace)</text>
  <text x="74" y="54" text-anchor="middle" font-family="Consolas, monospace" font-size="9.5">sim: &lt;page R|W&gt;</text>

  <rect x="8" y="96" width="132" height="48" rx="4" fill="#f8fafc" stroke="#222" stroke-width="1.2"/>
  <text x="74" y="114" text-anchor="middle" font-family="Times New Roman, serif" font-size="11" font-weight="bold">Operations file (.ops)</text>
  <text x="74" y="130" text-anchor="middle" font-family="Consolas, monospace" font-size="9.5">index_sim: I G D S</text>

  <rect x="176" y="92" width="158" height="56" rx="4" fill="#eef4fb" stroke="#222" stroke-width="1.2"/>
  <text x="255" y="111" text-anchor="middle" font-family="Times New Roman, serif" font-size="11" font-weight="bold">Index Layer</text>
  <text x="255" y="126" text-anchor="middle" font-family="Consolas, monospace" font-size="9">ExtendibleHash | BPlusTree</text>
  <text x="255" y="140" text-anchor="middle" font-family="Times New Roman, serif" font-size="9.5">(buckets / nodes = pages)</text>

  <rect x="382" y="4" width="210" height="48" rx="4" fill="#eef7f3" stroke="#222" stroke-width="1.2"/>
  <text x="487" y="21" text-anchor="middle" font-family="Times New Roman, serif" font-size="11" font-weight="bold">ReplacementPolicy Interface</text>
  <text x="487" y="36" text-anchor="middle" font-family="Consolas, monospace" font-size="8.8">Lru | Clock | Lru2 | Arc</text>
  <text x="487" y="47" text-anchor="middle" font-family="Consolas, monospace" font-size="8">OnMiss / Evict / Remove / RecordAccess</text>

  <rect x="382" y="84" width="210" height="62" rx="4" fill="#fff8eb" stroke="#222" stroke-width="1.2"/>
  <text x="487" y="104" text-anchor="middle" font-family="Times New Roman, serif" font-size="11" font-weight="bold">BufferPool Manager</text>
  <text x="487" y="120" text-anchor="middle" font-family="Times New Roman, serif" font-size="9.8">N frames, resident_ set, dirty_ map</text>
  <text x="487" y="135" text-anchor="middle" font-family="Consolas, monospace" font-size="9">Access(page, write)</text>

  <rect x="624" y="88" width="108" height="54" rx="4" fill="#f8fafc" stroke="#222" stroke-width="1.2"/>
  <text x="678" y="107" text-anchor="middle" font-family="Times New Roman, serif" font-size="11" font-weight="bold">Metrics</text>
  <text x="678" y="122" text-anchor="middle" font-family="Times New Roman, serif" font-size="9.5">hits, misses,</text>
  <text x="678" y="135" text-anchor="middle" font-family="Times New Roman, serif" font-size="9.5">evictions, write-backs</text>

  <path d="M 140 42 L 355 42 L 355 96 L 381 96" fill="none" stroke="#222" stroke-width="1.2" marker-end="url(#arr)"/>
  <line x1="140" y1="126" x2="175" y2="126" stroke="#222" stroke-width="1.2" marker-end="url(#arr)"/>
  <line x1="334" y1="126" x2="381" y2="126" stroke="#222" stroke-width="1.2" marker-end="url(#arr)"/>
  <text x="358" y="139" text-anchor="middle" font-family="Times New Roman, serif" font-size="8.5">AccessSink</text>
  <line x1="487" y1="84" x2="487" y2="53" stroke="#222" stroke-width="1.2" marker-end="url(#arr)" marker-start="url(#arr)"/>
  <line x1="592" y1="115" x2="623" y2="115" stroke="#222" stroke-width="1.2" marker-end="url(#arr)"/>
</svg>
"""

author_blocks = "".join(
    f"""<div class="author">
      <div class="aname">{html.escape(name)}</div>
      <div>FCSE, GIK Institute</div>
      <div>Topi, Pakistan</div>
      <div class="aemail">{html.escape(email)}</div>
    </div>"""
    for name, _, email in TEAM
)

# Table VIII rows (12 rows: 6 workload/index x 2 frame counts)
APP_GROUPS = [
    ("zipf_reads", "zipf_reads", "none"),
    ("scan_pollution", "scan_pollution", "none"),
    ("mixed", "mixed", "none"),
    ("idx_point, hash", "idx_point", "hash"),
    ("idx_point, B+tree", "idx_point", "btree"),
    ("idx_range, B+tree", "idx_range", "btree"),
]
app_rows_html = []
app_rows_md = []
for disp, wl, ix in APP_GROUPS:
    for f in (32, 128):
        cells = []
        cells_md = []
        for p in POL:
            r = get(wl, ix, f, p)
            cell = f"{r['hits']:,} / {r['misses']:,} / {r['writebacks']:,} ({r['hit_ratio']:.4f})"
            cells.append(f"<td>{cell}</td>")
            cells_md.append(cell)
        app_rows_html.append(
            f"<tr><td class='left'><code>{html.escape(disp)}</code></td><td>{f}</td>{''.join(cells)}</tr>"
        )
        app_rows_md.append(f"| `{disp}` | {f} | " + " | ".join(cells_md) + " |")

HTML = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>PageForge Lite: A Trace-Driven Study of Buffer Replacement Policies and Index Structures</title>
<style>
  @page {{
    size: letter;
    margin: 14.5mm 14mm 15mm 14mm;
    @top-left {{ content: ""; }}
    @top-center {{ content: ""; }}
    @top-right {{ content: ""; }}
    @bottom-left {{ content: ""; }}
    @bottom-right {{ content: ""; }}
    @bottom-center {{
      content: counter(page);
      font-family: "Times New Roman", Georgia, serif;
      font-size: 9pt;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Times New Roman", Georgia, serif;
    font-size: 9.05pt;
    line-height: 1.21;
    color: #000;
    margin: 0;
  }}
  .paper-header {{
    text-align: center;
    margin-bottom: 4pt;
  }}
  .paper-title {{
    font-size: 16pt;
    font-weight: normal;
    line-height: 1.13;
    margin: 0 0 5pt;
  }}
  .authors-grid {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 6pt;
    margin: 0 auto 5pt;
  }}
  .author {{
    font-size: 8.6pt;
    line-height: 1.2;
  }}
  .author .aname {{
    font-style: italic;
    font-size: 9.4pt;
    margin-bottom: 1pt;
  }}
  .author .aemail {{
    font-style: italic;
  }}
  .paper-date {{
    font-size: 9.2pt;
    margin: 4pt 0 7pt;
  }}
  .two-col {{
    column-count: 2;
    column-gap: 5.5mm;
    column-fill: balance;
    text-align: justify;
    hyphens: auto;
  }}
  .abs {{
    font-size: 8.55pt;
    line-height: 1.22;
    margin: 0 0 5pt;
  }}
  .kw {{
    font-size: 8.55pt;
    line-height: 1.22;
    margin: 0 0 7pt;
  }}
  h2 {{
    font-size: 9.4pt;
    font-weight: normal;
    font-variant: small-caps;
    text-align: center;
    letter-spacing: 0.4px;
    margin: 7pt 0 3.5pt;
    break-after: avoid;
  }}
  h3 {{
    font-size: 9.0pt;
    font-style: italic;
    font-weight: normal;
    margin: 5pt 0 2.5pt;
    break-after: avoid;
  }}
  p {{
    margin: 0 0 3.5pt;
    text-indent: 1em;
  }}
  p.no-indent {{
    text-indent: 0;
  }}
  ul {{
    margin: 2pt 0 4pt 14pt;
    padding: 0;
  }}
  li {{
    margin-bottom: 1.5pt;
  }}
  code {{
    font-family: Consolas, "Courier New", monospace;
    font-size: 8pt;
  }}
  .footnote {{
    border-top: 0.6pt solid #000;
    padding-top: 3pt;
    margin-top: 6pt;
    font-size: 7.8pt;
    line-height: 1.18;
    text-indent: 0;
    break-inside: avoid;
  }}
  .eq {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin: 3.5pt 0;
    font-size: 8.7pt;
    break-inside: avoid;
  }}
  .eq-body {{
    flex: 1;
    text-align: center;
  }}
  .eq-num {{
    margin-left: 6pt;
  }}
  .tbl-box, .fig-box, .alg-box, .lst-box {{
    margin: 5pt 0;
    break-inside: avoid;
  }}
  .cap {{
    text-align: center;
    font-size: 7.8pt;
    line-height: 1.18;
    margin-bottom: 2.5pt;
  }}
  .cap-fig {{
    text-align: justify;
    font-size: 7.9pt;
    line-height: 1.18;
    margin-top: 2.5pt;
  }}
  table.ieee {{
    width: 100%;
    border-collapse: collapse;
    font-size: 7.55pt;
    line-height: 1.16;
    border-top: 1.2pt solid #000;
    border-bottom: 1.2pt solid #000;
  }}
  table.ieee th {{
    border-bottom: 0.7pt solid #000;
    padding: 2pt 3pt;
    text-align: center;
    font-weight: bold;
  }}
  table.ieee td {{
    padding: 1.7pt 3pt;
    text-align: center;
  }}
  table.ieee td.left, table.ieee th.left {{
    text-align: left;
  }}
  table.ieee tr.grp-sep td {{
    border-top: 0.45pt solid #888;
  }}
  .alg-head {{
    border-top: 1.2pt solid #000;
    border-bottom: 0.7pt solid #000;
    padding: 1.8pt 2pt;
    font-size: 8.2pt;
    font-weight: bold;
  }}
  .alg-body {{
    border-bottom: 1.2pt solid #000;
    padding: 2.5pt 2pt;
    font-size: 7.8pt;
    line-height: 1.22;
    font-family: "Times New Roman", Georgia, serif;
  }}
  .alg-line {{ display: block; white-space: pre; font-family: Consolas, monospace; font-size: 7.4pt; }}
  pre.lst {{
    border-top: 0.8pt solid #000;
    border-bottom: 0.8pt solid #000;
    background: #fafafa;
    padding: 3.5pt 4pt;
    margin: 0;
    font-family: Consolas, "Courier New", monospace;
    font-size: 7.25pt;
    line-height: 1.22;
    white-space: pre;
    overflow-x: hidden;
  }}
  .span-all {{
    column-span: all;
    margin: 5pt 0;
    break-inside: avoid;
  }}
  .fig-img {{
    width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
  }}
  ol.refs {{
    margin: 2pt 0 4pt 14pt;
    padding: 0;
    font-size: 7.8pt;
    line-height: 1.18;
  }}
  ol.refs li {{
    margin-bottom: 2.2pt;
    text-align: justify;
  }}
  .page-break {{
    break-before: page;
  }}
</style>
</head>
<body>

<div class="paper-header">
  <div class="paper-title">PageForge Lite: A Trace-Driven Study of Buffer Replacement Policies and Index Structures<sup>*</sup></div>
  <div class="authors-grid">{author_blocks}</div>
  <div class="paper-date">December 21, 2026</div>
</div>

<div class="two-col">

<p class="abs no-indent"><b><i>Abstract</i>&mdash;</b>{html.escape(ABSTRACT_TEXT)}</p>
<p class="kw no-indent"><b><i>Index Terms</i>&mdash;buffer pool, page replacement, LRU-K, ARC, extendible hashing, B+tree, trace-driven simulation</b></p>

<h2>I. Introduction</h2>
<p class="no-indent">Database systems keep persistent data on secondary storage while executing query operators in volatile RAM, and the buffer pool hides that latency gap. Two design choices govern how well the pool performs: which resident page is evicted on a miss when all frames are full, and how data is indexed, since the index dictates the page-access sequence seen by the pool. These choices interact directly: a B+tree concentrates repeated lookups onto a small set of root and upper internal nodes, whereas sequential scans and range traversals touch leaf pages once and risk flushing reusable hot pages out of memory.</p>

<p><i>Problem.</i> We must select a replacement policy and an index structure for three clients with conflicting requirements: an edge device constrained to 32 frames that needs a sensible hit ratio, a fast-lookup application at 128 frames seeking maximum hit ratio and minimal page loads on skewed point reads, and an analytics user at 128 frames whose range queries and long scans must not flush hot pages from cache.</p>

<p><i>Contributions.</i> This paper makes four contributions:</p>
<ul>
  <li>A modular C++17 simulator running LRU, Clock, LRU-2, and ARC behind a single swappable policy interface.</li>
  <li>Page-level extendible hash and B+tree indexes whose bucket and node accesses stream directly into the buffer pool.</li>
  <li>A 48-run experimental evaluation across four workloads and two index configurations at 32 and 128 frames.</li>
  <li>Client-specific recommendations backed by quantitative trade-offs: ARC outperforms LRU-2 by up to 23.98 percentage points on B+tree point lookups (0.7758 vs. 0.5360 at 128 frames) while extendible hashing cuts total misses by 2.43&times;.</li>
</ul>
<p>The rest of the paper is organised as follows: Section II reviews related work, Section III presents the simulator and index designs, Section IV details the experimental setup, Section V reports results, Section VI discusses trade-offs and client recommendations, Section VII examines threats to validity, and Section VIII concludes.</p>

<div class="footnote"><sup>*</sup>Course project report for Advanced DBMS, supervised by Ahsan Shah, Faculty of Computer Science and Engineering, GIK Institute.</div>

<h2>II. Background and Related Work</h2>

<h3>A. Buffer Management</h3>
<p class="no-indent">A database buffer manager partitions memory into fixed-size page frames; a request for a resident page is a hit, whereas a miss loads the page from storage and, when full, selects a victim frame and writes it back if dirty [1]. Production buffer managers also support page pinning so concurrent transactions cannot evict a page while holding a latch or reading its tuples [1]. Because our study replays single-threaded trace and index-operation streams without multi-page transaction lifetimes, pinning is omitted so every resident frame remains eligible for replacement.</p>

<h3>B. Replacement Policies</h3>
<p class="no-indent">Least Recently Used (LRU) evicts the page unreferenced for the longest interval, while Clock approximates LRU using one reference bit per frame and a rotating clock hand [2]. To prevent single-use scans from displacing hot working-set pages, LRU-K orders pages by the backward distance to their <i>K</i>-th most recent reference [3]. Multi-queue policies such as 2Q [4] and ARC [5] separate pages seen once from pages seen at least twice; ARC dynamically tunes the partition target between recency and frequency via ghost lists, whereas CAR adapts the same mechanism on top of a Clock ring [12]. Earlier relational buffer comparisons such as DBMIN [6] similarly showed that scan-aware allocation outperforms global LRU on sequential workloads.</p>

<h3>C. Indexing</h3>
<p class="no-indent">Extendible hashing indexes keys via an in-memory or paged directory indexed by low hash bits, doubling the directory on overflow and splitting only the full bucket [7]. By contrast, B+trees store all data records or keys in ordered, sibling-linked leaves guided by separator keys in balanced internal nodes [8, 9, 13]. While extendible hashing answers exact-match lookups in constant directory-plus-bucket hops, a B+tree traverses a root-to-leaf path proportional to tree height to support ordered range queries.</p>

<h3>D. Trace-Driven Evaluation and Workloads</h3>
<p class="no-indent">Buffer policies are standardly evaluated using recorded access traces modeled with Zipfian popularity skew [11] and working-set locality [10], where a compact hot set accounts for most hits. In our benchmarks, <code>zipf_reads.trace</code>, the skewed rounds of <code>mixed.trace</code>, the 30-page hot phase of <code>scan_pollution.trace</code>, and the 90% Zipf-skewed lookups in <code>idx_point.ops</code> and <code>idx_range.ops</code> follow this working-set and Zipf model, interleaved with unskewed sequential scans.</p>

<h2>III. Design of the Simulator</h2>

<h3>A. Simulation Model and Assumptions</h3>
<p class="no-indent">Pages are modeled strictly as integer identifiers without payload bytes. The buffer pool tracks only resident page IDs and per-page dirty flags. A write access (<code>W</code>) marks the page dirty either on a hit or upon loading after a miss; evicting a dirty page increments the write-back counter and clears its dirty flag. Pages remaining resident at the end of a run are not flushed or counted. Wall-clock time, disk seek/transfer latency, prefetching, and concurrency are omitted. Edge cases resolved by the implementation include returning a <code>0.0000</code> hit ratio for empty traces, enforcing pool size <i>N</i> &ge; 1, excluding initial index startup pages from access counts, masking negative hash keys via unsigned two's-complement bits, and allowing range scans to traverse empty lazy-deleted leaves.</p>

<h3>B. Buffer Pool Manager</h3>
<p class="no-indent">Fig. 1 illustrates the end-to-end architecture connecting <code>sim</code> and <code>index_sim</code> through <code>AccessSink</code> into <code>BufferPool</code> and the four swappable policies. Algorithm 1 shows the shared access loop executed for every page request regardless of policy, while Listing 1 shows the <code>ReplacementPolicy</code> abstract base class. An optional <code>OnMiss(p)</code> hook (a no-op for LRU, Clock, and LRU-2) notifies ARC of the incoming missed page prior to <code>Evict()</code> so ghost-list lookup and parameter adaptation precede victim selection without changing the pool loop.</p>

<div class="alg-box">
  <div class="alg-head">Algorithm 1 Buffer pool access of page <i>p</i> with operation <i>o</i></div>
  <div class="alg-body">
    <span class="alg-line"> 1: <b>if</b> <i>p</i> is resident <b>then</b></span>
    <span class="alg-line"> 2:     <i>H</i> &larr; <i>H</i> + 1; RecordAccess(<i>p</i>)</span>
    <span class="alg-line"> 3: <b>else</b></span>
    <span class="alg-line"> 4:     <i>M</i> &larr; <i>M</i> + 1; OnMiss(<i>p</i>)</span>
    <span class="alg-line"> 5:     <b>if</b> Size() &ge; <i>N</i> <b>then</b></span>
    <span class="alg-line"> 6:         <i>v</i> &larr; Evict(); <i>E</i> &larr; <i>E</i> + 1</span>
    <span class="alg-line"> 7:         <b>if</b> <i>v</i> is dirty <b>then</b> <i>W</i> &larr; <i>W</i> + 1; clear dirty(<i>v</i>)</span>
    <span class="alg-line"> 8:         Remove(<i>v</i>)</span>
    <span class="alg-line"> 9:     <b>end if</b></span>
    <span class="alg-line">10:     load <i>p</i>; RecordAccess(<i>p</i>)</span>
    <span class="alg-line">11: <b>end if</b></span>
    <span class="alg-line">12: <b>if</b> <i>o</i> = W <b>then</b> mark <i>p</i> dirty</span>
  </div>
</div>

<div class="lst-box">
  <div class="cap">Listing 1: Policy interface in <code>src/policy.h</code>.</div>
  <pre class="lst">class ReplacementPolicy {{
public:
    virtual void RecordAccess(int page) = 0;
    virtual int Evict() = 0;        // pool is full
    virtual void Remove(int page) = 0;
    virtual std::size_t Size() const = 0;
    virtual void OnMiss(int /*page*/) {{}} // ARC hook
    virtual ~ReplacementPolicy() = default;
}};</pre>
</div>

<div class="span-all">
  {ARCH_SVG}
  <div class="cap-fig"><b>Figure 1.</b> Architecture of PageForge Lite matching our C++ class structure. Trace accesses in <code>sim</code> and index page touches via <code>AccessSink</code> in <code>index_sim</code> feed the shared <code>BufferPool</code> loop, which delegates eviction and tracking through <code>ReplacementPolicy</code>.</div>
</div>

<h3>C. Replacement Policies</h3>
<p class="no-indent">Table I summarizes the time/space complexity and data structures of all four implemented policies. Exact rules and tie-breaks are as follows:</p>
<ul>
  <li><b>LRU:</b> Maintains an LRU-to-MRU doubly linked list and hash map; every hit or load moves the page to the MRU tail, and eviction removes the LRU head.</li>
  <li><b>Clock:</b> Maintains an <i>N</i>-frame circular ring with reference bits and hand initially at frame <code>0</code>. Free frames fill sequentially <code>0, 1, ..., N-1</code>; hits and loads set bit <code>1</code>. Eviction sweeps the hand, clearing <code>1 &rarr; 0</code> until finding <code>0</code>; the incoming page occupies that freed frame and the hand advances one step past it.</li>
  <li><b>LRU-2:</b> Uses a strictly monotonic access counter (0-based trace index) storing up to two timestamps per resident page. Pages with fewer than two accesses are evicted before multi-access pages (earliest first access first); otherwise the oldest second-most-recent timestamp wins. Because timestamps are unique, tie-breaking is strictly deterministic, and history is erased on eviction.</li>
  <li><b>ARC:</b> Keeps resident lists <i>T</i><sub>1</sub>, <i>T</i><sub>2</sub> and ghost lists <i>B</i><sub>1</sub>, <i>B</i><sub>2</sub> with real-valued target <i>p</i> = 0.0 initially, adapted on ghost hits by:
    <div class="eq"><div class="eq-body"><i>B</i><sub>1</sub> hit: <i>p</i> &larr; min(<i>c</i>, <i>p</i> + max(|<i>B</i><sub>2</sub>| / |<i>B</i><sub>1</sub>|, 1)),</div><div class="eq-num">(1)</div></div>
    <div class="eq"><div class="eq-body"><i>B</i><sub>2</sub> hit: <i>p</i> &larr; max(0, <i>p</i> &minus; max(|<i>B</i><sub>1</sub>| / |<i>B</i><sub>2</sub>|, 1)),</div><div class="eq-num">(2)</div></div>
    where <i>c</i> = <i>N</i>. In Case IV when |<i>T</i><sub>1</sub>| + |<i>B</i><sub>1</sub>| = <i>c</i> and <i>B</i><sub>1</sub> is empty (|<i>T</i><sub>1</sub>| = <i>c</i>), the LRU page of <i>T</i><sub>1</sub> is dropped without entering <i>B</i><sub>1</sub> and counted as one eviction; every move from <i>T</i><sub>1</sub> or <i>T</i><sub>2</sub> into <i>B</i><sub>1</sub> or <i>B</i><sub>2</sub> likewise counts as one eviction (deleting a ghost entry does not). On <i>B</i><sub>2</sub> hits, |<i>T</i><sub>1</sub>| = <i>p</i> is checked within 10<sup>&minus;9</sup> tolerance, and <code>REPLACE</code> falls back to <i>T</i><sub>1</sub> if <i>T</i><sub>2</sub> is empty.</li>
</ul>

<div class="tbl-box">
  <div class="cap">TABLE I<br/>COST AND DATA STRUCTURES OF THE FOUR POLICIES</div>
  <table class="ieee">
    <thead>
      <tr><th class="left">Policy</th><th>Time / access</th><th>Extra memory</th><th class="left">Data structures used</th></tr>
    </thead>
    <tbody>
      <tr><td class="left">LRU</td><td><i>O</i>(1)</td><td>list links + map</td><td class="left"><code>std::list</code> + <code>unordered_map</code></td></tr>
      <tr><td class="left">Clock</td><td><i>O</i>(1) amort.</td><td>1 bit / frame</td><td class="left"><code>vector</code> ring &amp; ref + <code>hand_</code></td></tr>
      <tr><td class="left">LRU-2</td><td><i>O</i>(<i>N</i>)</td><td>2 timestamps / page</td><td class="left"><code>unordered_map</code> + 2-slot vector</td></tr>
      <tr><td class="left">ARC</td><td><i>O</i>(1)</td><td>up to 2<i>N</i> IDs</td><td class="left">4 <code>std::list</code> + pos/owner maps</td></tr>
    </tbody>
  </table>
</div>

<h3>D. Extendible Hash Index</h3>
<p class="no-indent">The directory occupies page <code>0</code> (initially global depth <i>g</i> = 1 pointing to buckets on pages <code>1</code> and <code>2</code> with local depth 1; next page ID <code>3</code>). Each bucket holds 4 keys using <i>h</i>(<i>k</i>) = <i>k</i> masked by the low <i>g</i> bits. Lookups emit <code>0 R</code> then <code>bucket R</code>. Inserts emit <code>0 R</code>; if room exists or the key is present, they emit <code>bucket W</code>. Otherwise, if local depth equals <i>g</i>, the directory doubles first; keys with bit <i>local_depth</i> = 1 move to a newly allocated bucket, directory pointers update, both local depths increment, and the split emits <code>old W</code>, <code>new W</code>, <code>0 W</code> before retrying from <code>0 R</code>. Deletes emit <code>0 R</code> and <code>bucket W</code> if found (else <code>bucket R</code>) without merging.</p>

<p><i>Worked split example (<code>idx_tiny_hash.ops</code>):</i> After inserting <code>4, 8, 12, 16</code> into bucket <code>1</code> (all share low 2 bits <code>00</code>), inserting <code>20</code> triggers a cascading split: (i) local depth 1 = <i>g</i> doubles <i>g</i> &rarr; 2 and allocates bucket <code>3</code>, yet bit 1 is 0 for all four keys so all stay in bucket <code>1</code> (<code>1 W, 3 W, 0 W</code>); (ii) retrying from <code>0 R</code> finds bucket <code>1</code> still full at depth 2 = <i>g</i>, doubling <i>g</i> &rarr; 3, allocating bucket <code>4</code>, and moving <code>{4, 12}</code> (bit 2 = 1) out of bucket <code>1</code> (<code>1 W, 4 W, 0 W</code>); (iii) retrying from <code>0 R</code> finally inserts <code>20</code> into bucket <code>4</code> (<code>4 W</code>).</p>

<h3>E. B+tree Index</h3>
<p class="no-indent">Each node is one page holding at most 4 keys; the tree starts as an empty root leaf on page <code>1</code> (next ID <code>2</code>). Internal routing counts keys &le; <i>k</i>, sending duplicates to the right child. Lookups emit <code>R</code> along root-to-leaf paths. Inserts emit <code>R</code> on internal nodes and <code>W</code> on the leaf; a 5-key leaf splits 3/2 (allocating <code>new_leaf W</code>) and copies the right leaf's first key upward. Each ancestor receives <code>W</code>; a 5-key internal node pushes its middle key upward (2 / mid / 2) and allocates <code>new_node W</code>, creating <code>new_root W</code> last if the root splits. Leaves form a linked list via <code>next_leaf</code> for range scans; deletes are lazy (<code>W</code> leaf if found, else <code>R</code>) without borrowing or merging. On the large workloads (<code>idx_point.ops</code> and <code>idx_range.ops</code>), the tree grows to <b>height 6</b> across 936 nodes.</p>

<h3>F. Coupling the Index to the Buffer Pool</h3>
<p class="no-indent">Every index page touch streams as an <code>R</code> or <code>W</code> access to the buffer pool. Point lookups without splits incur fixed index-layer costs:
  <div class="eq"><div class="eq-body"><i>A</i><sub>hash</sub> = 2, &nbsp;&nbsp;&nbsp;&nbsp; <i>A</i><sub>B+tree</sub> = <i>h</i>,</div><div class="eq-num">(3)</div></div>
where <i>h</i> is tree height. Whether those touches result in memory hits or disk loads depends on the buffer pool size and replacement policy keeping the directory or upper B+tree levels resident.</p>

<h2>IV. Experimental Setup</h2>

<h3>A. Workloads</h3>
<p class="no-indent">Table II summarizes the eight instructor-supplied workload files generated with fixed seeds. Pure buffer traces separate specific behaviors: <code>zipf_reads</code> isolates skewed-popularity caching, <code>scan_pollution</code> tests whether 300-page sequential scans flush a 30-page hot set across 5 rounds, and <code>mixed</code> adds 10% writes (dirty write-backs) interleaved with 60-page scans across 25 rounds. Index workloads separate point-lookup efficiency (<code>idx_point</code>: 2,000 random inserts then 4,000 lookups, 90% Zipf-skewed) from range-scan resistance (<code>idx_range</code>: 2,000 inserts then 20 rounds of 100 lookups plus a ~200-key scan).</p>

<div class="tbl-box">
  <div class="cap">TABLE II<br/>WORKLOADS USED IN THE EXPERIMENTS</div>
  <table class="ieee">
    <thead>
      <tr><th class="left">File</th><th>Accesses/ops</th><th>Pages</th><th class="left">Models</th></tr>
    </thead>
    <tbody>
      <tr><td class="left"><code>tiny.trace</code></td><td>24</td><td>7</td><td class="left">Hand-checkable trace (4 writes)</td></tr>
      <tr><td class="left"><code>zipf_reads.trace</code></td><td>5,000</td><td>459</td><td class="left">Skewed point reads (no writes)</td></tr>
      <tr><td class="left"><code>scan_pollution.trace</code></td><td>2,500</td><td>330</td><td class="left">5 rounds: 30 hot + 300-page scan</td></tr>
      <tr><td class="left"><code>mixed.trace</code></td><td>5,500</td><td>857</td><td class="left">25 rounds: Zipf (10% W) + 60-page scan</td></tr>
      <tr><td class="left"><code>idx_tiny_hash.ops</code></td><td>11</td><td>&ndash;</td><td class="left">Cascading hash split check</td></tr>
      <tr><td class="left"><code>idx_tiny_btree.ops</code></td><td>21</td><td>&ndash;</td><td class="left">B+tree splits, scan, lazy delete</td></tr>
      <tr><td class="left"><code>idx_point.ops</code></td><td>6,000</td><td>&ndash;</td><td class="left">2,000 inserts + 4,000 lookups</td></tr>
      <tr><td class="left"><code>idx_range.ops</code></td><td>4,020</td><td>&ndash;</td><td class="left">2,000 inserts + 20&times;(100 G + 1 S)</td></tr>
    </tbody>
  </table>
</div>

<h3>B. Metrics and Run Matrix</h3>
<p class="no-indent">For hits <i>H</i>, misses <i>M</i>, evictions <i>E</i>, and dirty write-backs <i>W</i>, we report hit ratio and write-back rate:
  <div class="eq"><div class="eq-body">hit ratio = <i>H</i> / (<i>H</i> + <i>M</i>), &nbsp;&nbsp;&nbsp;&nbsp; write-back rate = <i>W</i> / (<i>H</i> + <i>M</i>),</div><div class="eq-num">(4)</div></div>
alongside structural statistics (global depth, buckets, height, nodes, splits, and accesses per operation). We execute the full 48-run matrix—four policies &times; two frame counts (32 and 128) &times; six workload-index pairs—representing constrained edge devices (32 frames) and server-class lookup/analytics clients (128 frames).</p>

<h3>C. Implementation, Validation and Reproducibility</h3>
<p class="no-indent">The simulator uses C++17, the STL, and a GoogleTest-compatible suite in <code>tests/tests.cpp</code> (15 unit and invariant tests) built via <code>CMakeLists.txt</code>. Binaries were compiled cleanly with <code>-Wall -Wextra -Wpedantic</code> on MSYS2 GCC 14.2.0 (Windows) and verified clean under AddressSanitizer and UndefinedBehaviorSanitizer (<code>-fsanitize=address,undefined -g -O1</code>) in WSL Ubuntu-24.04 across all 15 tests and all 48 workloads. All runs are scripted in <code>run_experiments.sh</code> (Appendix B) from repository <code>https://github.com/hamziAli/PageForge-Lite</code> (commit <code>{html.escape(GIT_HASH)}</code> prior to report formatting).</p>

<h2>V. Results</h2>

<h3>A. Validation on the Tiny Traces</h3>
<p class="no-indent">Table III confirms that all four policies reproduce the reference counts on <code>tiny.trace</code> at 3 frames exactly. Likewise, running <code>index_sim --dump</code> matches the instructor's expected page-access sequences line by line, yielding structure lines <code>hash,3,4,2,2,1,30</code> and <code>btree,3,9,5,1,1,8,56</code>.</p>

<div class="tbl-box">
  <div class="cap">TABLE III<br/>VALIDATION ON <code>tiny.trace</code>, 3 FRAMES (H / M / E / WB)</div>
  <table class="ieee">
    <thead>
      <tr><th class="left">Policy</th><th>Expected</th><th>Ours</th><th>Match</th></tr>
    </thead>
    <tbody>
      <tr><td class="left">LRU</td><td>4 / 20 / 17 / 4</td><td>4 / 20 / 17 / 4</td><td>Exact (0.1667)</td></tr>
      <tr><td class="left">Clock</td><td>3 / 21 / 18 / 4</td><td>3 / 21 / 18 / 4</td><td>Exact (0.1250)</td></tr>
      <tr><td class="left">LRU-2</td><td>9 / 15 / 12 / 3</td><td>9 / 15 / 12 / 3</td><td>Exact (0.3750)</td></tr>
      <tr><td class="left">ARC</td><td>6 / 18 / 15 / 4</td><td>6 / 18 / 15 / 4</td><td>Exact (0.2500)</td></tr>
    </tbody>
  </table>
</div>

<h3>B. Buffer Pool Results</h3>
<p class="no-indent">Table IV lists the pure-trace hit ratios across all 24 runs, and Fig. 2 compares the four policies at 128 frames. LRU-2 wins every pure buffer trace—leading LRU by 10.18 percentage points on 32-frame <code>zipf_reads</code> and 10.29 points on 32-frame <code>mixed</code>—while Clock consistently trails LRU slightly. On <code>scan_pollution</code>, hit ratios remain invariant between 32 and 128 frames because the 300-page scan exceeds both pool capacities while the 30 hot pages fit inside 32 frames, leaving LRU and Clock tied at 0.3400 behind LRU-2 and ARC at 0.3880.</p>

<div class="tbl-box">
  <div class="cap">TABLE IV<br/>HIT RATIO BY POLICY AND WORKLOAD (BEST IN BOLD)</div>
  <table class="ieee">
    <thead>
      <tr><th class="left">Trace</th><th>Frames</th><th>LRU</th><th>Clock</th><th>LRU-2</th><th>ARC</th></tr>
    </thead>
    <tbody>
      <tr><td class="left" rowspan="2"><code>zipf_reads</code></td><td>32</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('zipf_reads','none',32))}</tr>
      <tr><td>128</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('zipf_reads','none',128))}</tr>
      <tr class="grp-sep"><td class="left" rowspan="2"><code>scan_pollution</code></td><td>32</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('scan_pollution','none',32))}</tr>
      <tr><td>128</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('scan_pollution','none',128))}</tr>
      <tr class="grp-sep"><td class="left" rowspan="2"><code>mixed</code></td><td>32</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('mixed','none',32))}</tr>
      <tr><td>128</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('mixed','none',128))}</tr>
    </tbody>
  </table>
</div>

<div class="fig-box">
  <img class="fig-img" src="{fig2_uri}" alt="Figure 2"/>
  <div class="cap-fig"><b>Figure 2.</b> Hit ratio by policy at 128 frames on the three pure buffer traces. LRU-2 achieves the highest hit ratio across all three traces, and LRU-2 ties ARC on <code>scan_pollution</code>.</div>
</div>

<h3>C. Index Structure</h3>
<p class="no-indent">Table V summarizes the final index shapes produced by <code>idx_point.ops</code> (2,000 inserts followed by 4,000 point lookups, 3,620 found by both structures). Extendible hashing expands to global depth 12 with 710 buckets (708 splits, 11 doublings) and generates {HASH_PT_TOTAL:,} total accesses (6,832 during inserts plus exactly 8,000 during lookups, matching Eq. (3)'s 2.00 accesses/lookup and 2.47 overall accesses/op). The B+tree grows to height 6 across 936 nodes (681 leaf splits, 249 internal splits) and emits {BTREE_PT_TOTAL:,} accesses (12,659 during inserts plus 24,000 during lookups, matching Eq. (3)'s 6.00 accesses/lookup and 6.11 overall accesses/op).</p>

<div class="tbl-box">
  <div class="cap">TABLE V<br/>INDEX STRUCTURE AFTER <code>idx_point.ops</code></div>
  <table class="ieee">
    <thead>
      <tr><th class="left">Index</th><th class="left">Measure</th><th>Value</th></tr>
    </thead>
    <tbody>
      <tr><td class="left" rowspan="4">Hash</td><td class="left">global depth</td><td>12</td></tr>
      <tr><td class="left">buckets</td><td>710</td></tr>
      <tr><td class="left">splits / doublings</td><td>708 / 11</td></tr>
      <tr><td class="left">accesses / lookup (overall / op)</td><td>2.00 (2.47)</td></tr>
      <tr class="grp-sep"><td class="left" rowspan="4">B+tree</td><td class="left">height</td><td>6</td></tr>
      <tr><td class="left">nodes</td><td>936</td></tr>
      <tr><td class="left">leaf / internal splits</td><td>681 / 249</td></tr>
      <tr><td class="left">accesses / lookup (overall / op)</td><td>6.00 (6.11)</td></tr>
    </tbody>
  </table>
</div>

<h3>D. Indexes Through the Buffer Pool</h3>
<p class="no-indent">Table VI reports hit ratios across all 24 index runs, Fig. 3 contrasts Hash and B+tree on <code>idx_point</code> at 128 frames, and Fig. 4 shows the effect of buffer size on <code>idx_range</code>. The B+tree root and upper internal levels stay hot in memory across every operation, but ARC protects them best (0.7758 on <code>idx_point</code> and 0.7291 on <code>idx_range</code> at 128 frames), whereas LRU-2 suffers a severe 23.98-point drop on <code>idx_point</code> and 20.18-point drop on <code>idx_range</code>. Sequential leaf hops during <code>idx_range</code>'s 20 scans (returning 4,112 keys across {BTREE_RG_TOTAL:,} total accesses) introduce cold one-pass leaf touches that displace hot leaves under LRU and Clock while ARC isolates them in <i>T</i><sub>1</sub>.</p>

<div class="tbl-box">
  <div class="cap">TABLE VI<br/>HIT RATIO OF INDEX WORKLOADS (BEST IN BOLD)</div>
  <table class="ieee">
    <thead>
      <tr><th class="left">Index / workload</th><th>Frames</th><th>LRU</th><th>Clock</th><th>LRU-2</th><th>ARC</th></tr>
    </thead>
    <tbody>
      <tr><td class="left" rowspan="2">Hash, <code>idx_point</code></td><td>32</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('idx_point','hash',32))}</tr>
      <tr><td>128</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('idx_point','hash',128))}</tr>
      <tr class="grp-sep"><td class="left" rowspan="2">B+tree, <code>idx_point</code></td><td>32</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('idx_point','btree',32))}</tr>
      <tr><td>128</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('idx_point','btree',128))}</tr>
      <tr class="grp-sep"><td class="left" rowspan="2">B+tree, <code>idx_range</code></td><td>32</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('idx_range','btree',32))}</tr>
      <tr><td>128</td>{''.join(f'<td>{c}</td>' for c in bold_best_row('idx_range','btree',128))}</tr>
    </tbody>
  </table>
</div>

<div class="fig-box">
  <img class="fig-img" src="{fig3_uri}" alt="Figure 3"/>
  <div class="cap-fig"><b>Figure 3.</b> Hash against B+tree hit ratios on <code>idx_point</code> at 128 frames. ARC leads both indexes, while LRU-2 collapses on the height-6 B+tree.</div>
</div>

<div class="fig-box">
  <img class="fig-img" src="{fig4_uri}" alt="Figure 4"/>
  <div class="cap-fig"><b>Figure 4.</b> B+tree hit ratios on <code>idx_range</code> at 32 and 128 frames. Increasing frames from 32 to 128 lifts ARC by 19.07 percentage points (0.5384 to 0.7291).</div>
</div>

<h2>VI. Discussion and Recommendations</h2>

<h3>A. Why Each Policy Wins or Loses</h3>
<p class="no-indent"><b>LRU and Clock.</b> Both rely purely on recency and lose to scan pollution: in round 1 of <code>scan_pollution</code>, 30 hot pages load (30 misses, 170 hits), and the subsequent 300-page scan evicts all 30 hot pages. Across rounds 2&ndash;5, all 30 hot pages are evicted and reloaded four additional times (120 extra misses, yielding 850 hits vs. 970 for LRU-2 and ARC). Clock trails LRU slightly across skewed and mixed traces (and yields the highest write-backs on 32-frame <code>mixed</code>, 331 vs. LRU-2's 162) because its 1-bit second chance blurs exact recency order.</p>

<p><b>LRU-2.</b> Requiring two references before promoting a page filters out single-pass scan pages, delivering the best pure-trace hit ratios and halving dirty write-backs on <code>mixed</code> (88 vs. LRU's 205 at 128 frames). Its cost is two timestamps per resident page and an <i>O</i>(<i>N</i>) victim scan in our implementation. However, LRU-2 fails worst on indexes because 2,000 insert splits touch construction pages twice in rapid succession, pinning cold build pages above newly loaded single-access lookup leaves, and deleting history on eviction prevents self-correction.</p>

<p><b>ARC.</b> On <code>scan_pollution</code>, the 30 hot pages earn two accesses in round 1 and settle in <i>T</i><sub>2</sub> while <i>p</i> = 0.0; subsequent 300-page scans churn through <i>T</i><sub>1</sub> and <i>B</i><sub>1</sub> because |<i>T</i><sub>1</sub>| &gt; <i>p</i> holds throughout, leaving all 30 hot pages untouched in <i>T</i><sub>2</sub> (0 post-round-1 hot evictions). On index workloads, ghost lists <i>B</i><sub>1</sub> and <i>B</i><sub>2</sub> detect prematurely evicted hot leaves and adapt <i>p</i> dynamically, keeping the directory and upper B+tree levels protected in <i>T</i><sub>2</sub> while cycling cold leaves through <i>T</i><sub>1</sub>.</p>

<h3>B. Hash Against B+tree</h3>
<p class="no-indent">Although ARC achieves nearly identical hit ratios at 128 frames on <code>idx_point</code> (0.7721 for Hash vs. 0.7758 for B+tree), total miss counts differ sharply: Hash incurs only 3,380 misses against B+tree's 8,218 (2.43&times; more disk loads) because B+tree touches 936 pages across 6 levels (6.11 accesses/op) versus Hash's 711 pages across 2 levels (2.47 accesses/op). Conversely, only the B+tree answers <code>idx_range</code> because its leaves are key-ordered and linked; extendible hashing distributes keys by low bits and would require scanning all 710 buckets.</p>

<h3>C. Recommendation for Each Client</h3>
<p class="no-indent">Table VII summarizes our recommendations for all three clients, balancing hit ratio, absolute page loads, metadata RAM, and CPU work.</p>

<div class="tbl-box">
  <div class="cap">TABLE VII<br/>RECOMMENDED POLICY AND INDEX PER CLIENT</div>
  <table class="ieee">
    <thead>
      <tr><th class="left">Client</th><th>Frames</th><th>Policy</th><th class="left">Index</th><th class="left">Key evidence</th></tr>
    </thead>
    <tbody>
      <tr><td class="left">Edge device</td><td>32</td><td>ARC</td><td class="left">Hash</td><td class="left">12,853/19,832 hits (0.648); &minus;596 misses</td></tr>
      <tr><td class="left">Fast-lookup app</td><td>128</td><td>ARC</td><td class="left">Hash</td><td class="left">3,380 misses (2.43&times; fewer vs B+tree)</td></tr>
      <tr><td class="left">Analytics user</td><td>128</td><td>ARC</td><td class="left">B+tree</td><td class="left">0.7291 range; 0.3880 scan resist.</td></tr>
    </tbody>
  </table>
</div>

<p><b>Edge device (32 frames; <code>zipf_reads</code> + <code>idx_point</code>): ARC + Extendible Hash.</b> Although LRU-2 leads <code>zipf_reads</code> (0.5718 vs. 0.5542), ARC beats LRU-2 on 32-frame Hash (0.6797 vs. 0.6336) over a 3&times; larger stream, yielding 12,853 combined hits out of 19,832 accesses (0.648) vs. 12,257 (0.618)&mdash;596 fewer page loads. Memory cost is at most 2<i>c</i> = 64 ghost IDs, with <i>O</i>(1) list and map updates per access.</p>

<p><b>Fast-lookup application (128 frames; <code>zipf_reads</code>, <code>mixed</code>, <code>idx_point</code>): ARC + Extendible Hash.</b> ARC+Hash achieves the lowest index miss count (3,380 vs. B+tree 8,218) and highest combined hit ratio across all three workloads (17,929/25,332 = 0.708 vs. LRU-2+Hash's 0.676). Metadata cost is at most 256 ghost IDs and <i>O</i>(1) work per access, trading away range-query support that this client does not need.</p>

<p><b>Analytics user (128 frames; <code>scan_pollution</code> + <code>idx_range</code>): ARC + B+tree.</b> Only the B+tree answers range queries (4,112 keys), and ARC combines top scan resistance (0.3880) with the highest <code>idx_range</code> hit ratio (0.7291 vs. LRU-2's 0.5273), keeping upper tree nodes in <i>T</i><sub>2</sub> for at most 256 ghost IDs and <i>O</i>(1) per-access list maintenance.</p>

<h2>VII. Threats to Validity and Limitations</h2>
<p class="no-indent">The simulator ignores storage latency and CPU execution time, treating random reads, prefetched sequential scans, and batched dirty write-backs identically. Traces are synthetic and short (2,500&ndash;6,000 operations), and index nodes hold only 4 keys with lazy deletion and single-threaded execution (no latching or pinning). Specific to our implementation, <code>Lru2Policy::Evict()</code> performs an <i>O</i>(<i>N</i>) scan over resident history rather than an <i>O</i>(log <i>N</i>) heap; while negligible at <i>N</i> &le; 128, large multi-gigabyte pools would suffer CPU overhead. Likewise, realistic 4&ndash;8 KB B+tree pages hold hundreds of keys, shrinking tree height from 6 to ~3 and narrowing the lookup-access gap against extendible hashing.</p>

<h2>VIII. Conclusion and Future Work</h2>
<p class="no-indent">We built PageForge Lite, a C++17 buffer-pool and index simulator unifying four replacement policies and two paged indexes behind one policy interface. Across 48 experiments, LRU-2 led pure traces while ARC dominated every index run by up to 23.98 percentage points, motivating ARC + Extendible Hash for edge and fast-lookup clients and ARC + B+tree for analytics. Future work will extend the simulator with concurrent page pinning, realistic larger B+tree fan-outs, and calibrated SSD latency modeling.</p>

<h2>Author Contributions</h2>
<p class="no-indent"><b>Hamza Ali (2024203):</b> Part 1, simulator core and LRU. <b>Jazib Shahid (2024251):</b> Part 2, Clock, LRU-2, and ARC. <b>Faseeh Ansari (2024172):</b> Part 3, extendible hash index. <b>Hanzala Tariq (2024394):</b> Part 4, B+tree index. <b>All authors:</b> 48-run experiments, validation, and report.</p>

<h2>Acknowledgment</h2>
<p class="no-indent">The authors thank Ahsan Shah for the project design and the supplied trace and operation files.</p>

<h2>References</h2>
<ol class="refs">
  <li>W. Effelsberg and T. H&auml;rder, &ldquo;Principles of database buffer management,&rdquo; <i>ACM Trans. Database Syst.</i>, vol. 9, no. 4, pp. 560&ndash;595, 1984.</li>
  <li>F. J. Corbat&oacute;, &ldquo;A paging experiment with the Multics system,&rdquo; in <i>In Honor of Philip M. Morse</i>, MIT Press, 1969, pp. 217&ndash;228.</li>
  <li>E. J. O&rsquo;Neil, P. E. O&rsquo;Neil, and G. Weikum, &ldquo;The LRU-K page replacement algorithm for database disk buffering,&rdquo; in <i>Proc. ACM SIGMOD</i>, 1993, pp. 297&ndash;306.</li>
  <li>T. Johnson and D. Shasha, &ldquo;2Q: A low overhead high performance buffer management replacement algorithm,&rdquo; in <i>Proc. VLDB</i>, 1994, pp. 439&ndash;450.</li>
  <li>N. Megiddo and D. S. Modha, &ldquo;ARC: A self-tuning, low overhead replacement cache,&rdquo; in <i>Proc. USENIX FAST</i>, 2003, pp. 115&ndash;130.</li>
  <li>H.-T. Chou and D. J. DeWitt, &ldquo;An evaluation of buffer management strategies for relational database systems,&rdquo; in <i>Proc. VLDB</i>, 1985, pp. 127&ndash;141.</li>
  <li>R. Fagin, J. Nievergelt, N. Pippenger, and H. R. Strong, &ldquo;Extendible hashing&mdash;a fast access method for dynamic files,&rdquo; <i>ACM Trans. Database Syst.</i>, vol. 4, no. 3, pp. 315&ndash;344, 1979.</li>
  <li>R. Bayer and E. McCreight, &ldquo;Organization and maintenance of large ordered indexes,&rdquo; <i>Acta Informatica</i>, vol. 1, no. 3, pp. 173&ndash;189, 1972.</li>
  <li>D. Comer, &ldquo;The ubiquitous B-tree,&rdquo; <i>ACM Comput. Surv.</i>, vol. 11, no. 2, pp. 121&ndash;137, 1979.</li>
  <li>P. J. Denning, &ldquo;The working set model for program behavior,&rdquo; <i>Commun. ACM</i>, vol. 11, no. 5, pp. 323&ndash;333, 1968.</li>
  <li>G. K. Zipf, <i>Human Behavior and the Principle of Least Effort</i>. Addison-Wesley, 1949.</li>
  <li>S. Bansal and D. S. Modha, &ldquo;CAR: Clock with adaptive replacement,&rdquo; in <i>Proc. USENIX FAST</i>, 2004, pp. 187&ndash;200.</li>
  <li>G. Graefe, &ldquo;Modern B-tree techniques,&rdquo; <i>Foundations and Trends in Databases</i>, vol. 3, no. 4, pp. 203&ndash;402, 2011.</li>
</ol>

<div class="page-break"></div>

<div class="span-all">
  <h2 style="margin-top:0;">Appendix A. Complete Results of the 48 Runs</h2>
  <p class="no-indent" style="font-size:8.4pt;margin-bottom:4pt;">Table VIII reports hits (H), misses (M), dirty write-backs (WB), and hit ratio across all 48 runs generated directly from <code>results/results.csv</code>.</p>
  <div class="cap">TABLE VIII<br/>ALL RUNS: HITS / MISSES / WRITE-BACKS (HIT RATIO)</div>
  <table class="ieee">
    <thead>
      <tr><th class="left">Workload / index</th><th>Frames</th><th>LRU</th><th>Clock</th><th>LRU-2</th><th>ARC</th></tr>
    </thead>
    <tbody>
      {''.join(app_rows_html)}
    </tbody>
  </table>
</div>

<div class="span-all" style="margin-top:8pt;">
  <h2>Appendix B. Reproducing the Results</h2>
  <p class="no-indent" style="font-size:8.4pt;margin-bottom:3pt;">Repository: <code>https://github.com/hamziAli/PageForge-Lite</code> (commit <code>{html.escape(GIT_HASH)}</code>). All binaries compile cleanly with C++17, STL, GoogleTest compatibility, and AddressSanitizer:</p>
  <pre class="lst"># Build with CMake (Linux/macOS with CMake + GoogleTest or offline shim)
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release &amp;&amp; cmake --build build
cmake -S . -B build-asan -DPAGEFORGE_ASAN=ON -DCMAKE_BUILD_TYPE=Debug &amp;&amp; cmake --build build-asan

# Or compile directly with g++ (Windows MSYS2 / Linux / WSL)
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic src/sim.cpp -o build/sim
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic src/index_sim.cpp -o build/index_sim
g++ -std=c++17 -O2 -Wall -Wextra -Wpedantic tests/tests.cpp -o build/pageforge_tests

# Verify unit tests, tiny traces, --dump streams, and run all 48 experiments
bash tests/run_tests.sh build
./build/sim traces/tiny.trace 3 lru
./build/index_sim traces/idx_tiny_btree.ops btree 128 lru --dump
bash run_experiments.sh build        # writes results/results.csv
python report/make_graphs.py         # generates report/graphs/*.png
python report/make_report.py         # generates report/report.md and report/report.pdf</pre>
</div>

</div>
</body>
</html>
"""

pdf_path = os.path.join(BASE, "report.pdf")
browser = next(
    (c for c in [
        shutil.which("chrome"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ] if c and os.path.exists(c)),
    None,
)
if not browser:
    raise RuntimeError("Chrome or Edge was not found to generate IEEE report.pdf")

with tempfile.TemporaryDirectory() as tmp:
    html_file = os.path.join(tmp, "ieee_report.html")
    with open(html_file, "w", encoding="utf-8") as f:
        f.write(HTML)
    subprocess.run([
        browser,
        "--headless",
        "--disable-gpu",
        f"--print-to-pdf={os.path.abspath(pdf_path)}",
        pathlib.Path(html_file).resolve().as_uri(),
    ], check=True)

# ---------- Also write synchronized report.md ----------
md_lines = [
    "# PageForge Lite: A Trace-Driven Study of Buffer Replacement Policies and Index Structures\n\n",
    "**Course Project Report (Advanced DBMS, FCSE, GIK Institute) — December 21, 2026**\n\n",
    " | ".join(f"{n} (`{r}`, `{e}`)" for n, r, e in TEAM) + "\n\n",
    f"**Abstract.** {ABSTRACT_TEXT}\n\n",
    "**Index Terms:** buffer pool, page replacement, LRU-K, ARC, extendible hashing, B+tree, trace-driven simulation\n\n",
    "## I. Introduction & Problem\n\n",
    "See [report.pdf](report.pdf) for the formatted IEEE two-column paper. Key finding: LRU-2 leads pure traces "
    "(`0.5718` / `0.7606` on `zipf_reads`, `0.4140` / `0.5222` on `mixed`), while ARC dominates every index workload "
    "(up to `0.7758` on `idx_point` B+tree vs. LRU-2 `0.5360`, a `23.98`-point margin) and Extendible Hashing reduces "
    "absolute misses by `2.43x` over the height-6 B+tree (`3,380` vs. `8,218`).\n\n",
    "## II. Validation & Summary Tables\n\n",
    "### Buffer Pool Hit Ratios (Best in Bold)\n\n",
    "| Trace | Frames | LRU | Clock | LRU-2 | ARC |\n|---|---:|---:|---:|---:|---:|\n",
]
for wl in ("zipf_reads", "scan_pollution", "mixed"):
    for f in (32, 128):
        md_lines.append(f"| `{wl}` | {f} | " + " | ".join(bold_best_row_md(wl, "none", f)) + " |\n")
md_lines.append("\n### Index Workload Hit Ratios (Best in Bold)\n\n")
md_lines.append("| Index / Workload | Frames | LRU | Clock | LRU-2 | ARC |\n|---|---:|---:|---:|---:|---:|\n")
for wl, ix in (("idx_point", "hash"), ("idx_point", "btree"), ("idx_range", "btree")):
    for f in (32, 128):
        md_lines.append(f"| `{ix}`, `{wl}` | {f} | " + " | ".join(bold_best_row_md(wl, ix, f)) + " |\n")
md_lines.append("\n![Figure 2](graphs/ieee_fig2.png)\n\n![Figure 3](graphs/ieee_fig3.png)\n\n![Figure 4](graphs/ieee_fig4.png)\n\n")
md_lines.append("## Appendix A. Complete Results of the 48 Runs\n\n")
md_lines.append("| Workload / Index | Frames | LRU | Clock | LRU-2 | ARC |\n|---|---:|---|---|---|---|\n")
md_lines.extend(r + "\n" for r in app_rows_md)

with open(os.path.join(BASE, "report.md"), "w", encoding="utf-8") as f:
    f.write("".join(md_lines))

print(f"report.md and IEEE report.pdf written (abstract={len(ABSTRACT_TEXT.split())} words)")
