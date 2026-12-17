#!/usr/bin/env python3
"""The figure for the paper: how much power a pause frees, and how fast, for one experiment.

  python power/paper_figure.py campaigns/paper/x3 [--out figure] [--label "..."] [--node "..."]

One figure, 7.16 in wide and 5.5 in high (two columns of an IEEE paper), with text of 8 pt or more at that size.
It needs no caption to be understood, and it writes a caption with the numbers next to it.

  (a) How much   power in each stage, for the sum of the four sockets and for the whole node.
                 Bar: median over the measured repetitions. Dots: the single repetitions.
                 Line: lowest to highest. The freed power and its share are written out.
  (b) How fast, pause      the sum of the sockets around SIGTSTP. Thick line: mean. Band: lowest
                           to highest repetition. The time to 90% of the drop is marked.
  (c) How fast, continue   the same around SIGCONT.

Repetition 0 warms the node up and is left out (--keep-warmup keeps it, for tests with few repetitions).
Writes <out>.pdf, <out>.png and <out>.caption.txt. Default <out>: <run>/analysis/fig_paper.
"""
import argparse
import os
import statistics as st
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402

INK, INK2, GRID, AXIS = "#191919", "#555555", "#e2e2e2", "#b0b0b0"
C_SOCK, C_NODE = "#257de0", "#f47230"
SHADE = {"work": "#ffffff", "paused": "#e4e4e4"}
# one colour and one line style per repetition in panels (b) and (c). Orange is left out: it stands for the whole node in (a).
REP_COLORS = ["#257de0", "#008a17", "#e24d8b", "#6a4ce2", "#00b894", "#191919"]
REP_STYLES = ["-", (0, (5, 2)), (0, (1, 1.2)), (0, (5, 1.5, 1, 1.5)), (0, (8, 2, 2, 2)), (0, (3, 1, 1, 1, 1, 1))]
FS = 9  # base font size in points at the final width

plt.rcParams.update({"font.size": FS, "axes.titlesize": FS + 1, "axes.labelsize": FS, "xtick.labelsize": FS, "ytick.labelsize": FS,
                     "legend.fontsize": FS - 0.5, "axes.edgecolor": AXIS, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
                     "text.color": INK, "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.8,
                     "pdf.fonttype": 42, "ps.fonttype": 42, "font.family": "DejaVu Sans"})


def spread(v, digits=0):
    f = f"{{:.{digits}f}}"
    return f.format(st.median(v)) if len(v) < 2 else f"{f.format(st.median(v))} ({f.format(min(v))} to {f.format(max(v))})"


def aligned(pts, t0, lo, hi):
    sel = [(t - t0, v) for t, v in pts if t0 + lo <= t < t0 + hi]
    return np.array([p[0] for p in sel]), np.array([p[1] for p in sel])


def paused_groups(per_rep):
    """Split the pauses into cases by the number of GPUs that stayed busy: [(label, repetition indexes)]."""
    n = len(per_rep)
    free = [i for i, k in enumerate(per_rep) if k == 0]
    busy = [i for i, k in enumerate(per_rep) if k > 0]
    if not busy:
        return [("paused", list(range(n)))]
    ks = sorted({per_rep[i] for i in busy})
    gpus = f"{ks[0]} GPU{'s' if ks[0] > 1 else ''}" if len(ks) == 1 else f"{ks[0]} to {ks[-1]} GPUs"
    out = []
    if free:
        out.append((f"paused,\nno GPU busy\n({len(free)} pause{'s' if len(free) != 1 else ''})", free))
    out.append((f"paused,\n{gpus} busy\n({len(busy)} pause{'s' if len(busy) != 1 else ''})", busy))
    return out


