#!/usr/bin/env python3
"""From one socket to one node to many nodes: what the measurements predict for a larger system.

  python power/predict_scale.py --x2 campaigns/paper_rest/x2 --x3 campaigns/paper_lora/x3 \
      --x4 campaigns/paper_rest/x4 --x1 campaigns/paper_rest/x1 --out power/figures_paper/scale

It reads the four main runs and writes <out>.md, <out>.csv, <out>.tex and <out>.pdf/.png.

Measured levels
  one socket   the socket that works in the one-GPU run (x2): one GPU and its 24 cores
  one node     the four sockets and the whole node, in the four-GPU runs (x3, x4) and the CPU run (x1)

Prediction for N nodes of this type, all running the same kind of job. Per-node freed power is drawn
from the measured pauses of the node-level counter. With --x3rate and --x4rate (runs of the protocol
manypause, 30 pauses at random moments of a training step), the fine-tuning jobs use these 30 pauses.
Without them, and for the CPU job, the five repetitions of the main run are used: those pauses all fall
on the same point of a training step. Three cases bracket what is not known yet:
  every node at the mean    N times the mean over the repetitions
  nodes independent         each node behaves like a randomly chosen repetition (5% to 95% of the sum)
  nodes fully in step       all nodes behave like the same repetition (lowest to highest repetition, times N)
Which case holds can only be measured with two or more nodes.
The time to free the power for N nodes is the slowest node plus the time the pause needs to reach all nodes.
"""
import argparse
import csv
import os
import random
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402

TAIL, BAND = 30, 5
NS = [1, 2, 10, 100, 1000]


def load(run):
    series, units, scopes, meta = analyze.load_power(run)
    intervals, events = analyze.load_states(run)
    socks = sorted(n for n in series if scopes[n] == "gpu_socket" and units[n] == "W")
    node = next((n for n in series if scopes[n] == "node" and units[n] == "W"), None)
    names = socks + ["SUM gpu_socket"] + ([node] if node else [])
    table = analyze.state_table({n: series[n] for n in names}, intervals, TAIL, True)
    timing = analyze.timing(series["SUM gpu_socket"], intervals, events, TAIL, BAND, True)
    return dict(table=table, socks=socks, node=node, timing=timing)


def freed(table, name):
    w, p = table[name].get("work", []), table[name].get("paused", [])
    return [a - b for a, b in zip(w, p)]


