#!/usr/bin/env python3
"""Check that one run folder followed the measurement protocol.

  python power/check_run.py runs/x3_states_12345

Run it after every job, before power/analyze.py. It answers:
  1. Did the sampler record at the requested rate, without holes, also during the pause?
  2. Did every repetition go through the same states, with every signal sent?
  3. Did the workload really stand still during the pause, and work in every work phase?
  4. Did the workload end cleanly?
  5. Do the power levels make sense (working above paused, work phases alike)?
  6. Was the node free of other jobs?

Every line is PASS, WARN or FAIL. The exit code is 1 if any line is FAIL.
Standard library only.
"""
import argparse
import csv
import glob
import json
import os
import re
import statistics as st
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402

RESULTS = []


def report(level, text):
    RESULTS.append(level)
    print(f"{level:4}  {text}")


def check(ok, text, warn_only=False):
    report("PASS" if ok else "WARN" if warn_only else "FAIL", text)
    return ok


def sampler_checks(run, meta, intervals):
    hz = float(meta.get("hz", 0) or 0)
    names = [s["name"] for s in meta.get("sources", [])]
    check(bool(names), f"sampler recorded {len(names)} fast counters: {', '.join(names) or 'none'}")
    if not names or not hz:
        return
    first = names[0]
    times, counts = [], {}
    with open(os.path.join(run, "power.csv")) as f:
        for row in csv.DictReader(f):
            counts[row["source"]] = counts.get(row["source"], 0) + 1
            if row["source"] == first:
                try:
                    times.append(float(row["t_wall"]))
                except (TypeError, ValueError):
                    pass
    if not check(len(times) > 10, f"{len(times)} samples of `{first}`"):
        return
    missing = [n for n in names if counts.get(n, 0) < 0.99 * len(times)]
    check(not missing, "every fast counter has a value in (almost) every sample"
          + (f". Short: {missing}" if missing else ""))
    gaps = [b - a for a, b in zip(times, times[1:])]
    check(hz <= 7 or meta.get("host") == "made-up" or "mock" in first,
          f"sampler rate {hz:g} Hz is not above 7 Hz (faster reading raises the idle power of the sampler's socket)", warn_only=True)
    med, period = st.median(gaps), 1 / hz
    check(abs(med - period) <= 0.1 * period, f"median sample period {1e3 * med:.1f} ms (requested {1e3 * period:.1f} ms)")
    worst = max(range(len(gaps)), key=gaps.__getitem__)
    where = next((f"rep {r} {s}" for r, s, t0, t1 in intervals if t0 <= times[worst] < t1), "outside the states")
    text = f"longest hole between two samples {gaps[worst]:.2f} s ({where})"
    if gaps[worst] <= 3 * period:
        report("PASS", text)
    else:
        report("WARN" if gaps[worst] <= 1.0 else "FAIL", text + ". The sampler was held up.")
    late = sum(1 for g in gaps if g > 1.5 * period)
    check(late <= 0.01 * len(gaps), f"{late} of {len(gaps)} samples came more than half a period late", warn_only=True)
    if intervals:
        check(times[0] <= intervals[0][2] and times[-1] >= intervals[-1][3] - 2 * period,
              "the sampler covers the run from the first state to the last")
    for rep, state, t0, t1 in intervals:
        if state == "paused":
            n = sum(1 for t in times if t0 <= t < t1)
            check(n >= 0.9 * (t1 - t0) * hz,
                  f"rep {rep}: {n} samples during the pause of {t1 - t0:.0f} s (the pause did not stop the sampler)")
    slow = sorted(n for n in counts if n not in names)
    for n in slow:
        report("PASS", f"slow counter `{n}`: {counts[n]} values")
    for k in meta.get("slow", {}):
        if not k.endswith("*") and k not in counts:
            report("FAIL", f"slow counter `{k}` was requested but gave no value (see the job log)")


