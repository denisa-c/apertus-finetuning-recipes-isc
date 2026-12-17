#!/usr/bin/env python3
"""Turn a whole campaign into the tables and the overview figure of the paper.

  python power/summarize_campaign.py campaigns/<name>

Reads   campaigns/<name>/manifest.tsv and every run folder listed there
Writes  summary.md     all tables, readable
        summary.csv    power per state, one row per experiment and level
        summary.tex    the same as a LaTeX table
        timing.csv     time to fall and to return, one row per experiment
        fig_campaign.pdf / .png    power per state for every experiment, sockets and whole node

Every number is the median over the measured repetitions (repetition 0 is the warm-up), with the
lowest and the highest repetition in brackets. The definitions are those of analyze.py.
Normally called by "bash power/campaign.sh process". Needs matplotlib for the figure.
"""
import argparse
import csv
import glob
import json
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402
from statistics import median as mid  # the statistic over the repetitions (agreed for the paper: median, lowest, highest)

LABEL = {"idle": "Idle node, no job", "x1": "X1 96 busy cores", "x2": "X2 LoRA, 1 GPU", "x3": "X3 LoRA, 4 GPUs",
         "x4": "X4 full-parameter, 4 GPUs", "x5a": "X5a LoRA, 4 GPUs, short pause", "x5b": "X5b pause past the timeout",
         "x5c": "X5c pause of 2 h", "x5d": "X5d pause past the default timeout, timeout raised"}
STATES = analyze.STATE_ORDER


def rng(v, digits=0):
    if not v:
        return "-"
    f = f"{{:.{digits}f}}"
    return f.format(mid(v)) if len(v) == 1 else f"{f.format(mid(v))} [{f.format(min(v))} to {f.format(max(v))}]"


def load_run(folder, tail, band, longpause=False):
    series, units, scopes, meta = analyze.load_power(folder)
    intervals, events = analyze.load_states(folder)
    multi = len({r for r, *_ in intervals}) > 1
    if longpause:
        # after a long pause the job may be dead, so "working" is the phase before the pause only
        intervals_levels = [iv for iv in intervals if iv[1] != "work2"]
    else:
        intervals_levels = intervals
    total = "SUM gpu_socket" if "SUM gpu_socket" in series else None
    node = next((n for n in series if scopes[n] == "node" and units[n] == "W" and len({v for _, v in series[n]}) > 1), None)
    levels = {}
    for level, name in (("sockets", total), ("node", node)):
        if name:
            levels[level] = analyze.state_table({name: series[name]}, intervals_levels, tail, multi)[name]
    timing = analyze.timing(series[total], intervals, events, tail, band, multi) if total else []
    return dict(levels=levels, timing=timing, meta=meta, intervals=intervals, multi=multi)


def loss_of(folder, rep):
    path = os.path.join(folder, f"rep{rep:02d}", "loss_rank0.csv")
    return analyze.read_loss(path) if os.path.exists(path) else None


