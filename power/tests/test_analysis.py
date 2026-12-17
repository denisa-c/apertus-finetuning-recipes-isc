#!/usr/bin/env python3
"""Does analyze.py return the right numbers? Test it on a run whose answer is known.

The test writes a made-up run folder: four socket counters and one energy counter, with
fixed power levels per state and a fixed shape of the fall and of the return. Then it
runs analyze.py and compares every number with the value it was built from.

  python power/tests/test_analysis.py [folder]
"""
import csv
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
HZ, WORK, OTHER, TAIL, REPS = 10, 20.0, 30.0, 10.0, 3
# watts per socket (four sockets), measured repetitions. Repetition 0 is 50 W higher: it must be left out.
LEVEL = {"idle": 100.0, "loaded": 105.0, "work": 150.0, "paused": 110.0, "startup": 120.0, "ending": 120.0}
RAPL_W = 50.0                      # constant power behind the energy counter
FALL_DELAY, FALL_RAMP = 0.5, 1.0   # after SIGTSTP: wait, then fall in a straight line
RISE_DELAY, RISE_RAMP = 0.3, 2.0   # after SIGCONT: wait, then rise in a straight line
STOP_DELAY = 2.0


def build(run):
    os.makedirs(run, exist_ok=True)
    t, rows, tstp, cont = 1_000_000.0, [], {}, {}
    for rep in range(REPS):
        for name, dur in (("startup", 5.0), ("work1", WORK), ("paused", OTHER), ("work2", WORK), ("loaded", OTHER),
                          ("work3", WORK), ("ending", 3.0), ("idle", OTHER)):
            rows.append((t, rep, "state", name))
            if name == "paused":       # as the driver: state mark first, then the signals
                tstp[rep] = t
                rows += [(t, rep, "event", "signal_tstp"), (t + STOP_DELAY, rep, "event", "signal_stop")]
            if name == "work2":
                cont[rep] = t
                rows.append((t, rep, "event", "signal_cont"))
            t += dur
    rows.append((t, REPS - 1, "state", "end"))
    with open(os.path.join(run, "states.csv"), "w") as f:
        f.write("t_wall,rep,kind,name\n")
        f.writelines(f"{tw:.4f},{rep},{kind},{name}\n" for tw, rep, kind, name in rows)
    states = [(tw, rep, name) for tw, rep, kind, name in rows if kind == "state"]

    def socket_watts(tw):
        tw0, rep, name = ([s for s in states if s[0] <= tw] or [(0, 0, "idle")])[-1]
        extra = 50.0 if rep == 0 else 0.0
        w, pz = LEVEL["work"] + extra, LEVEL["paused"] + extra
        since_tstp, since_cont = tw - tstp[rep], tw - cont[rep]
        if 0 <= since_tstp and since_cont < 0:
            frac = min(1.0, max(0.0, (since_tstp - FALL_DELAY) / FALL_RAMP))
            return w - frac * (w - pz)
        if 0 <= since_cont and name == "work2":
            frac = min(1.0, max(0.0, (since_cont - RISE_DELAY) / RISE_RAMP))
            return pz + frac * (w - pz)
        return LEVEL.get(name.rstrip("0123456789"), LEVEL["idle"]) + extra

    t0, t1 = rows[0][0] - 2, rows[-1][0] + 2
    with open(os.path.join(run, "power.csv"), "w") as f:
        f.write("tick,t_wall,t_mono,source,value\n")
        for k in range(int((t1 - t0) * HZ)):
            tw = t0 + k / HZ
            for i in range(4):
                f.write(f"{k},{tw:.4f},{tw - 999000:.4f},sock{i}:power1_input,{int(socket_watts(tw) * 1e6)}\n")
            f.write(f"{k},{tw:.4f},{tw - 999000:.4f},rapl:package-0,{int(RAPL_W * (tw - t0) * 1e6)}\n")
    meta = {"hz": HZ, "ncpu": 96, "host": "made-up", "slow": {},
            "sources": [dict(name=f"sock{i}:power1_input", unit="uW", scope="gpu_socket") for i in range(4)]
            + [dict(name="rapl:package-0", unit="uJ", scope="cpu_socket")]}
    json.dump(meta, open(os.path.join(run, "power.csv.sources.json"), "w"))


def main():
    run = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="power_truth_")
    build(run)
    subprocess.run([sys.executable, os.path.join(HERE, "..", "analyze.py"), run, "--tail", str(TAIL)],
                   check=True, stdout=subprocess.DEVNULL)
    table = {r["counter"]: r for r in csv.DictReader(open(os.path.join(run, "analysis", "states.csv")))}
    timing = list(csv.DictReader(open(os.path.join(run, "analysis", "timing.csv"))))
    failed = 0

    def expect(what, got, want, tol):
        nonlocal failed
        ok = abs(float(got) - want) <= tol
        failed += not ok
        print(f"{'PASS' if ok else 'FAIL'}  {what}: got {got}, expected {want:g} (tolerance {tol:g})")

    total = table["SUM gpu_socket"]
    work, paused, idle = 4 * LEVEL["work"], 4 * LEVEL["paused"], 4 * LEVEL["idle"]
    for s in ("idle", "loaded", "work", "paused"):
        expect(f"sum of sockets, {s}", total[s + "_W"], 4 * LEVEL[s], 0.1)
        expect(f"one socket, {s}", table["sock2:power1_input"][s + "_W"], LEVEL[s], 0.1)
        expect(f"energy counter as power, {s}", table["rapl:package-0"][s + "_W"], RAPL_W, 0.1)
    expect("freed power", total["freed_W"], work - paused, 0.1)
    expect("freed share (%)", total["freed_share_pct"], 100 * (work - paused) / work, 0.1)
    expect("idle gap", total["idle_gap_W"], paused - idle, 0.1)
    expect("repetitions in the timing table (repetition 0 left out)", len(timing), REPS - 1, 0)
    drop = work - paused
    for r in timing:
        expect(f"rep {r['rep']}: seconds to within 5 W of paused", r["s_to_within_band"], FALL_DELAY + FALL_RAMP * (drop - 5) / drop, 1.5 / HZ)
        expect(f"rep {r['rep']}: seconds to 90% of the drop", r["s_to_90pct_drop"], FALL_DELAY + 0.9 * FALL_RAMP, 1.5 / HZ)
        expect(f"rep {r['rep']}: seconds back to 90%", r["s_back_to_90pct"], RISE_DELAY + 0.9 * RISE_RAMP, 1.5 / HZ)
    print(f"\nanalysis test: {'all numbers correct' if not failed else str(failed) + ' wrong'} ({run})")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
