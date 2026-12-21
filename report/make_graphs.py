#!/usr/bin/env python3
"""Generate report graphs from ../results/results.csv (no hand-entered numbers)."""
import csv
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(BASE, "..", "results", "results.csv"), newline="") as f:
    rows = list(csv.DictReader(f))
for r in rows:
    for k in ("frames", "hits", "misses", "evictions", "writebacks"):
        r[k] = int(r[k])
    r["hit_ratio"] = float(r["hit_ratio"])

POL = ["lru", "clock", "lru2", "arc"]
LBL = {"lru": "LRU", "clock": "Clock", "lru2": "LRU-2", "arc": "ARC"}
COL = {"lru": "#4C72B0", "clock": "#DD8452", "lru2": "#55A868", "arc": "#C44E52"}


def get(workload, index, frames, policy):
    return next(
        r for r in rows
        if r["workload"] == workload and r["index"] == index
        and r["frames"] == frames and r["policy"] == policy
    )


def grouped(ax, groups, series, ylabel, title, fmt="{:.3f}", show_legend=False):
    x = np.arange(len(groups))
    w = 0.8 / len(series)
    handles = []
    for i, (label, vals, color) in enumerate(series):
        bars = ax.bar(
            x + (i - (len(series) - 1) / 2) * w,
            vals, w, label=label, color=color,
        )
        handles.append(bars)
        for b, v in zip(bars, vals):
            ax.annotate(
                fmt.format(v),
                (b.get_x() + b.get_width() / 2, v),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center", va="bottom", fontsize=7, rotation=90,
            )
    ax.set_xticks(x)
    ax.set_xticklabels(groups, fontsize=8.5)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=9.5)
    if title:
        ax.set_title(title, fontsize=10, pad=6)
    if show_legend:
        ax.legend(
            loc="lower center", bbox_to_anchor=(0.5, 1.01),
            ncol=len(series), fontsize=8.5, frameon=True,
        )
    ax.grid(axis="y", alpha=0.3)
    ax.set_axisbelow(True)
    return handles


os.makedirs(os.path.join(BASE, "graphs"), exist_ok=True)

# Graph 1: hit ratio by policy, buffer traces, 32 vs 128 frames
fig, axes = plt.subplots(1, 3, figsize=(10.2, 3.8), sharey=True)
for idx_ax, (ax, wl) in enumerate(zip(axes, ["zipf_reads", "scan_pollution", "mixed"])):
    grouped(
        ax,
        [LBL[p] for p in POL],
        [(f"{f} frames", [get(wl, "none", f, p)["hit_ratio"] for p in POL],
          "#4C72B0" if f == 32 else "#55A868") for f in (32, 128)],
        "Hit ratio" if idx_ax == 0 else "",
        wl,
    )
    ax.set_ylim(0, 0.94)
handles, labels = axes[0].get_legend_handles_labels()
fig.suptitle("Figure 1: Hit ratio by policy on buffer-pool traces", fontsize=11.5, y=0.98)
fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.91), ncol=2, fontsize=8.5)
fig.tight_layout(rect=[0, 0, 1, 0.84])
fig.savefig(os.path.join(BASE, "graphs", "fig1_buffer_traces.png"), dpi=200)
plt.close(fig)

# Graph 2: idx_point hit ratio, hash vs B+tree
fig, axes = plt.subplots(1, 2, figsize=(8.8, 3.8), sharey=True)
for idx_ax, (ax, f) in enumerate(zip(axes, (32, 128))):
    grouped(
        ax,
        [LBL[p] for p in POL],
        [("Hash", [get("idx_point", "hash", f, p)["hit_ratio"] for p in POL], "#4C72B0"),
         ("B+tree", [get("idx_point", "btree", f, p)["hit_ratio"] for p in POL], "#C44E52")],
        "Hit ratio" if idx_ax == 0 else "",
        f"idx_point, {f} frames",
    )
    ax.set_ylim(0, 0.94)
handles, labels = axes[0].get_legend_handles_labels()
fig.suptitle("Figure 2: Point lookups - extendible hash vs B+tree hit ratio", fontsize=11.5, y=0.98)
fig.legend(handles, labels, loc="upper center", bbox_to_anchor=(0.5, 0.91), ncol=2, fontsize=8.5)
fig.tight_layout(rect=[0, 0, 1, 0.84])
fig.savefig(os.path.join(BASE, "graphs", "fig2_idx_point.png"), dpi=200)
plt.close(fig)

