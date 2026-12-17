#!/usr/bin/env python3
"""Turn one run folder into the numbers of the paper.

  python power/analyze.py runs/x3_lora4 --reference runs/x3_lora4_ref

Reads   <run>/power.csv, power.csv.sources.json, states.csv, repNN/steps_rank*.csv, repNN/loss_rank0.csv
Writes  <run>/analysis/summary.md        everything, readable
        <run>/analysis/states.csv        power per state and counter
        <run>/analysis/states.tex        the same as a LaTeX table
        <run>/analysis/timing.csv        how fast the power falls and returns, per repetition
        <run>/analysis/fig_states.pdf    power over time, one line per repetition (needs matplotlib)

Definitions, as in the paper:
  power of a state    mean over the last 30 s of the state (--tail), then mean over the repetitions
  repetition 0        warms the node up and is left out (--keep-warmup keeps it)
  time to fall        from SIGTSTP until the power is within 5 W of the paused level (--band),
                      and until 90% of the drop has happened
  time to return      from SIGCONT until the power is back at 90% of the level before the pause
Standard library only. matplotlib is optional.
"""
import argparse
import csv
import glob
import json
import os
import re
import statistics as st
from collections import defaultdict

STATE_ORDER = ["idle", "loaded", "work", "paused"]
NODE_MAX_W = 5000  # a node power reading above this is a fault of the counter, not a measurement
STATE_LABEL = {"idle": "Idle, no program loaded", "loaded": "Program loaded, not working",
               "work": "Working", "paused": "Paused"}


def mean(x):
    return sum(x) / len(x) if x else float("nan")


def load_power(run):
    """Return {source: [(t, value)]} in watts (or native unit), plus units and scopes."""
    with open(os.path.join(run, "power.csv.sources.json")) as f:
        meta = json.load(f)
    info = {s["name"]: (s["unit"], s["scope"]) for s in meta["sources"]}
    slow = meta.get("slow", {})
    raw, ticks = defaultdict(list), defaultdict(list)
    with open(os.path.join(run, "power.csv")) as f:
        for row in csv.DictReader(f):
            try:
                raw[row["source"]].append((float(row["t_wall"]), float(row["value"])))
                ticks[row["source"]].append(int(row["tick"]))
            except (ValueError, TypeError):
                continue  # a row cut off when the job ended
    series, units, scopes, tick_of = {}, {}, {}, {}
    for name, pts in raw.items():
        if name in info:
            unit, scope = info[name]
        elif name in slow:
            unit, scope = slow[name]["unit"], slow[name]["scope"]
        elif name.startswith("amd-smi:"):
            unit, scope = "W", "gpu_socket_tool"
        else:
            unit, scope = "?", "other"
        tk = ticks[name]
        if unit == "uW":
            pts, unit = [(t, v / 1e6) for t, v in pts], "W"
        elif unit == "uJ":  # energy counter: power is the difference over time, a wrap gives a negative step
            pts2, tk2 = [], []
            for (t0, v0), (t1, v1), k in zip(pts, pts[1:], tk[1:]):
                if v1 >= v0 and t1 > t0:
                    pts2.append((t1, (v1 - v0) / 1e6 / (t1 - t0)))
                    tk2.append(k)
            pts, tk, unit = pts2, tk2, "W"
            if scope == "node":
                # The energy counter of Slurm can go wrong (node002, job 3454). Its steps then grow by one
                # normal step at every reading, as if each reading added the energy since a fixed moment
                # in the past, and reach values that would mean tens of kW. The first steps of such a
                # ramp still look plausible. So when one reading is impossible, leave out everything
                # from one minute before it to the end of the run, and count what was left out.
                first_bad = next((t for t, v in pts if v > NODE_MAX_W), None)
                keep = [i for i, (t, _) in enumerate(pts) if first_bad is None or t < first_bad - 60]
                meta.setdefault("node_readings_dropped", {})[name] = len(pts) - len(keep)
                pts, tk = [pts[i] for i in keep], [tk[i] for i in keep]
        series[name], units[name], scopes[name], tick_of[name] = pts, unit, scope, tk
    # sums over the sockets, tick by tick, only where every member has a value
    for scope, label in (("gpu_socket", "SUM gpu_socket"), ("cpu_socket", "SUM cpu_socket")):
        members = [n for n in series if scopes[n] == scope and units[n] == "W"]
        if len(members) > 1:
            by_tick = defaultdict(dict)
            for n in members:
                for k, (t, v) in zip(tick_of[n], series[n]):
                    by_tick[k][n] = (t, v)
            pts = [(mean([tv[0] for tv in d.values()]), sum(tv[1] for tv in d.values()))
                   for k, d in sorted(by_tick.items()) if len(d) == len(members)]
            series[label], units[label], scopes[label] = pts, "W", scope + "_sum"
    return series, units, scopes, meta