def panel_levels(ax, levels, groups):
    """Bars of the power in each state. On every paused bar, a light segment reaches up to the
    working power: this segment is the power that the pause frees."""
    names = {"sockets": "the 4 sockets", "node": "whole node"}
    colors = {"sockets": C_SOCK, "node": C_NODE}
    columns = [("idle", "idle", None), ("loaded", "loaded,\nno work", None), ("work", "working", None)]
    columns += [("paused", lab, idx) for lab, idx in groups]
    width = 0.38 if len(levels) > 1 else 0.6
    top, notes = 0, []
    for j, (level, table) in enumerate(levels.items()):
        work = st.median(table["work"]) if table.get("work") else None
        for i, (s, lab, idx) in enumerate(columns):
            v = table.get(s, [])
            freed = []
            if idx is not None:
                # freed power of each pause: the working power of the same repetition minus its paused power
                freed = [table["work"][k] - v[k] for k in idx if k < len(v) and k < len(table.get("work", []))]
                v = [v[k] for k in idx if k < len(v)]
            if not v:
                continue
            x = i + (j - (len(levels) - 1) / 2) * (width + 0.04)
            m = st.median(v)
            ax.bar(x, m, width, color=colors[level], label=names[level] if i == 0 else None, zorder=2)
            if len(v) > 1:
                ax.plot([x, x], [min(v), max(v)], color=INK, lw=1.2, zorder=4)
                ax.scatter(np.linspace(x - width * 0.28, x + width * 0.28, len(v)), v, s=7, color=INK, zorder=5, linewidths=0)
            if s == "paused" and work is not None and freed:
                # the freed power: from the paused level up to the working level
                ax.bar(x, work - m, width, bottom=m, color=colors[level], alpha=0.25, zorder=2, lw=0,
                       label="freed by the pause" if (i, j) == (3, 0) else None)
                ax.plot([x - width / 2, x + width / 2], [work, work], color=colors[level], lw=1.2, zorder=3)
                ax.text(x, work + 30, f"frees\n{st.median(freed):.0f}", ha="center", va="bottom", fontsize=FS, fontweight="bold", linespacing=1.0, zorder=6)
                ax.text(x, max(v) + 30, f"{m:.0f}", ha="center", va="bottom", fontsize=FS, zorder=6)
                notes.append((level, lab.replace("\n", " "), st.median(freed), freed))
                top = max(top, work)
            else:
                ax.text(x, max(v) + 30, f"{m:.0f}", ha="center", va="bottom", fontsize=FS)
            top = max(top, max(v))
    ax.set_xticks(range(len(columns)))
    ax.set_xticklabels([lab for _, lab, _ in columns], linespacing=1.15)
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("power (W)")
    ax.set_ylim(0, top * 1.22)
    ax.grid(axis="y", color=GRID, lw=0.7, zorder=0)
    ax.legend(loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=3, frameon=False, handlelength=1.0, borderaxespad=0.2, columnspacing=1.4)
    ax.set_title("(a) How much", loc="left", fontweight="bold")
    return notes