def protocol_checks(intervals, events, tail):
    reps = sorted({r for r, *_ in intervals})
    seqs = {rep: [s for r, s, *_ in intervals if r == rep] for rep in reps}
    check(len({tuple(v) for v in seqs.values()}) == 1,
          f"{len(reps)} repetitions, all with the same states: {' > '.join(seqs[reps[0]])}")
    dur = {}
    for rep, state, t0, t1 in intervals:
        dur.setdefault(state, []).append(t1 - t0)
    for state, d in dur.items():
        if state in ("startup", "ending", "to_loaded"):
            continue
        check(max(d) - min(d) <= 2.0, f"state {state}: {min(d):.1f} to {max(d):.1f} s in every repetition")
        if re.sub(r"\d+$", "", state) in analyze.STATE_ORDER:
            check(min(d) >= tail, f"state {state} is at least as long as the averaging window ({tail:g} s)", warn_only=True)
    paused = "paused" in seqs[reps[0]]
    for rep in reps:
        ev = {n: t for r, n, t in events if r == rep}
        names = [n for r, n, _ in events if r == rep]
        if paused:
            ok = all(k in ev for k in ("signal_tstp", "signal_stop", "signal_cont"))
            if check(ok, f"rep {rep}: SIGTSTP, SIGSTOP and SIGCONT were sent"):
                check(ev["signal_tstp"] < ev["signal_stop"] < ev["signal_cont"],
                      f"rep {rep}: SIGSTOP came {ev['signal_stop'] - ev['signal_tstp']:.2f} s after SIGTSTP, "
                      f"SIGCONT {ev['signal_cont'] - ev['signal_stop']:.1f} s after SIGSTOP")
        failed = [n for n in names if "_failed_" in n]
        check(not failed, f"rep {rep}: every signal command succeeded" + (f". Found: {failed}" if failed else ""))
        if "signal_tstp_done" in ev:
            lat = max(ev[k + "_done"] - ev[k] for k in ("signal_tstp", "signal_stop", "signal_cont") if k + "_done" in ev and k in ev)
            check(lat <= 0.5, f"rep {rep}: the slowest signal command took {1e3 * lat:.0f} ms", warn_only=True)
        bad = [n for n in names if n.startswith("workload_exited") or n in ("forced_end", "hold_timeout")]
        check(not bad, f"rep {rep}: the workload ran until the driver ended it" + (f". Found: {bad}" if bad else ""))
        rcs = [n for n in names if n.startswith("workload_rc")]
        if seqs[rep] != ["idle"]:
            check(rcs == ["workload_rc0"], f"rep {rep}: the workload ended with exit code 0" + (f". Found: {rcs}" if rcs != ["workload_rc0"] else ""))
    return paused