def rng(v, d=0):
    """Median over the repetitions, with the lowest and highest."""
    f = f"{{:.{d}f}}"
    return f"{f.format(st.median(v))} [{f.format(min(v))} to {f.format(max(v))}]"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("x1", "x2", "x3", "x4"):
        p.add_argument("--" + k, required=True)
    p.add_argument("--x3rate", help="run with pauses at random moments, LoRA on 4 GPUs")
    p.add_argument("--x4rate", help="run with pauses at random moments, full-parameter on 4 GPUs")
    p.add_argument("--out", required=True)
    p.add_argument("--fanout-ms", type=float, default=25, help="time for a pause to reach all nodes of a job (paper, Section IV-B: 25 ms on 20 nodes)")
    a = p.parse_args()
    R = {k: load(getattr(a, k)) for k in ("x1", "x2", "x3", "x4")}
    md, rows = ["# From one socket to one node to many nodes", "",
                f"Mean of the last {TAIL} s of a state. Median over the repetitions, with the lowest and highest in brackets. The prediction for N nodes uses the mean per node, because the power of N nodes is a sum.", ""], []

    # ---- level 1: one socket
    x2 = R["x2"]
    work_sock = max(x2["socks"], key=lambda n: st.mean(x2["table"][n]["work"]))
    f1 = freed(x2["table"], work_sock)
    t = x2["table"][work_sock]
    md += ["## Measured: one socket (one GPU and its 24 cores), LoRA on one GPU", "",
           f"Working {rng(t['work'])} W, paused {rng(t['paused'])} W, idle {rng(t['idle'])} W. The pause frees {rng(f1)} W.", ""]

    # ---- level 2: one node
    md += ["## Measured: one node (four sockets)", "",
           "| Job | Freed at the four sockets (W) | Freed at the whole node (W) | Node working (W) | Node power outside the sockets: idle, working, paused (W) |",
           "|---|---|---|---|---|"]
    label = {"x1": "CPU job, 96 cores", "x2": "LoRA, 1 GPU", "x3": "LoRA, 4 GPUs", "x4": "Full-parameter, 4 GPUs"}
    node_freed = {}
    for k in ("x1", "x2", "x3", "x4"):
        r = R[k]
        fs, fn = freed(r["table"], "SUM gpu_socket"), freed(r["table"], r["node"])
        node_freed[k] = fn
        rest = {s: st.mean(r["table"][r["node"]][s]) - st.mean(r["table"]["SUM gpu_socket"][s]) for s in ("idle", "work", "paused")}
        md.append(f"| {label[k]} | {rng(fs)} | {rng(fn)} | {rng(r['table'][r['node']]['work'])} | "
                  f"{rest['idle']:.0f}, {rest['work']:.0f}, {rest['paused']:.0f} |")
        rows.append(dict(level="one node", job=label[k], nodes=1, freed_sockets_W=round(st.mean(fs)), freed_node_W=round(st.mean(fn)),
                         freed_node_min_W=round(min(fn)), freed_node_max_W=round(max(fn)), working_node_W=round(st.mean(r["table"][r["node"]]["work"]))))

    # ---- does one socket predict four?
    f3 = freed(R["x3"]["table"], "SUM gpu_socket")
    md += ["", "## Does one socket predict the node?", "",
           f"Four times the one-GPU socket: {4 * st.mean(f1):.0f} W. Measured on four GPUs: {st.mean(f3):.0f} W on average, "
           f"and {max(f3):.0f} W in the repetition in which the pause freed the most.",
           "So one socket predicts too much for the node. Each socket draws less while working in the four-GPU job, "
           "and GPUs stay busy in most pauses.", ""]

    # ---- pauses at random moments replace the five pauses at a fixed moment
    import pause_phase
    node_work, basis = {}, {}
    for k in ("x1", "x3", "x4"):
        node_work[k] = st.mean(R[k]["table"][R[k]["node"]]["work"])
        basis[k] = f"{len(node_freed[k])} pauses at a fixed moment"
        run = getattr(a, k + "rate", None)
        if run:
            rows_rate = [r for r in pause_phase.analyse(run, 20) if r["freed_node_W"] != ""]
            node_freed[k] = [r["freed_node_W"] for r in rows_rate]
            node_work[k] = st.mean(r["work_node_W"] for r in rows_rate)
            busy = sum(1 for r in rows_rate if r["busy_gpus"])
            basis[k] = f"{len(rows_rate)} pauses at random moments of a training step, a GPU stayed busy in {busy}"
    # the same at the sockets, for readers who do not use the node counter
    sock_freed = {k: freed(R[k]["table"], "SUM gpu_socket") for k in ("x1", "x3", "x4")}
    sock_work = {k: st.mean(R[k]["table"]["SUM gpu_socket"]["work"]) for k in ("x1", "x3", "x4")}
    for k in ("x3", "x4"):
        run = getattr(a, k + "rate", None)
        if run:
            rr = [r for r in pause_phase.analyse(run, 20) if r["freed_sockets_W"] != ""]
            sock_freed[k] = [r["freed_sockets_W"] for r in rr]
            sock_work[k] = st.mean(r["work_sockets_W"] for r in rr)
    sock_md = ["", "## The same prediction at the sockets (sum of the four socket sensors), for 100 nodes", "",
               "| Job | Working (kW) | Freed, every node at the mean (kW) | Freed, all nodes like the lowest or highest pause (kW) | Freed per node, median [lowest to highest] (W) |", "|---|---|---|---|---|"]
    for k in ("x1", "x3", "x4"):
        v = sock_freed[k]
        sock_md.append(f"| {label[k]} | {100 * sock_work[k] / 1e3:.1f} | {100 * st.mean(v) / 1e3:.1f} | {100 * min(v) / 1e3:.1f} to {100 * max(v) / 1e3:.1f} | {rng(v)} |")
    md += ["## Basis of the prediction", ""] + [f"- {label[k]}: {basis[k]}. Freed at the node: {rng(node_freed[k])} W." for k in ("x1", "x3", "x4")] + [""]

    # ---- prediction for N nodes
    random.seed(1)
    md += ["## Predicted: N nodes of this type, all with the same kind of job", "",
           "Freed power at the node level, in kW. Not measured beyond one node.", "",
           "| Job | N | Working | Freed, every node at the mean | Freed, nodes independent (5% to 95%) | Freed, nodes fully in step (lowest to highest) |",
           "|---|---|---|---|---|---|"]
    pred = {}
    for k in ("x1", "x3", "x4"):
        fn = node_freed[k]
        work = node_work[k]
        for n in NS:
            sums = sorted(sum(random.choice(fn) for _ in range(n)) for _ in range(4000))
            lo, hi = sums[int(0.05 * len(sums))], sums[int(0.95 * len(sums))]
            pred[(k, n)] = (n * st.mean(fn), lo, hi, n * min(fn), n * max(fn), n * work)
            md.append(f"| {label[k]} | {n} | {n * work / 1e3:.1f} | {n * st.mean(fn) / 1e3:.2f} | {lo / 1e3:.2f} to {hi / 1e3:.2f} | "
                      f"{n * min(fn) / 1e3:.2f} to {n * max(fn) / 1e3:.2f} |")
            rows.append(dict(level="prediction", job=label[k], nodes=n, freed_sockets_W="", freed_node_W=round(n * st.mean(fn)),
                             freed_node_min_W=round(n * min(fn)), freed_node_max_W=round(n * max(fn)), working_node_W=round(n * work)))
        md.append(f"| {label[k]} | nodes for 1 MW freed | | {1e6 / st.mean(fn):.0f} | | {1e6 / max(fn):.0f} to {1e6 / min(fn):.0f} |")

    md += sock_md
    # ---- timing
    md += ["", "## How fast", "",
           "| Job | One node: SIGTSTP to 90% of the drop (s), median [range] | One node: SIGCONT back to 90% (s) | Predicted for N nodes (s) |", "|---|---|---|---|"]
    for k in ("x1", "x2", "x3", "x4"):
        t90 = [r["s_to_90pct_drop"] for r in R[k]["timing"]]
        tb = [r["s_back_to_90pct"] for r in R[k]["timing"]]
        md.append(f"| {label[k]} | {st.median(t90):.1f} [{min(t90):.1f} to {max(t90):.1f}] | {st.median(tb):.1f} [{min(tb):.1f} to {max(tb):.1f}] | "
                  f"at least {max(t90) + a.fanout_ms / 1e3:.1f} |")
    md += ["", f"The prediction is the slowest of the five single-node pauses plus {a.fanout_ms:g} ms for the pause to reach all nodes "
               "(measured in the paper on 20 nodes without GPUs). It is a lower bound: more nodes can show a slower node than five pauses did.", ""]

    with open(a.out + ".md", "w") as f:
        f.write("\n".join(md) + "\n")
    with open(a.out + ".csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print("\n".join(md))
    figure(a.out, node_freed, pred, label, f1)


def figure(out, node_freed, pred, label, f1):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, ink2, grid, axis = "#191919", "#555555", "#e2e2e2", "#b0b0b0"
    color = {"x3": "#257de0", "x1": "#f47230", "x4": "#00b894"}
    plt.rcParams.update({"font.size": 9, "axes.edgecolor": axis, "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink,
                         "text.color": ink, "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})
    fig, ax = plt.subplots(figsize=(7.16, 3.5))
    for k in ("x1", "x3"):  # the full-parameter job lies on top of the LoRA job, see the table
        ns = [n for n in NS]
        mean = [pred[(k, n)][0] / 1e3 for n in ns]
        lo = [pred[(k, n)][3] / 1e3 for n in ns]
        hi = [pred[(k, n)][4] / 1e3 for n in ns]
        ax.fill_between(ns, lo, hi, color=color[k], alpha=0.18, lw=0)
        ax.plot(ns, mean, color=color[k], lw=1.8, label=label[k])
        ax.scatter([1], [mean[0]], s=36, color=color[k], zorder=5, edgecolors="white", linewidths=1)
        i100 = ns.index(100)
        ax.scatter([100], [mean[i100]], s=22, color=color[k], zorder=5)
        ax.annotate(f"{mean[i100]:.0f} kW ({lo[i100]:.0f} to {hi[i100]:.0f})", (100, mean[i100]), xytext=(-8, 10 if k == "x1" else -24),
                    textcoords="offset points", fontsize=8.5, ha="right", color=ink)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(0.8, 1300)
    ax.set_xticks(NS)
    ax.set_xticklabels([str(n) for n in NS])
    ax.set_xlabel("nodes of this type (4 x MI300A), all with the same kind of job")
    ax.set_ylabel("power freed by a pause (kW)")
    ax.grid(color=grid, lw=0.7, which="major")
    ax.axvline(1, color=ink2, lw=0.8, ls=(0, (1, 2)))
    ax.axvline(2, color=ink2, lw=0.8, ls=(0, (1, 2)))
    ymax = ax.get_ylim()[1]
    ax.text(1, ymax, " measured", fontsize=8.5, va="top", ha="left", color=ink2)
    ax.text(2, ymax * 0.62, " next test:\n two nodes", fontsize=8.5, va="top", ha="left", color=ink2)
    ax.text(15, ymax, "prediction", fontsize=8.5, va="top", ha="left", color=ink2)
    ax.legend(loc="lower right", frameon=False, bbox_to_anchor=(0.86, 0.02),
              title="Line: every node at the mean.\nBand: all nodes like the lowest\nor the highest repetition.", title_fontsize=8.5)
    fig.subplots_adjust(left=0.09, right=0.985, top=0.95, bottom=0.15)
    fig.savefig(out + ".pdf")
    fig.savefig(out + ".png", dpi=300)
    print("written:", out + ".md, .csv, .pdf, .png")


if __name__ == "__main__":
    main()