def panel_transition(ax, pts, frames, key, lo, hi, marks, title, left, right, t_marks, top, refs=(), cases=None, t_y=0.86, rep_labels=None):
    """One thin line per repetition, no mean. refs: [(level, text)] reference levels.
    cases: [(text, paused level, freed power)] draws an arrow from the working level down to each paused level."""
    n = 0
    for i, (rep, t0) in enumerate(sorted(frames.items())):
        x, y = aligned(pts, t0, lo, hi)
        if len(x) > 1:
            ax.plot(x, y, color=REP_COLORS[i % len(REP_COLORS)], ls=REP_STYLES[i % len(REP_STYLES)], lw=1.2, zorder=3,
                    label=(rep_labels or {}).get(rep, f"repetition {rep}"))
            n += 1
    ax.axvspan(lo, 0, color=SHADE[left], lw=0, zorder=0)
    ax.axvspan(0, hi, color=SHADE[right], lw=0, zorder=0)
    for i, (x, text) in enumerate(marks):
        ax.axvline(x, color=INK, lw=0.9, ls=(0, (3, 2)), zorder=4)
        first = i == 0 and len(marks) > 1
        ax.text(x, top * 0.985, text + " " if first else " " + text, fontsize=FS - 0.5, va="top", ha="right" if first else "left", color=INK)
    for level, text in refs:
        ax.axhline(level, color=INK2, lw=0.8, ls=(0, (1, 2)), zorder=2)
        if text:
            ax.text(hi, level, text + " ", fontsize=FS - 0.5, color=INK2, va="top" if level < refs[0][0] else "bottom", ha="right")
    if cases:
        work = refs[0][0]
        step = (hi - 7.2) / len(cases)
        for i, (text, level, freed) in enumerate(cases):
            x = 7.2 + step * i
            ax.annotate("", (x, level + 8), xytext=(x, work), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.0, shrinkA=0, shrinkB=0), zorder=6)
            y = work - 0.075 * top
            if len(cases) == 1:      # one case: the label sits above the working level, clear of the lines
                ax.text(x, work + 0.04 * top, f"frees {freed:.0f} W", fontsize=FS, fontweight="bold", va="bottom", ha="left", zorder=7)
                continue
            many = len(cases) > 3    # short labels, explained in the title of the panel
            ax.text(x + 0.3, y, text.replace("no GPU busy", "0 busy").replace(" GPUs busy", " busy").replace(" GPU busy", " busy") if many else text, fontsize=FS - 1, va="center", ha="left", zorder=7)
            ax.text(x + 0.3, y - 0.085 * top, f"{freed:.0f} W" if many else f"frees {freed:.0f} W", fontsize=FS - 1, fontweight="bold", va="center", ha="left", zorder=7)
        if len(cases) > 3:
            ax.text(hi, top * 0.74, "arrows: power freed, by GPUs that stayed busy ", fontsize=FS - 1, color=INK2, va="center", ha="right", zorder=7)
    if t_marks:
        tm, y = st.median(t_marks), top * t_y
        ax.plot([min(t_marks), max(t_marks)], [y, y], color=INK, lw=2.2, zorder=6, solid_capstyle="butt")
        ax.scatter([tm], [y], s=22, color=INK, zorder=7)
        txt = f"90% of the change after {tm:.1f} s"
        if f"{min(t_marks):.1f}" != f"{max(t_marks):.1f}":
            txt += f" ({min(t_marks):.1f} to {max(t_marks):.1f} s)"
        if hi - lo < 20:
            txt = txt.replace(" of the change after", " after").replace(" (", "\n(")
        ax.text(max(t_marks) + (hi - lo) * 0.02, y, txt, fontsize=FS - 0.5, va="center", ha="left", zorder=7)
    ax.text(lo, 0.03 * top, " " + ("working" if left == "work" else "paused"), fontsize=FS, color=INK2, va="bottom", ha="left", fontstyle="italic")
    ax.text(hi, 0.03 * top, ("working" if right == "work" else "paused") + " ", fontsize=FS, color=INK2, va="bottom", ha="right", fontstyle="italic")
    ax.set_xlim(lo, hi)
    ax.set_ylim(0, top)
    ax.grid(axis="y", color=GRID, lw=0.7, zorder=0)
    ax.set_xlabel(f"seconds after {key}")
    ax.set_title(title, loc="left", fontweight="bold")
    return n


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run")
    p.add_argument("--out")
    p.add_argument("--label", default="Apertus 1.1 4B, LoRA fine-tuning on 4 GPUs")
    p.add_argument("--node", default="Node: 4 x AMD Instinct MI300A (each 24 cores and one GPU)")
    p.add_argument("--tail", type=float, default=30)
    p.add_argument("--band", type=float, default=5)
    p.add_argument("--keep-warmup", action="store_true")
    a = p.parse_args()
    run = a.run.rstrip("/")
    out = a.out or os.path.join(run, "analysis", "fig_paper")
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)

    series, units, scopes, meta = analyze.load_power(run)
    intervals, events = analyze.load_states(run)
    reps = sorted({r for r, *_ in intervals})
    skip0 = len(reps) > 1 and not a.keep_warmup
    total = "SUM gpu_socket"
    node = next((n for n in series if scopes[n] == "node" and units[n] == "W" and len({v for _, v in series[n]}) > 1), None)
    levels = {"sockets": analyze.state_table({total: series[total]}, intervals, a.tail, skip0)[total]}
    if node:
        levels["node"] = analyze.state_table({node: series[node]}, intervals, a.tail, skip0)[node]
    timing = analyze.timing(series[total], intervals, events, a.tail, a.band, skip0)
    used = [r for r in reps if not (skip0 and r == 0)]
    ev = {(r, n): t for r, n, t in events}

    # the GPUs that stayed busy in each pause
    busy_names = [n for n in series if n.endswith("gpu_busy_percent")]
    pw = levels["sockets"]["paused"]
    per_rep = [0] * len(pw)
    if busy_names:
        bt = analyze.state_table({n: series[n] for n in busy_names}, intervals, a.tail, skip0)
        per_rep = [sum(1 for n in busy_names if len(bt[n].get("paused", [])) > i and bt[n]["paused"][i] > 50) for i in range(len(pw))]
    groups = paused_groups(per_rep)

    fig = plt.figure(figsize=(7.16, 6.4))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.75, 1], height_ratios=[1, 1.05], hspace=0.72, wspace=0.08,
                          left=0.085, right=0.985, top=0.83, bottom=0.14)
    ax_a = fig.add_subplot(gs[0, :])
    ax_b = fig.add_subplot(gs[1, 0])
    ax_c = fig.add_subplot(gs[1, 1], sharey=ax_b)
    axes = [ax_a, ax_b, ax_c]
    notes = panel_levels(axes[0], levels, groups)
    work = st.median(levels["sockets"]["work"])
    idle = st.median(levels["sockets"]["idle"]) if levels["sockets"].get("idle") else None
    stop_delay = st.median([ev[(r, "signal_stop")] - ev[(r, "signal_tstp")] for r in used if (r, "signal_stop") in ev])
    t90 = [r["s_to_90pct_drop"] for r in timing if r["s_to_90pct_drop"] is not None]
    tback = [r["s_back_to_90pct"] for r in timing if r["s_back_to_90pct"] is not None]
    # one case per number of busy GPUs, with the mean paused power of its pauses
    cases = []
    for k in sorted(set(per_rep), reverse=True):
        v = [w for w, kk in zip(pw, per_rep) if kk == k]
        fr = [levels["sockets"]["work"][i] - w for i, (w, kk) in enumerate(zip(pw, per_rep)) if kk == k]
        name = "no GPU busy" if k == 0 and max(per_rep) > 0 else (f"{k} GPU{'s' if k > 1 else ''} busy" if k else "paused")
        cases.append((name, st.median(v), st.median(fr)))
    top = max(max(v for _, v in series[total]) * 1.0, work) * 1.32
    # the name of each repetition in the legend, with the number of GPUs that stayed busy in its pause
    rep_labels = {r: f"rep. {r}" + (f": {per_rep[i]} busy" if max(per_rep) > 0 and i < len(per_rep) else "") for i, r in enumerate(used)}
    refs = [(work, f"working {work:.0f} W")] + ([(idle, f"idle {idle:.0f} W")] if idle is not None else [])
    panel_transition(axes[1], series[total], {r: ev[(r, "signal_tstp")] for r in used if (r, "signal_tstp") in ev}, "SIGTSTP", -5, 30,
                     [(0, "SIGTSTP"), (stop_delay, "SIGSTOP")], "(b) How fast: the pause", "work", "paused", t90, top, refs, cases, rep_labels=rep_labels)
    panel_transition(axes[2], series[total], {r: ev[(r, "signal_cont")] for r in used if (r, "signal_cont") in ev}, "SIGCONT", -3, 10,
                     [(0, "SIGCONT")], "(c) How fast: continue", "paused", "work", tback, top, [(work, ""), (idle, "")] if idle is not None else [(work, "")], t_y=0.09)
    stuck = [w for w, k in zip(pw, per_rep) if k > 0]
    rest = [w for w, k in zip(pw, per_rep) if k == 0]
    busy_note = None
    if stuck:
        ks = sorted({k for k in per_rep if k > 0})
        busy_note = (len(stuck), len(pw), f"{ks[0]}" if len(ks) == 1 else f"{ks[0]} to {ks[-1]}", st.median(stuck), st.median(rest) if rest else None)
    axes[1].set_ylabel("sum of the 4 sockets (W)")
    axes[2].set_xticks([0, 5, 10])
    plt.setp(axes[2].get_yticklabels(), visible=False)
    handles, labels = axes[1].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower left", bbox_to_anchor=(0.075, 0.005), ncol=len(handles), frameon=False, handlelength=2.6, columnspacing=1.2,
               handletextpad=0.5, borderaxespad=0, fontsize=FS - 0.5,
               title="Lines in (b) and (c): one per repetition (rep.)" + (", with the number of GPUs that stayed busy in its pause" if max(per_rep) > 0 else ""),
               title_fontsize=FS - 0.5, alignment="left")
    n = len(used)
    fig.text(0.008, 0.99, a.label, fontsize=FS + 1, fontweight="bold", va="top", ha="left")
    fig.text(0.008, 0.957, f"{a.node}.  n = {n} repetition{'s' if n != 1 else ''}. "
             "Bars: median. Dots: single repetitions.\n"
             "The 4 sockets: cores and GPU of each socket (4 sensors). Whole node: sockets plus fans, power supplies, board, network.\n"
             "Light segments and arrows: the power that the pause frees, the working power minus the paused power."
             + (f"\nAll {n} pauses fall on the same point of a training step, so the counts of pauses with a busy GPU are not a rate." if max(per_rep) > 0 else ""),
             fontsize=FS - 1, va="top", ha="left", color=INK2, wrap=True)
    fig.savefig(out + ".pdf")
    fig.savefig(out + ".png", dpi=300)

    # caption with every number of the figure
    cap = [f"{a.label} on {meta.get('host')}. {a.node}. Median over {n} measured repetition{'s' if n != 1 else ''}, "
           "with the lowest and highest repetition in brackets."]
    lab = {"sockets": "sum of the four socket sensors", "node": "whole node, from the energy counter of Slurm"}
    for level, table in levels.items():
        cells = ", ".join(f"{s} {spread(table[s])} W" for s in ("idle", "loaded", "work", "paused") if table.get(s))
        cap.append(f"(a) Power in the last {a.tail:g} s of each stage, {lab[level]}: {cells}.")
    for level, case, mf, freed in notes:
        cap.append(f"Freed power (working minus paused), {lab[level].split(',')[0]}, {case}: {spread(freed)} W.")
    if t90:
        cap.append(f"(b) Sum of the sockets around the pause. SIGSTOP follows SIGTSTP after {stop_delay:.1f} s. "
                   f"90% of the drop is reached {st.median(t90):.1f} s after SIGTSTP (range {min(t90):.1f} to {max(t90):.1f} s).")
    if tback:
        cap.append(f"(c) After SIGCONT the power is back at 90% after {st.median(tback):.1f} s (range {min(tback):.1f} to {max(tback):.1f} s).")
    if busy_note:
        k, n_all, gpus, w_stuck, w_rest = busy_note
        cap.append(f"In {k} of {n_all} pauses, {gpus} GPUs stayed busy for the whole pause although no process ran "
                   f"(GPU busy above 50% in the last {a.tail:g} s). The sockets then drew {w_stuck:.0f} W"
                   + (f", against {w_rest:.0f} W when no GPU stayed busy." if w_rest is not None else "."))
    cap.append(f"(b), (c): one line per repetition. Sampler at {meta.get('hz'):g} Hz.")
    with open(out + ".caption.txt", "w") as f:
        f.write("\n".join(cap) + "\n")
    print("\n".join(cap))
    print("written:", out + ".pdf, .png, .caption.txt")


if __name__ == "__main__":
    main()
