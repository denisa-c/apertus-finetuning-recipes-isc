#!/usr/bin/env python3
"""Every pause of one or more runs: where in the training step it fell, and how many GPUs stayed busy.

  python power/pause_phase.py campaigns/paper_lora/x3 campaigns/paper_rest/x4 [--out pauses]

One line per pause:
  time in step    seconds from the last finished training step (rank 0) to SIGSTOP
  step            median length of the training steps before the pause
  busy GPUs       GPUs with a mean gpu_busy_percent above 50 in the last seconds of the pause (--tail)
  sockets         sum of the socket sensors, mean of the last --tail seconds of the pause
  sockets, -60 s  the same sum, mean of the pause without its first 60 s (only for pauses of 120 s or more)
  work            sum of the socket sensors in the last --tail seconds of the work phase before the pause
  freed           work minus paused, for the sockets and for the whole node (energy counter of Slurm)
After the table: per run, the number of pauses with a busy GPU with its 95% interval (Wilson), the pauses
by number of busy GPUs, and the mean, lowest and highest freed power.
It works for every protocol, also for manypause (many pauses in one repetition).
With --out it also writes <out>.md and <out>.csv.
"""
import argparse
import collections
import csv
import os
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402


def pauses_of(run):
    ev = list(csv.DictReader(open(os.path.join(run, "states.csv"))))
    states = [r for r in ev if r["kind"] == "state"]
    stops = [float(r["t_wall"]) for r in ev if r["name"] == "signal_stop"]
    out = []
    for i, r in enumerate(states[:-1]):
        if r["name"] != "paused":
            continue
        a, b = float(r["t_wall"]), float(states[i + 1]["t_wall"])
        stop = next((t for t in stops if a <= t < b), a)
        prev = float(states[i - 1]["t_wall"]) if i > 0 else a
        work = next((float(states[j]["t_wall"]) for j in range(i - 1, -1, -1) if states[j]["name"].startswith("work")), prev)
        work_end = next((float(states[j + 1]["t_wall"]) for j in range(i - 1, -1, -1) if states[j]["name"].startswith("work")), a)
        out.append(dict(rep=int(r["rep"]), start=a, end=b, stop=stop, held=i > 0 and states[i - 1]["name"] == "loaded",
                        work_start=work, work_end=work_end))
    return out


def step_times(run, rep):
    try:
        with open(os.path.join(run, f"rep{rep:02d}", "steps_rank0.csv")) as f:
            return [float(r["t_wall"]) for r in csv.DictReader(f) if r["event"] == "step"]
    except OSError:
        return []