# Graph 3: idx_range hit ratio + scan_pollution (analytics view)
fig, ax = plt.subplots(figsize=(7.8, 3.8))
grouped(
    ax,
    ["idx_range 32", "idx_range 128", "scan_pollution 128"],
    [(LBL[p], [get("idx_range", "btree", 32, p)["hit_ratio"],
               get("idx_range", "btree", 128, p)["hit_ratio"],
               get("scan_pollution", "none", 128, p)["hit_ratio"]], COL[p]) for p in POL],
    "Hit ratio",
    "",
    show_legend=True,
)
ax.set_ylim(0, 0.90)
fig.suptitle("Figure 3: Range scans and scan resistance (B+tree / trace)", fontsize=11.5, y=0.97)
fig.tight_layout(rect=[0, 0, 1, 0.91])
fig.savefig(os.path.join(BASE, "graphs", "fig3_range_scan.png"), dpi=200)
plt.close(fig)

# Graph 4: absolute misses on idx_point (access volume matters, not just ratio)
fig, ax = plt.subplots(figsize=(7.8, 3.9))
grouped(
    ax,
    ["Hash 32", "Hash 128", "B+tree 32", "B+tree 128"],
    [(LBL[p], [get("idx_point", ix, f, p)["misses"]
               for ix, f in [("hash", 32), ("hash", 128), ("btree", 32), ("btree", 128)]],
      COL[p]) for p in POL],
    "Misses (page loads)",
    "",
    fmt="{:.0f}",
    show_legend=True,
)
ax.set_ylim(0, 26500)
fig.suptitle("Figure 4: Absolute misses on idx_point - hash vs B+tree", fontsize=11.5, y=0.97)
fig.tight_layout(rect=[0, 0, 1, 0.91])
fig.savefig(os.path.join(BASE, "graphs", "fig4_misses.png"), dpi=200)
plt.close(fig)

# ---------- IEEE Report Figures (matched to IEEE template layout) ----------
def ieee_grouped(ax, groups, series, ylabel, ylim=1.05):
    x = np.arange(len(groups))
    w = 0.78 / len(series)
    for i, (label, vals, color, hatch) in enumerate(series):
        bars = ax.bar(
            x + (i - (len(series) - 1) / 2) * w,
            vals, w, label=label, color=color, edgecolor="#222222", linewidth=0.6, hatch=hatch
        )
        for b, v in zip(bars, vals):
            ax.annotate(
                f"{v:.3f}",
                (b.get_x() + b.get_width() / 2, v),
                xytext=(0, 2.5),
                textcoords="offset points",
                ha="center", va="bottom", fontsize=6.5, rotation=90,
            )
    ax.set_xticks(x)
    ax.set_xticklabels(groups, fontsize=8.5)
    ax.set_ylabel(ylabel, fontsize=9)
    ax.set_ylim(0, ylim)
    ax.grid(axis="y", alpha=0.3, linestyle="--")
    ax.set_axisbelow(True)
    ax.legend(
        loc="lower center", bbox_to_anchor=(0.5, 1.02),
        ncol=len(series), fontsize=7.8, frameon=True, edgecolor="#888888"
    )

# IEEE Fig 2: Hit ratio by policy at 128 frames (zipf_reads, scan_pollution, mixed)
fig, ax = plt.subplots(figsize=(4.4, 2.55))
ieee_grouped(
    ax,
    ["zipf_reads", "scan_pollution", "mixed"],
    [(LBL[p], [get(wl, "none", 128, p)["hit_ratio"] for wl in ("zipf_reads", "scan_pollution", "mixed")],
      COL[p], "") for p in POL],
    "Hit ratio",
    ylim=0.98,
)
fig.tight_layout()
fig.savefig(os.path.join(BASE, "graphs", "ieee_fig2.png"), dpi=220, bbox_inches="tight")
plt.close(fig)

# IEEE Fig 3: Hash vs B+tree on idx_point at 128 frames
fig, ax = plt.subplots(figsize=(4.4, 2.55))
ieee_grouped(
    ax,
    [LBL[p] for p in POL],
    [("Hash", [get("idx_point", "hash", 128, p)["hit_ratio"] for p in POL], "#4C72B0", ""),
     ("B+tree", [get("idx_point", "btree", 128, p)["hit_ratio"] for p in POL], "#C44E52", "")],
    "Hit ratio",
    ylim=0.98,
)
fig.tight_layout()
fig.savefig(os.path.join(BASE, "graphs", "ieee_fig3.png"), dpi=220, bbox_inches="tight")
plt.close(fig)

# IEEE Fig 4: B+tree on idx_range (32 vs 128 frames)
fig, ax = plt.subplots(figsize=(4.4, 2.55))
ieee_grouped(
    ax,
    [LBL[p] for p in POL],
    [("32 frames", [get("idx_range", "btree", 32, p)["hit_ratio"] for p in POL], "#4C72B0", ""),
     ("128 frames", [get("idx_range", "btree", 128, p)["hit_ratio"] for p in POL], "#55A868", "")],
    "Hit ratio",
    ylim=0.95,
)
fig.tight_layout()
fig.savefig(os.path.join(BASE, "graphs", "ieee_fig4.png"), dpi=220, bbox_inches="tight")
plt.close(fig)

print("graphs written")