def load_states(run):
    """Return state intervals [(rep, name, t0, t1)] and events [(rep, name, t)]."""
    rows = list(csv.DictReader(open(os.path.join(run, "states.csv"))))
    states = [(int(r["rep"]), r["name"], float(r["t_wall"])) for r in rows if r["kind"] == "state"]
    events = [(int(r["rep"]), r["name"], float(r["t_wall"])) for r in rows if r["kind"] == "event"]
    intervals = [(rep, name, t0, nxt[2]) for (rep, name, t0), nxt in zip(states, states[1:]) if name != "end"]
    return intervals, events


def window(pts, t0, t1):
    return [v for t, v in pts if t0 <= t < t1]


def state_table(series, intervals, tail, skip_rep0):
    """{source: {state: [value per repetition]}} using the last `tail` seconds of each state."""
    table = defaultdict(lambda: defaultdict(list))
    for name, pts in series.items():
        per_rep = defaultdict(lambda: defaultdict(list))
        for rep, state, t0, t1 in intervals:
            if skip_rep0 and rep == 0:
                continue
            base = re.sub(r"\d+$", "", state)
            if base not in STATE_ORDER:
                continue
            vals = window(pts, max(t0, t1 - tail), t1)
            if vals:
                per_rep[rep][base].append(mean(vals))
        for rep in sorted(per_rep):
            for state, vals in per_rep[rep].items():
                table[name][state].append(mean(vals))  # work1..3 of one repetition count as one value
    return table


def timing(pts, intervals, events, tail, band, skip_rep0):
    rows = []
    reps = sorted({r for r, *_ in intervals})
    for rep in reps:
        if skip_rep0 and rep == 0:
            continue
        iv = {s: (t0, t1) for r, s, t0, t1 in intervals if r == rep}
        ev = {n: t for r, n, t in events if r == rep}
        if not {"work1", "paused", "work2"} <= set(iv) or "signal_tstp" not in ev or "signal_cont" not in ev:
            continue
        work = mean(window(pts, max(iv["work1"][0], iv["work1"][1] - tail), iv["work1"][1]))
        paused = mean(window(pts, max(iv["paused"][0], iv["paused"][1] - tail), iv["paused"][1]))
        after = mean(window(pts, max(iv["work2"][0], iv["work2"][1] - tail), iv["work2"][1]))
        drop = work - paused
        t_tstp, t_cont = ev["signal_tstp"], ev["signal_cont"]
        fall = [(t, v) for t, v in pts if t_tstp <= t < iv["paused"][1]]
        rise = [(t, v) for t, v in pts if t_cont <= t < iv["work2"][1]]
        first = lambda seq, cond: next((t for t, v in seq if cond(v)), None)
        t_band = first(fall, lambda v: abs(v - paused) <= band)
        t_90 = first(fall, lambda v: v <= work - 0.9 * drop)
        t_back = first(rise, lambda v: v >= paused + 0.9 * drop)
        d = lambda t, ref: round(t - ref, 2) if t is not None else None
        rows.append(dict(rep=rep, work_W=round(work, 1), paused_W=round(paused, 1), work_after_W=round(after, 1),
                         s_to_within_band=d(t_band, t_tstp), s_to_90pct_drop=d(t_90, t_tstp),
                         s_back_to_90pct=d(t_back, t_cont)))
    return rows