def compare(a, b):
    common = sorted(set(a) & set(b))
    same = sum(1 for s in common if a[s] == b[s])
    diff = max((abs(float(a[s]) - float(b[s])) for s in common), default=0.0)
    return len(common), same, diff


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("campaign")
    p.add_argument("--tail", type=float, default=30)
    p.add_argument("--band", type=float, default=5)
    a = p.parse_args()
    C = a.campaign.rstrip("/")
    rows = list(csv.DictReader(open(os.path.join(C, "manifest.tsv")), delimiter="\t"))
    runs = {}
    for r in rows:
        folder = os.path.join(C, r["folder"])
        if os.path.exists(os.path.join(folder, "power.csv")) and os.path.exists(os.path.join(folder, "states.csv")):
            runs[r["key"]] = dict(r, path=folder, **load_run(folder, a.tail, a.band, "longpause" in r["settings"]))
    if not runs:
        sys.exit("no run with data in this campaign")

    info = open(os.path.join(C, "campaign.txt")).read().strip() if os.path.exists(os.path.join(C, "campaign.txt")) else ""
    md = [f"# Campaign `{os.path.basename(C)}`", "", info, "",
          f"Power of a state: mean of its last {a.tail:g} s. Each cell: median over the measured repetitions, "
          "with the lowest and highest repetition in brackets. Repetition 0 warms the node up and is left out.",
          "Sockets: sum of the four socket sensors. Node: the whole node, from the energy counter of Slurm.", ""]
    if "quick=1" in info:
        md += ["**This is a rehearsal with short states and one measured repetition. Do not use its numbers in the paper.**", ""]

    # ---- table 1: power per state
    md += ["## Power per state (W)", "",
           "| Experiment | Level | n | Idle | Loaded, no work | Working | Paused | Freed by the pause | Share of working | Idle gap (paused - idle) |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    out_csv, tex = [], []
    main_keys = [k for k in runs if runs[k]["levels"] and not k.endswith("ref")]
    for k in main_keys:
        for level, table in runs[k]["levels"].items():
            m = {s: table.get(s, []) for s in STATES}
            n = max((len(v) for v in m.values()), default=0)
            pairs = list(zip(m["work"], m["paused"]))
            freed = [w - q for w, q in pairs]
            share = [100 * (w - q) / w for w, q in pairs if w]
            gap = [q - i for q, i in zip(m["paused"], m["idle"])]
            md.append(f"| {LABEL.get(k, k)} | {level} | {n} | " + " | ".join(rng(m[s]) for s in STATES)
                      + f" | {rng(freed)} | {rng(share, 1)}{'%' if share else ''} | {rng(gap)} |")
            f1 = lambda v: f"{mid(v):.1f}" if v else ""
            out_csv.append(dict(experiment=k, level=level, repetitions=n, **{s + "_W": f1(m[s]) for s in STATES},
                                **{s + "_min_W": f"{min(m[s]):.1f}" if m[s] else "" for s in STATES},
                                **{s + "_max_W": f"{max(m[s]):.1f}" if m[s] else "" for s in STATES},
                                freed_W=f1(freed), freed_share_pct=f1(share), idle_gap_W=f1(gap)))
            tex.append(f"{LABEL.get(k, k)} & {level} & " + " & ".join(f"{mid(m[s]):.0f}" if m[s] else "--" for s in STATES)
                       + f" & {mid(freed):.0f} & {mid(share):.0f}\\,\\% \\\\" if freed else
                       f"{LABEL.get(k, k)} & {level} & " + " & ".join(f"{mid(m[s]):.0f}" if m[s] else "--" for s in STATES) + r" & -- & -- \\")

    # ---- table 2: timing
    md += ["", "## How fast (s)", "",
           "Measured on the sum of the four sockets. From SIGTSTP until 90% of the drop and until within "
           f"{a.band:g} W of the paused level. From SIGCONT until back at 90%. Median over the repetitions, with the range.", "",
           "| Experiment | n | To 90% of the drop | To within the band | Back to 90% |", "|---|---|---|---|---|"]
    tcsv = []
    med = lambda v: "-" if not v else f"{st.median(v):.2f}" if len(v) == 1 else f"{st.median(v):.2f} [{min(v):.2f} to {max(v):.2f}]"
    for k in main_keys:
        t = runs[k]["timing"]
        if not t:
            continue
        col = lambda name: [r[name] for r in t if r[name] is not None]
        md.append(f"| {LABEL.get(k, k)} | {len(t)} | {med(col('s_to_90pct_drop'))} | {med(col('s_to_within_band'))} | {med(col('s_back_to_90pct'))} |")
        for r in t:
            tcsv.append(dict(experiment=k, **r))

    # ---- table 3: did the runs follow the protocol, and did the job compute the same
    md += ["", "## Quality of the runs", "",
           "| Run | Job | Checks (`check.txt`) | Loss compared with the never-paused run | Two never-paused runs against each other |",
           "|---|---|---|---|---|"]
    for k, r in runs.items():
        check = "-"
        cf = os.path.join(r["path"], "check.txt")
        if os.path.exists(cf):
            check = open(cf).read().strip().splitlines()[-1]
        vs_ref = repeat = "-"
        if r["reference"] and r["reference"] in runs:
            ref = runs[r["reference"]]["path"]
            ref_loss = loss_of(ref, max(int(os.path.basename(d)[3:]) for d in glob.glob(os.path.join(ref, "rep[0-9][0-9]"))))
            cells = []
            for d in sorted(glob.glob(os.path.join(r["path"], "rep[0-9][0-9]"))):
                rep = int(os.path.basename(d)[3:])
                mine = loss_of(r["path"], rep)
                if mine and ref_loss and not (r["multi"] and rep == 0):
                    n, same, diff = compare(mine, ref_loss)
                    cells.append(f"rep {rep}: {same} of {n} identical, largest difference {diff:.2g}")
            vs_ref = "<br>".join(cells) or "-"
        l0, l1 = loss_of(r["path"], 0), loss_of(r["path"], 1)
        if k.endswith("ref") and l0 and l1:
            n, same, diff = compare(l0, l1)
            repeat = f"{same} of {n} identical, largest difference {diff:.2g}"
        md.append(f"| {k} | {r['jobid']} | {check} | {vs_ref} | {repeat} |")
    md += ["", "A paused run computes correctly when its loss differs from the never-paused run by no more than "
               "two never-paused runs differ from each other."]

    # ---- table 4: long pauses
    longp = []
    for k, r in runs.items():
        for f in sorted(glob.glob(os.path.join(r["path"], "rep*", "result.json"))):
            res = json.load(open(f))
            if res.get("protocol") == "longpause":
                longp.append(f"| {k} | {res['rep']} | {res.get('pause_seconds'):g} | {res.get('alive_after_pause')} | "
                             f"{res.get('continued')} | {res.get('steps_before_pause')} | {res.get('steps_at_end')} | {res.get('exit_code')} |")
    if longp:
        md += ["", "## Long pauses", "", "For these runs, \"working\" in the first table is the phase before the pause.", "",
               "| Run | Rep | Pause (s) | Alive after the pause | Training continued | Step before the pause | Step at the end | Exit code |",
               "|---|---|---|---|---|---|---|---|"] + longp

    md += ["", "## Files", "", "Per run: `<key>/analysis/summary.md` (all counters), `trace_full`, `trace_repetitions`, "
           "`trace_transitions` (figures), `check.txt` (protocol checks), `conditions.txt`.",
           "Environment of the campaign: `environment.md`."]

    # ---- write
    with open(os.path.join(C, "summary.csv"), "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(out_csv[0]))
        w.writeheader()
        w.writerows(out_csv)
    if tcsv:
        with open(os.path.join(C, "timing.csv"), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(tcsv[0]))
            w.writeheader()
            w.writerows(tcsv)
    with open(os.path.join(C, "summary.tex"), "w") as fh:
        fh.write("% power per state in W, from power/summarize_campaign.py\n\\begin{tabular}{@{}llrrrrrr@{}}\n\\toprule\n"
                 "Experiment & Level & Idle & Loaded & Working & Paused & Freed & Share \\\\\n\\midrule\n"
                 + "\n".join(tex) + "\n\\bottomrule\n\\end{tabular}\n")
    # the four main experiments, in the order of the paper. The long pauses are in the table.
    fig = figure(C, runs, [k for k in ("x1", "x2", "x3", "x4") if k in runs and runs[k]["levels"]])
    if fig:
        md += [f"Overview figure: `{os.path.basename(fig)}`."]
    with open(os.path.join(C, "summary.md"), "w") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))