def workload_checks(run, intervals, events):
    for rep_dir in sorted(glob.glob(os.path.join(run, "rep[0-9][0-9]"))):
        rep = int(rep_dir[-2:])
        iv = {s: (t0, t1) for r, s, t0, t1 in intervals if r == rep}
        ev = {n: t for r, n, t in events if r == rep}
        tstp, stop, cont = (ev.get(k) for k in ("signal_tstp", "signal_stop", "signal_cont"))
        # CPU job: one gap file per busy process
        gap_files = sorted(glob.glob(os.path.join(rep_dir, "gaps_*.csv")))
        if "to_loaded" in iv:
            report("PASS", f"rep {rep}: the job needed {iv['to_loaded'][1] - iv['to_loaded'][0]:.1f} s to enter the loaded state")
        if gap_files and stop and cont:
            delays, backs = [], []
            for g in gap_files:
                for row in csv.DictReader(open(g)):
                    before, after = float(row["t_wall_before"]), float(row["t_wall_after"])
                    if tstp - 1 <= before <= stop + 2 and after - before >= 0.8 * (cont - stop):
                        delays.append(before - tstp)
                        backs.append(after - cont)
                        break
            if check(len(delays) == len(gap_files), f"rep {rep}: {len(delays)} of {len(gap_files)} busy processes stood still for the whole pause"):
                at = "at SIGTSTP" if max(delays) < (stop - tstp) - 0.2 else "only at SIGSTOP"
                report("PASS", f"rep {rep}: last process stopped {1e3 * max(delays):.0f} ms after SIGTSTP ({at}), "
                               f"last one back {1e3 * max(backs):.0f} ms after SIGCONT")
        # training job: one step log per process (rank)
        step_files = sorted(glob.glob(os.path.join(rep_dir, "steps_rank*.csv")))
        last_steps = []
        for sfile in step_files:
            rank = re.search(r"rank(\d+)", sfile).group(1)
            rows = list(csv.DictReader(open(sfile)))
            steps = [(int(r["step"]), float(r["t_wall"])) for r in rows if r["event"] == "step"]
            holds = [float(r["t_wall"]) for r in rows if r["event"] == "hold_start"]
            hold_ends = [float(r["t_wall"]) for r in rows if r["event"] == "hold_end"]
            last_steps.append(steps[-1][0] if steps else 0)
            for s in ("work1", "work2", "work3"):
                if s in iv:
                    n = sum(1 for _, t in steps if iv[s][0] <= t < iv[s][1])
                    check(n > 0, f"rep {rep} rank {rank}: {n} training steps in {s}")
            if stop and cont:
                n = sum(1 for _, t in steps if stop + 0.5 <= t < cont)
                check(n == 0, f"rep {rep} rank {rank}: {n} training steps between SIGSTOP and SIGCONT (must be 0)")
                nxt = next((t for _, t in steps if t >= cont), None)
                if nxt:
                    report("PASS", f"rep {rep} rank {rank}: first step ended {nxt - cont:.2f} s after SIGCONT")
            if "loaded" in iv:
                l0, l1 = iv["loaded"]
                check(any(a <= l0 + 0.5 and b >= l1 - 0.5 for a, b in zip(holds, hold_ends)),
                      f"rep {rep} rank {rank}: the job did no work during the whole loaded state")
        holds = set()
        for sfile in step_files:
            holds |= {int(r["step"]) for r in csv.DictReader(open(sfile)) if r["event"] == "hold_start"}
        if len(step_files) > 1 and "loaded" in iv:
            check(len(holds) == 1, f"rep {rep}: all processes entered the loaded state after the same step ({sorted(holds)})")
        if len(step_files) > 1:
            check(max(last_steps) - min(last_steps) <= 1, f"rep {rep}: all {len(step_files)} processes reached the same step ({min(last_steps)} to {max(last_steps)})")
        if "work1" in iv and not gap_files and not step_files:
            report("FAIL", f"rep {rep}: no workload log (gaps_*.csv or steps_rank*.csv) in {rep_dir}")
        res = os.path.join(rep_dir, "result.json")
        if os.path.exists(res):
            r = json.load(open(res))
            if r.get("protocol") == "longpause":
                check(bool(r.get("continued")), f"rep {rep}: training continued after the pause of {r.get('pause_seconds')} s "
                      f"(step {r.get('steps_before_pause')} before, {r.get('steps_at_end')} at the end)")