def read_steps(path):
    out = []
    with open(path) as f:
        for row in csv.DictReader(f):
            if row.get("event") == "step":
                out.append((int(row["step"]), float(row["t_wall"])))
    return out


def read_loss(path):
    with open(path) as f:
        return {int(r["step"]): r["loss"] for r in csv.DictReader(f) if r.get("loss")}


def workload_checks(run, reference, intervals, events, skip_rep0):
    lines = []
    ref_loss = None
    if reference:
        cands = sorted(glob.glob(os.path.join(reference, "rep*", "loss_rank0.csv")))
        if cands:
            ref_loss = read_loss(cands[-1])
            lines.append(f"Reference run: `{cands[-1]}`, {len(ref_loss)} steps with a loss.\n")
    head = ["| rep | steps | steps/s work1 | work2 | work3 | steps during pause | longest step gap (s) | loss compared | identical | max abs diff |",
            "|---|---|---|---|---|---|---|---|---|---|"]
    found = False
    for rep_dir in sorted(glob.glob(os.path.join(run, "rep*"))):
        rep = int(rep_dir[-2:])
        if skip_rep0 and rep == 0:
            continue
        sfile = os.path.join(rep_dir, "steps_rank0.csv")
        if not os.path.exists(sfile):
            continue
        if not found:
            lines += head
        found = True
        steps = read_steps(sfile)
        iv = {s: (t0, t1) for r, s, t0, t1 in intervals if r == rep}
        rate = lambda s: f"{sum(1 for _, t in steps if iv[s][0] <= t < iv[s][1]) / (iv[s][1] - iv[s][0]):.2f}" if s in iv else "-"
        ev = {n: t for r, n, t in events if r == rep}
        in_pause = "-"
        if "signal_stop" in ev and "signal_cont" in ev:
            in_pause = str(sum(1 for _, t in steps if ev["signal_stop"] <= t < ev["signal_cont"]))
        gap = max((b[1] - a[1] for a, b in zip(steps, steps[1:])), default=0)
        cmp_n = same = "-"
        diff = "-"
        lfile = os.path.join(rep_dir, "loss_rank0.csv")
        if ref_loss and os.path.exists(lfile):
            loss = read_loss(lfile)
            common = sorted(set(loss) & set(ref_loss))
            cmp_n = len(common)
            same = sum(1 for s in common if loss[s] == ref_loss[s])
            diff = f"{max((abs(float(loss[s]) - float(ref_loss[s])) for s in common), default=0):.3g}"
        lines.append(f"| {rep} | {len(steps)} | {rate('work1')} | {rate('work2')} | {rate('work3')} | {in_pause} | {gap:.1f} | {cmp_n} | {same} | {diff} |")
    gaps = sorted(glob.glob(os.path.join(run, "rep*", "gaps_*.csv")))
    if gaps:
        found = True
        lines.append("")
        lines.append("CPU job: time from SIGTSTP until each process stood still (from `gaps_*.csv`).\n")
        lines.append("| rep | processes stopped | last process stopped after (ms) | median (ms) |")
        lines.append("|---|---|---|---|")
        by_rep = defaultdict(list)
        for g in gaps:
            rep = int(os.path.basename(os.path.dirname(g))[-2:])
            t_tstp = {n: t for r, n, t in events if r == rep}.get("signal_tstp")
            if t_tstp is None:
                continue
            for row in csv.DictReader(open(g)):
                if float(row["gap_s"]) > 1 and abs(float(row["t_wall_before"]) - t_tstp) < 5:
                    by_rep[rep].append(1e3 * (float(row["t_wall_before"]) - t_tstp))
        for rep, d in sorted(by_rep.items()):
            if not (skip_rep0 and rep == 0):
                lines.append(f"| {rep} | {len(d)} | {max(d):.1f} | {st.median(d):.1f} |")
    longp = sorted(glob.glob(os.path.join(run, "rep*", "result.json")))
    res = [json.load(open(f)) for f in longp]
    res = [r for r in res if r.get("protocol") == "longpause"]
    if res:
        found = True
        lines += ["", "Long pauses:\n", "| rep | pause (s) | alive after pause | training continued | exit code |", "|---|---|---|---|---|"]
        lines += [f"| {r['rep']} | {r.get('pause_seconds')} | {r.get('alive_after_pause')} | {r.get('continued')} | {r.get('exit_code')} |" for r in res]
    return lines if found else ["No workload logs found (idle run)."]


