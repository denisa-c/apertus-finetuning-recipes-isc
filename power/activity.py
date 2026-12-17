#!/usr/bin/env python3
"""What the GPUs and the processor cores do in each state of a run.

  python power/activity.py --run "CPU job=campaigns/paper_rest/x1" --run "LoRA 4 GPUs=campaigns/paper_lora/x3" --out power/figures_paper/activity

Per run and state (idle, loaded, work, paused), from the last --tail seconds of the state in every measured repetition:
  gpus_busy        number of GPUs with a mean gpu_busy_percent above 50
  gpu_busy_pct     mean gpu_busy_percent over the four GPUs
  gpu_clock_MHz    mean GPU clock (freq1_input, sclk) over the four GPUs
  mem_clock_MHz    mean memory clock (freq2_input, mclk) over the four GPUs
  cores_not_idle   number of cores minus the mean number of cores in an idle state. From the idle-time
                   counters of all cores (cpuidle), so it is an average: it does not say which cores.
  sockets_W        sum of the four socket sensors
Each cell is the median over the repetitions with the lowest and highest repetition in brackets.
The first repetition (warm-up) is left out. "work" is the work phase before the pause (work1).
"""
import argparse
import collections
import csv
import os
import statistics as st

STATES = {"idle": "idle", "loaded": "loaded", "work1": "work", "paused": "paused"}
CORES = 96


def analyse(run, tail):
    rows = [r for r in csv.DictReader(open(os.path.join(run, "states.csv"))) if r["kind"] == "state"]
    wins = []
    for i, r in enumerate(rows[:-1]):
        if r["name"] in STATES and r["rep"] != "0":
            a, b = float(r["t_wall"]), float(rows[i + 1]["t_wall"])
            if r["name"] == "paused":
                b = min(b, a + 120)          # long pauses: the same window as the pauses of 120 s
            wins.append((STATES[r["name"]], int(r["rep"]), max(a, b - tail), b))
    acc = collections.defaultdict(lambda: collections.defaultdict(list))   # (state, rep) -> source -> values
    idle = collections.defaultdict(list)                                    # (state, rep) -> (t, us)
    with open(os.path.join(run, "power.csv")) as f:
        for r in csv.DictReader(f):
            s = r["source"]
            cpu = s == "cpuidle:all_states_us"
            if not (cpu or s.startswith("amdgpu")):
                continue
            t = float(r["t_wall"])
            for state, rep, a, b in wins:
                if a <= t < b:
                    if cpu:
                        idle[(state, rep)].append((t, float(r["value"])))
                    else:
                        acc[(state, rep)][s].append(float(r["value"]))
    out = collections.defaultdict(lambda: collections.defaultdict(list))    # state -> metric -> one value per repetition
    for (state, rep), src in sorted(acc.items()):
        def per_gpu(suffix, scale=1.0):
            return [st.mean(v) / scale for k, v in sorted(src.items()) if k.endswith(suffix)]
        busy = per_gpu("gpu_busy_percent")
        o = out[state]
        o["gpus_busy"].append(sum(1 for b in busy if b > 50))
        o["gpu_busy_pct"].append(st.mean(busy))
        o["gpu_clock_MHz"].append(st.mean(per_gpu("freq1_input:sclk", 1e6)))
        o["mem_clock_MHz"].append(st.mean(per_gpu("freq2_input:mclk", 1e6)))
        o["sockets_W"].append(sum(per_gpu("power1_input:PPT", 1e6)))
        p = idle.get((state, rep), [])
        if len(p) > 1:
            o["cores_not_idle"].append(CORES - (p[-1][1] - p[0][1]) / ((p[-1][0] - p[0][0]) * 1e6))
    return out


def cell(v, d):
    if not v:
        return "-"
    f = f"{{:.{d}f}}"
    return f"{f.format(st.median(v))} [{f.format(min(v))} to {f.format(max(v))}]"


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", action="append", required=True, help="label=folder")
    p.add_argument("--tail", type=float, default=30)
    p.add_argument("--out")
    a = p.parse_args()
    metrics = [("gpus_busy", 1), ("gpu_busy_pct", 1), ("gpu_clock_MHz", 0), ("mem_clock_MHz", 0), ("cores_not_idle", 1), ("sockets_W", 0)]
    md = ["| job | state | repetitions | " + " | ".join(m for m, _ in metrics) + " |", "|---|---|---|" + "---|" * len(metrics)]
    flat = []
    for item in a.run:
        label, _, folder = item.partition("=")
        res = analyse(folder, a.tail)
        for state in ("idle", "loaded", "work", "paused"):
            if state not in res:
                continue
            o = res[state]
            md.append(f"| {label} | {state} | {len(o['sockets_W'])} | " + " | ".join(cell(o[m], d) for m, d in metrics) + " |")
            for i in range(len(o["sockets_W"])):
                flat.append(dict(job=label, state=state, repetition=i + 1,
                                 **{m: (round(o[m][i], 2) if i < len(o[m]) else "") for m, _ in metrics}))
    md += ["", f"Mean of the last {a.tail:g} s of a state. Median over the measured repetitions, lowest and highest in brackets.",
           f"cores_not_idle: {CORES} minus the mean number of cores in an idle state."]
    print("\n".join(md))
    if a.out:
        with open(a.out + ".md", "w") as f:
            f.write("\n".join(md) + "\n")
        with open(a.out + ".csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(flat[0]))
            w.writeheader()
            w.writerows(flat)


if __name__ == "__main__":
    main()
