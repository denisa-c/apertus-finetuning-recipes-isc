#!/usr/bin/env python3
"""CPU-only workload: keep N cores busy and record every moment the process stood still.

It obeys the same control file as the training job (POWER_RUN_DIR/mode):
  work  keep the cores busy
  hold  stay loaded but do no work (the busy processes sleep until the mode changes)
  stop  end

Each process writes gaps_<n>.csv: one row per gap of more than --gap-ms between two
loop iterations. A pause shows up as one long gap per process. The start of the gap
is the last moment the process ran, so it tells how fast the pause reached it.
"""
import argparse
import multiprocessing as mp
import os
import signal
import time


def mode(run_dir):
    try:
        with open(os.path.join(run_dir, "mode")) as f:
            return f.read().strip() or "work"
    except OSError:
        return "work"


def burn(idx, run_dir, gap_s, work_ev, stop_ev, t_end=None):
    path = os.path.join(run_dir, f"gaps_{idx}.csv")
    with open(path, "w", buffering=1) as out:
        out.write("proc,t_wall_before,t_wall_after,gap_s,mode\n")
        x, last_m, last_w, n = 1.0, time.monotonic(), time.time(), 0
        while True:
            for _ in range(20000):  # about a millisecond of work
                x = x * 1.0000001 + 1e-9
            now_m, now_w = time.monotonic(), time.time()
            if now_m - last_m > gap_s:
                out.write(f"{idx},{last_w:.4f},{now_w:.4f},{now_m - last_m:.4f},work\n")
            last_m, last_w = now_m, now_w
            if t_end is not None and now_m > t_end:
                return
            n += 1
            if n % 50 == 0:
                if not work_ev.is_set():
                    work_ev.wait()  # hold: sleep without waking up, so the cores can stay idle
                    last_m, last_w = time.monotonic(), time.time()
                if stop_ev.is_set():
                    return


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--procs", type=int, default=os.cpu_count(), help="number of busy processes, one core each")
    p.add_argument("--gap-ms", type=float, default=50, help="report gaps longer than this")
    p.add_argument("--seconds", type=float, default=0, help="end after this many seconds (default: run until mode is stop)")
    args = p.parse_args()
    run_dir = os.environ.get("POWER_RUN_DIR", ".")
    os.makedirs(run_dir, exist_ok=True)
    t_end = time.monotonic() + args.seconds if args.seconds else None
    work_ev, stop_ev = mp.Event(), mp.Event()
    work_ev.set()
    procs = [mp.Process(target=burn, args=(i, run_dir, args.gap_ms / 1e3, work_ev, stop_ev, t_end)) for i in range(args.procs)]
    for pr in procs:
        pr.start()
    # if the parent is told to end, end the busy processes too
    signal.signal(signal.SIGTERM, lambda *_: [pr.terminate() for pr in procs])
    with open(os.path.join(run_dir, "ready"), "w") as f:
        f.write(f"{time.time():.4f}\n")
    # only this process reads the control file. The busy processes wait on an event.
    while any(pr.is_alive() for pr in procs):
        m = mode(run_dir)
        if m == "stop":
            stop_ev.set()
            work_ev.set()
            break
        flag = os.path.join(run_dir, "holding")
        if m == "hold" and work_ev.is_set():
            work_ev.clear()
            time.sleep(0.1)  # every busy process has reached its wait by now
            with open(flag, "w") as f:
                f.write(f"{time.time():.4f}\n")
        elif m != "hold" and not work_ev.is_set():
            work_ev.set()
            if os.path.exists(flag):
                os.remove(flag)
        time.sleep(0.2)
    for pr in procs:
        pr.join()


if __name__ == "__main__":
    main()