def figure(run, pts, intervals, skip_rep0, title):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    fig, ax = plt.subplots(figsize=(8, 3))
    for rep in sorted({r for r, *_ in intervals}):
        if skip_rep0 and rep == 0:
            continue
        iv = [(s, t0, t1) for r, s, t0, t1 in intervals if r == rep]
        ref = next((t0 for s, t0, _ in iv if s == "work1"), iv[0][1])
        xs = [(t - ref, v) for t, v in pts if iv[0][1] <= t < iv[-1][2]]
        ax.plot([x for x, _ in xs], [v for _, v in xs], lw=0.8, label=f"rep {rep}")
        if rep == max(r for r, *_ in intervals):
            for s, t0, _ in iv:
                ax.axvline(t0 - ref, color="0.6", lw=0.5, ls=":")
                ax.text(t0 - ref, ax.get_ylim()[1], " " + s, fontsize=6, va="top", rotation=90)
    ax.set_xlabel("time since the first work phase (s)")
    ax.set_ylabel("power (W)")
    ax.set_title(title, fontsize=8)
    ax.legend(fontsize=6, ncol=6, frameon=False)
    fig.tight_layout()
    out = os.path.join(run, "analysis", "fig_states.pdf")
    fig.savefig(out)
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run")
    p.add_argument("--reference", help="run folder of the never-paused reference run")
    p.add_argument("--tail", type=float, default=30)
    p.add_argument("--band", type=float, default=5, help="watts around the paused level")
    p.add_argument("--timing-source", help="counter for the timing and the figure (default: sum of the GPU sockets)")
    p.add_argument("--keep-warmup", action="store_true")
    a = p.parse_args()
    skip0 = not a.keep_warmup
    out_dir = os.path.join(a.run, "analysis")
    os.makedirs(out_dir, exist_ok=True)

    series, units, scopes, meta = load_power(a.run)
    intervals, events = load_states(a.run)
    if skip0 and {r for r, *_ in intervals} == {0}:
        skip0 = False  # a single repetition: nothing to leave out
    table = state_table(series, intervals, a.tail, skip0)

    watt = [n for n in series if units[n] == "W"]
    order = sorted(watt, key=lambda n: (not n.startswith("SUM"), scopes[n], n))
    md = [f"# Analysis of `{a.run}`", "",
          f"Host {meta.get('host')}, sampler at {meta.get('hz')} Hz. Power of a state: mean of its last {a.tail:g} s, "
          f"then mean over {'the measured repetitions (repetition 0 left out)' if skip0 else 'all repetitions'}.", "",
          "## Power per state (W)", "",
          "Mean, with the lowest and highest repetition in brackets.", "",
          "| counter | scope | " + " | ".join(STATE_LABEL[s] for s in STATE_ORDER) + " | freed by pause (working - paused) | share of working | idle gap (paused - idle) |",
          "|---|---|" + "---|" * (len(STATE_ORDER) + 3)]
    csv_rows, tex_rows = [], []
    for n in order:
        cells, m = [], {}
        for s in STATE_ORDER:
            v = table[n].get(s, [])
            m[s] = mean(v) if v else None
            cells.append(f"{mean(v):.1f} ({min(v):.1f} to {max(v):.1f}, n={len(v)})" if v else "-")
        freed = m["work"] - m["paused"] if m["work"] is not None and m["paused"] is not None else None
        gap = m["paused"] - m["idle"] if m["paused"] is not None and m["idle"] is not None else None
        share = 100 * freed / m["work"] if freed is not None and m["work"] else None
        f = lambda x, u="": f"{x:.1f}{u}" if x is not None else "-"
        md.append(f"| {n} | {scopes[n]} | " + " | ".join(cells) + f" | {f(freed)} | {f(share, '%')} | {f(gap)} |")
        csv_rows.append(dict(counter=n, scope=scopes[n], **{s + "_W": f(m[s]) for s in STATE_ORDER},
                             freed_W=f(freed), freed_share_pct=f(share), idle_gap_W=f(gap)))
        tex_rows.append(n.replace("_", r"\_") + " & " + " & ".join(f(m[s]) for s in STATE_ORDER) + r" \\")
    md += ["", "Do not add a `gpu_socket` counter and a `cpu_socket` counter of the same socket before you know "
               "what each one covers. On the MI300A, the GPU sensor may already report the whole socket."]

    other = [n for n in series if units[n] != "W" and table[n]]
    if other:
        md += ["", "## Other counters per state", "", "| counter | unit | " + " | ".join(STATE_ORDER) + " |", "|---|---|" + "---|" * len(STATE_ORDER)]
        for n in sorted(other):
            md.append(f"| {n} | {units[n]} | " + " | ".join(f"{mean(table[n][s]):.4g}" if table[n].get(s) else "-" for s in STATE_ORDER) + " |")
    idle = series.get("cpuidle:deepest_state_us")
    if idle and meta.get("ncpu"):
        md += ["", "## Share of time the cores spend in their deepest idle state", "", "| rep | state | share |", "|---|---|---|"]
        for rep, state, t0, t1 in intervals:
            w = [(t, v) for t, v in idle if t0 <= t < t1]
            if len(w) > 1 and not (skip0 and rep == 0):
                share = (w[-1][1] - w[0][1]) / 1e6 / (w[-1][0] - w[0][0]) / meta["ncpu"]
                md.append(f"| {rep} | {state} | {100 * share:.1f}% |")

    src = a.timing_source or next((n for n in ("SUM gpu_socket", "SUM cpu_socket") if n in series), order[0] if order else None)
    trows = timing(series[src], intervals, events, a.tail, a.band, skip0) if src else []
    md += ["", "## How fast", "", f"Counter: `{src}`. The sampler period limits the resolution to {1 / meta.get('hz', 1):.2f} s.", ""]
    if trows:
        keys = list(trows[0])
        md += ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
        md += ["| " + " | ".join(str(r[k]) for k in keys) + " |" for r in trows]
        with open(os.path.join(out_dir, "timing.csv"), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=keys)
            w.writeheader()
            w.writerows(trows)
    else:
        md.append("No pause in this run.")

    md += ["", "## Workload", ""] + workload_checks(a.run, a.reference, intervals, events, skip0)

    if csv_rows:
        with open(os.path.join(out_dir, "states.csv"), "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(csv_rows[0]))
            w.writeheader()
            w.writerows(csv_rows)
        with open(os.path.join(out_dir, "states.tex"), "w") as fh:
            fh.write("% power per state in W, from power/analyze.py\n\\begin{tabular}{@{}lrrrr@{}}\n\\toprule\nCounter & "
                     + " & ".join(s.capitalize() for s in STATE_ORDER) + " \\\\\n\\midrule\n" + "\n".join(tex_rows) + "\n\\bottomrule\n\\end{tabular}\n")
    fig = figure(a.run, series[src], intervals, skip0, src) if src else None
    if fig:
        md += ["", f"Figure: `{fig}`"]
    with open(os.path.join(out_dir, "summary.md"), "w") as fh:
        fh.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