def figure(C, runs, keys):
    """Small multiples: one panel per experiment, bars per state, sockets next to the whole node."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    if not keys:
        return None
    ink, ink2, grid, axis = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
    color = {"sockets": "#257de0", "node": "#f47230"}
    name = {"sockets": "sum of the four sockets", "node": "whole node (Slurm)"}
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": axis, "axes.labelcolor": ink2, "xtick.color": ink2, "ytick.color": ink2,
                         "text.color": ink, "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})
    cols = 2 if len(keys) > 1 else 1
    nrows = (len(keys) + cols - 1) // cols
    fig, axes = plt.subplots(nrows, cols, figsize=(7.16, 2.55 * nrows + 0.75), sharey=True, squeeze=False)
    flat = [ax for row in axes for ax in row]
    for ax in flat[len(keys):]:
        ax.set_axis_off()
    short = {"idle": "idle", "loaded": "loaded", "work": "working", "paused": "paused"}
    for ax, k in zip(flat, keys):
        levels = runs[k]["levels"]
        width = 0.38 if len(levels) > 1 else 0.6
        for j, (level, table) in enumerate(levels.items()):
            for i, s in enumerate(STATES):
                v = table.get(s, [])
                if not v:
                    continue
                x = i + (j - (len(levels) - 1) / 2) * (width + 0.04)
                m = mid(v)
                ax.bar(x, m, width, color=color[level], label=name[level] if i == 0 else None, zorder=2)
                if len(v) > 1:
                    ax.plot([x, x], [min(v), max(v)], color=ink, lw=1.0, zorder=3)
                ax.text(x, max(v) + 25, f"{m:.0f}", ha="center", va="bottom", fontsize=8, color=ink)
        ax.set_xticks(range(len(STATES)))
        ax.set_xticklabels([short[s] for s in STATES])
        ax.set_title(LABEL.get(k, k), loc="left", fontsize=9.5, color=ink, fontweight="bold")
        ax.set_ylim(0, 2400)
        ax.grid(axis="y", color=grid, lw=0.6, zorder=0)
        ax.tick_params(axis="x", length=0)
    for row in axes:
        row[0].set_ylabel("power (W)")
    handles, labels = [], []
    for ax in flat:
        for h, l in zip(*ax.get_legend_handles_labels()):
            if l not in labels:
                handles.append(h)
                labels.append(l)
    fig.legend(handles, labels, loc="lower center", ncol=2, frameon=False, fontsize=9, bbox_to_anchor=(0.5, 0.035))
    fig.text(0.995, 0.005, "Bars: median over the measured repetitions. Black lines: lowest to highest repetition.", ha="right", fontsize=8, color=ink2)
    fig.subplots_adjust(left=0.09, right=0.995, top=0.95, bottom=0.14, wspace=0.06, hspace=0.38)
    out = os.path.join(C, "fig_campaign")
    fig.savefig(out + ".pdf")
    fig.savefig(out + ".png", dpi=170)
    return out + ".pdf"


if __name__ == "__main__":
    main()