def power_checks(run, intervals, tail, band, paused):
    series, units, scopes, _ = analyze.load_power(run)
    watt = [n for n in series if units[n] == "W"]
    if not check(bool(watt), f"{len(watt)} power series in watts"):
        return
    series, units, scopes, meta2 = analyze.load_power(run)
    for n, k in meta2.get("node_readings_dropped", {}).items():
        check(k == 0, f"`{n}`: {k} node readings left out: the energy counter of Slurm went wrong (a reading above {analyze.NODE_MAX_W} W). All readings from one minute before it are unused", warn_only=True)
    src = next((n for n in ("SUM gpu_socket", "SUM cpu_socket") if n in series), watt[0])
    for n in watt:
        vals = {v for _, v in series[n]}
        check(len(vals) > 1, f"`{n}` changes over the run ({len(vals)} different values)", warn_only=scopes[n] not in ("gpu_socket", "gpu_socket_sum"))
    multi = len({r for r, *_ in intervals}) > 1
    for n in watt:
        if scopes[n] == "node":
            nt = analyze.state_table({n: series[n]}, intervals, tail, multi)[n]
            nm = {s: analyze.mean(v) for s, v in nt.items()}
            if not check(bool(nm), f"`{n}` gives node power in the analysed states"):
                continue
            report("PASS", f"`{n}` (whole node): " + ", ".join(f"{s} {nm[s]:.0f} W" for s in analyze.STATE_ORDER if s in nm))
    table = analyze.state_table({src: series[src]}, intervals, tail, multi)[src]
    m = {s: analyze.mean(v) for s, v in table.items()}
    line = ", ".join(f"{s} {m[s]:.1f} W" for s in analyze.STATE_ORDER if s in m)
    report("PASS", f"`{src}`: {line}")
    idle = {n: analyze.mean(v["idle"]) for n, v in analyze.state_table(
        {n: series[n] for n in watt if scopes[n] == "gpu_socket"}, intervals, tail, multi).items() if v.get("idle")}
    if len(idle) > 2:
        med = st.median(idle.values())
        far = [f"{n} {w:.0f} W" for n, w in idle.items() if abs(w - med) > 0.2 * med]
        check(not far, f"idle power of every socket is within 20% of the median socket ({med:.0f} W)"
              + (f". Different: {', '.join(far)}. A sampler above 7 Hz causes this on its own socket" if far else ""), warn_only=True)
    if paused and "work" in m and "paused" in m:
        check(m["work"] - m["paused"] > band, f"working power is more than {band:g} W above paused power "
              f"({m['work'] - m['paused']:.1f} W freed)", warn_only=True)
    if "paused" in m and "idle" in m:
        check(m["paused"] >= m["idle"] - band, f"paused power is not below idle power ({m['paused'] - m['idle']:+.1f} W)", warn_only=True)
    # work phases of one repetition should agree: the job returns to the same level after pause and hold
    per = {}
    for rep, state, t0, t1 in intervals:
        if state.startswith("work") and not (multi and rep == 0):
            v = analyze.window(series[src], max(t0, t1 - tail), t1)
            if v:
                per.setdefault(rep, {})[state] = analyze.mean(v)
    spread = [100 * (max(d.values()) - min(d.values())) / max(d.values()) for d in per.values() if len(d) > 1]
    if spread:
        check(max(spread) <= 5, f"work phases of one repetition agree within {max(spread):.1f}% (limit 5%)", warn_only=True)
    for s in ("work", "paused", "idle"):
        v = table.get(s, [])
        if len(v) > 1 and analyze.mean(v):
            check(100 * (max(v) - min(v)) / analyze.mean(v) <= 5,
                  f"{s}: repetitions agree within {100 * (max(v) - min(v)) / analyze.mean(v):.1f}% (limit 5%)", warn_only=True)


def conditions_check(run):
    path = os.path.join(run, "conditions.txt")
    if not os.path.exists(path):
        return report("WARN", "no conditions.txt (run not started with run_states.sbatch)")
    txt = open(path).read()
    job = re.search(r"job=(\d+)", txt)
    block = txt.split("--- other jobs on the node")[-1].split("---")[0].strip().splitlines()
    others = [l for l in block if job and not l.startswith(job.group(1))]
    check(not others, "no other job ran on the node" + (f". Found: {others}" if others else ""))
    users = txt.split("--- other users on the node")[-1].split("---")[0].strip().splitlines()
    check(not users, f"{len(users)} login sessions on the node at the start", warn_only=True)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("run")
    p.add_argument("--tail", type=float, default=30, help="averaging window, as in analyze.py")
    p.add_argument("--band", type=float, default=5)
    a = p.parse_args()
    for f in ("power.csv", "power.csv.sources.json", "states.csv"):
        if not check(os.path.exists(os.path.join(a.run, f)), f"{f} exists"):
            sys.exit(1)
    meta = json.load(open(os.path.join(a.run, "power.csv.sources.json")))
    intervals, events = analyze.load_states(a.run)
    if not check(bool(intervals), f"states.csv holds {len(intervals)} states"):
        sys.exit(1)
    rows = list(csv.DictReader(open(os.path.join(a.run, "states.csv"))))
    check(rows[-1]["name"] == "end", "the driver reached the end of the protocol")
    print("--- sampler")
    sampler_checks(a.run, meta, intervals)
    print("--- protocol")
    paused = protocol_checks(intervals, events, a.tail)
    print("--- workload")
    workload_checks(a.run, intervals, events)
    print("--- power levels")
    power_checks(a.run, intervals, a.tail, a.band, paused)
    print("--- node")
    conditions_check(a.run)
    n = {k: RESULTS.count(k) for k in ("PASS", "WARN", "FAIL")}
    print(f"\n{n['PASS']} passed, {n['WARN']} warnings, {n['FAIL']} failed")
    sys.exit(1 if n["FAIL"] else 0)


if __name__ == "__main__":
    main()