def analyse(run, tail):
    ps = pauses_of(run)
    for p in ps:
        p["tail"] = min(tail, (p["end"] - p["start"]) / 2)
        p["busy"], p["watt"], p["watt60"] = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list)
        p["wwork"] = collections.defaultdict(list)
        p["wtail"] = min(tail, (p["work_end"] - p["work_start"]) / 2)
    with open(os.path.join(run, "power.csv")) as f:
        for r in csv.DictReader(f):
            s = r["source"]
            if not s.startswith("amdgpu"):
                continue
            t = float(r["t_wall"])
            for p in ps:
                if s.endswith("PPT") and p["work_end"] - p["wtail"] <= t < p["work_end"]:
                    p["wwork"][s.split(":")[1]].append(float(r["value"]) / 1e6)
                if not p["start"] <= t < p["end"]:
                    continue
                gpu = s.split(":")[1]
                last = t >= p["end"] - p["tail"]
                if s.endswith("gpu_busy_percent") and last:
                    p["busy"][gpu].append(float(r["value"]))
                elif s.endswith("PPT"):
                    if last:
                        p["watt"][gpu].append(float(r["value"]) / 1e6)
                    if t >= p["start"] + 60:
                        p["watt60"][gpu].append(float(r["value"]) / 1e6)
    # the whole node, from the energy counter (same filter as in the other analyses)
    try:
        series, units, scopes, _ = analyze.load_power(run)
        node = next((series[k] for k in series if scopes[k] == "node" and units[k] == "W"), None)
    except Exception:
        node = None

    def node_mean(a, b):
        v = [w for t, w in node if a <= t < b] if node else []
        return st.mean(v) if v else None
    rows = []
    for n, p in enumerate(ps):
        sock_paused = sum(st.mean(v) for v in p["watt"].values())
        sock_work = sum(st.mean(v) for v in p["wwork"].values()) if p["wwork"] else None
        node_paused = node_mean(p["end"] - p["tail"], p["end"])
        node_work = node_mean(p["work_end"] - p["wtail"], p["work_end"])
        ts = step_times(run, p["rep"])
        before = [t for t in ts if t <= p["stop"]]
        gaps = [y - x for x, y in zip(before, before[1:]) if y - x < 120]   # leave out gaps that contain a pause
        busy = sorted(g for g, v in p["busy"].items() if v and st.mean(v) > 50)
        long = p["end"] - p["start"] >= 120 and p["watt60"]
        rows.append(dict(run=run, rep=p["rep"], pause=n, paused_from="hold between steps" if p["held"] else "work",
                         pause_s=round(p["end"] - p["start"]),
                         time_in_step_s=round(p["stop"] - before[-1], 1) if before else "",
                         step_s=round(st.median(gaps), 1) if gaps else "",
                         busy_gpus=len(busy), which=" ".join(busy) or "-",
                         sockets_W=round(sock_paused),
                         sockets_without_first_60s_W=round(sum(st.mean(v) for v in p["watt60"].values())) if long else "",
                         work_sockets_W=round(sock_work) if sock_work else "",
                         freed_sockets_W=round(sock_work - sock_paused) if sock_work else "",
                         node_W=round(node_paused) if node_paused else "", work_node_W=round(node_work) if node_work else "",
                         freed_node_W=round(node_work - node_paused) if node_paused and node_work else ""))
    return rows


def wilson(k, n, z=1.96):
    """95% interval of a share k of n (Wilson score interval)."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return max(0.0, c - h), min(1.0, c + h)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+")
    p.add_argument("--tail", type=float, default=30)
    p.add_argument("--out")
    a = p.parse_args()
    rows = [r for run in a.runs for r in analyse(run, a.tail)]
    head = list(rows[0])
    md = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(str(r[h]) for h in head) + " |" for r in rows]
    md += ["", "Pauses with at least one busy GPU, per run (with the 95% interval of the share, Wilson):"]
    for run in a.runs:
        mine = [r for r in rows if r["run"] == run]
        k, n = sum(1 for r in mine if r["busy_gpus"]), len(mine)
        lo, hi = wilson(k, n)
        md.append(f"- {run}: {k} of {n} ({100 * k / n:.0f}%, 95% interval {100 * lo:.0f}% to {100 * hi:.0f}%)")
        by = collections.Counter(r["busy_gpus"] for r in mine)
        md.append("  - by number of busy GPUs: " + ", ".join(f"{b} busy: {by[b]} pauses, sockets "
                  f"{st.mean(r['sockets_W'] for r in mine if r['busy_gpus'] == b):.0f} W" for b in sorted(by)))
        for key, name in (("sockets_W", "paused, sockets"), ("freed_sockets_W", "freed, sockets"), ("node_W", "paused, node"), ("freed_node_W", "freed, node")):
            v = [r[key] for r in mine if r[key] != ""]
            if v:
                md.append(f"  - {name}: median {st.median(v):.0f} W, lowest {min(v)}, highest {max(v)}, mean {st.mean(v):.0f} W (n = {len(v)})")
    print("\n".join(md))
    if a.out:
        with open(a.out + ".md", "w") as f:
            f.write("\n".join(md) + "\n")
        with open(a.out + ".csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=head)
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
