#!/usr/bin/env python3
"""Poll every readable power, energy and clock counter of a node into one CSV.

Standard library only, so it runs with any Python 3.8+ on the node.

  python power/power_sampler.py --list                 # what can I read?
  python power/power_sampler.py --rate-test            # how often does each counter update?
  python power/power_sampler.py --out run/power.csv --hz 5

Output (long format): tick,t_wall,t_mono,source,value
A second file, <out>.sources.json, gives unit and scope of every source.

Units: uW (power), uJ (energy counter, power = difference / time), W, Hz, percent, us.
"""
import argparse
import glob
import json
import os
import re
import signal
import statistics
import subprocess
import sys
import threading
import time


def read_text(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


class FileSource:
    """One sysfs file that holds one integer."""

    def __init__(self, name, path, unit, scope, extra=None):
        self.name, self.path, self.unit, self.scope = name, path, unit, scope
        self.extra = extra or {}
        self.fh = None
        self.error = None
        try:
            self.fh = open(path, "rb", buffering=0)
            self.read()
        except (OSError, ValueError) as e:
            self.error = f"{type(e).__name__}: {e}"
            self.fh = None

    def read(self):
        self.fh.seek(0)
        return int(self.fh.read().split()[0])

    def meta(self):
        return dict(name=self.name, path=self.path, unit=self.unit, scope=self.scope,
                    readable=self.fh is not None, error=self.error, **self.extra)


class MockSource:
    """Synthetic counter for local tests. Follows the last state in a states.csv."""

    LEVEL_W = {"work": 550.0, "paused": 80.0, "loaded": 78.5, "idle": 78.0, "startup": 150.0, "ending": 150.0}

    def __init__(self, name, unit, scope, states_file, share=1.0):
        self.name, self.unit, self.scope = name, unit, scope
        self.path, self.error, self.fh, self.extra = "mock", None, True, {}
        self.states_file, self.share = states_file, share
        self.energy, self.last = 0.0, time.monotonic()

    def level(self):
        state = "idle"
        txt = read_text(self.states_file) if self.states_file else None
        if txt:
            rows = [r.split(",") for r in txt.splitlines()[1:] if ",state," in r]
            if rows:
                state = re.sub(r"\d+$", "", rows[-1][3])
        jitter = 1.0 + 0.004 * ((time.monotonic() * 7919) % 1 - 0.5)
        return self.LEVEL_W.get(state, 78.0) * self.share * jitter

    def read(self):
        now = time.monotonic()
        watts = self.level()
        if self.unit == "uJ":
            self.energy += watts * (now - self.last) * 1e6
            self.last = now
            return int(self.energy)
        return int(watts * 1e6)

    meta = FileSource.meta


def discover(args):
    if args.backend == "mock":
        src = [MockSource(f"mock_gpu{i}:power1_average", "uW", "gpu_socket", args.mock_follow, 0.25) for i in range(4)]
        src.append(MockSource("mock_rapl:package-0", "uJ", "cpu_socket", args.mock_follow, 0.3))
        return src
    src = []
    for d in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        chip = read_text(os.path.join(d, "name")) or "unknown"
        dev = os.path.basename(os.path.realpath(os.path.join(d, "device")))
        files = []
        for pat in ("power*_average", "power*_input", "energy*_input", "freq*_input"):
            files += sorted(glob.glob(os.path.join(d, pat)))
        for f in files:
            base = os.path.basename(f)
            label = read_text(f.rsplit("_", 1)[0] + "_label") or ""
            if chip == "amd_energy" and label.startswith("Ecore") and not args.cores:
                continue
            if base.startswith("power"):
                unit, scope = "uW", "gpu_socket" if chip == "amdgpu" else "other_power"
            elif base.startswith("energy"):
                unit = "uJ"
                scope = "cpu_socket" if label.startswith("Esocket") else "cpu_core" if label.startswith("Ecore") else "other_energy"
            else:
                unit, scope = "Hz", "gpu_clock" if chip == "amdgpu" else "other_clock"
            name = ":".join(x for x in (chip, dev, base, label) if x)
            src.append(FileSource(name, f, unit, scope, dict(hwmon=d)))
    for f in sorted(glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")):
        dev = os.path.basename(os.path.realpath(os.path.dirname(f)))
        src.append(FileSource(f"amdgpu:{dev}:gpu_busy_percent", f, "percent", "gpu_util"))
    for f in sorted(glob.glob("/sys/class/powercap/*/energy_uj")):
        zone = os.path.basename(os.path.dirname(f))
        zname = read_text(os.path.join(os.path.dirname(f), "name")) or zone
        scope = "cpu_socket" if zname.startswith("package") else "cpu_sub"
        wrap = read_text(os.path.join(os.path.dirname(f), "max_energy_range_uj"))
        src.append(FileSource(f"rapl:{zone}:{zname}", f, "uJ", scope, dict(max_energy_range_uj=wrap)))
    return src


# ---------------------------------------------------------------- slow sources (external commands)

def slow_ipmi():
    out = subprocess.run(["ipmitool", "dcmi", "power", "reading"], capture_output=True, text=True, timeout=20).stdout
    m = re.search(r"Instantaneous power reading:\s*([\d.]+)\s*Watts", out)
    return [("ipmi:dcmi_power", float(m.group(1)))] if m else []


def slow_amdsmi():
    out = subprocess.run(["amd-smi", "metric", "-p", "--json"], capture_output=True, text=True, timeout=20).stdout
    data = json.loads(out)
    rows = []
    gpus = data if isinstance(data, list) else data.get("gpu_data", data.get("gpus", []))
    for i, g in enumerate(gpus):
        power = g.get("power", {}) if isinstance(g, dict) else {}
        for key, val in power.items():
            v = val.get("value") if isinstance(val, dict) else val
            if isinstance(v, (int, float)) and "power" in key:
                rows.append((f"amd-smi:gpu{g.get('gpu', i)}:{key}", float(v)))
    return rows


def slow_slurm():
    """Node power as Slurm sees it (from the BMC). Only useful if the site updates it."""
    out = subprocess.run(["scontrol", "show", "node", os.uname().nodename.split(".")[0]], capture_output=True, text=True, timeout=20).stdout
    m = re.search(r"CurrentWatts=(\d+)", out)
    return [("slurm:CurrentWatts", float(m.group(1)))] if m else []


def slow_sstat():
    """Energy of the whole node since the job started, as Slurm reads it from the BMC.
    A normal user can ask for it with sstat on the batch step of the own job. On hpcats
    the value is fresh at every call (checked on node002, 8 December 2026)."""
    job = os.environ.get("SLURM_JOB_ID")
    if not job:
        return []
    out = subprocess.run(["sstat", "-j", f"{job}.batch", "-n", "-P", "-o", "ConsumedEnergyRaw"],
                         capture_output=True, text=True, timeout=20).stdout.strip().splitlines()
    return [("slurm:node_energy", int(float(out[0]) * 1e6))] if out and out[0].strip().replace(".", "").isdigit() else []


def slow_cpuidle():
    deepest, total = 0, 0
    for cpu in glob.glob("/sys/devices/system/cpu/cpu[0-9]*/cpuidle"):
        states = sorted(glob.glob(os.path.join(cpu, "state[0-9]*")), key=lambda s: int(s.rsplit("state", 1)[1]))
        times = [int(read_text(os.path.join(s, "time")) or 0) for s in states]
        if times:
            deepest += times[-1]
            total += sum(times)
    return [("cpuidle:deepest_state_us", deepest), ("cpuidle:all_states_us", total)]


SLOW = {
    "ipmi": (slow_ipmi, {"ipmi:dcmi_power": ("W", "node")}),
    "amd_smi": (slow_amdsmi, {"amd-smi:*": ("W", "gpu_socket_tool")}),
    "slurm": (slow_slurm, {"slurm:CurrentWatts": ("W", "node")}),
    "sstat": (slow_sstat, {"slurm:node_energy": ("uJ", "node")}),
    "cpuidle": (slow_cpuidle, {"cpuidle:deepest_state_us": ("us", "cpuidle"), "cpuidle:all_states_us": ("us", "cpuidle")}),
}

# ---------------------------------------------------------------- modes


def list_sources(src):
    print(f"{'readable':8}  {'unit':7}  {'scope':15}  source")
    for s in src:
        m = s.meta()
        print(f"{'yes' if m['readable'] else 'NO':8}  {m['unit']:7}  {m['scope']:15}  {m['name']}"
              + ("" if m["readable"] else f"    <- {m['error']}  ({m['path']})"))
    if not src:
        print("No counter found. Run power/probe_counters.sh for the full picture.")


def rate_test(src, seconds, out):
    """Read each counter as fast as possible and time its value changes."""
    lines = ["| source | unit | reads/s | read cost (us) | changes | update period median (ms) | min (ms) | max (ms) | smallest step |",
             "|---|---|---|---|---|---|---|---|---|"]
    for s in src:
        if s.fh is None:
            continue
        t0 = time.monotonic()
        last, changes, steps, n = s.read(), [], [], 0
        while time.monotonic() - t0 < seconds:
            v = s.read()
            n += 1
            if v != last:
                changes.append(time.monotonic())
                steps.append(abs(v - last))
                last = v
        gaps = [1e3 * (b - a) for a, b in zip(changes, changes[1:])]
        cost = 1e6 * seconds / max(n, 1)
        if gaps:
            cell = f"{statistics.median(gaps):.1f} | {min(gaps):.1f} | {max(gaps):.1f} | {min(steps)} {s.unit}"
        else:
            cell = "no change seen | | | "
        lines.append(f"| {s.name} | {s.unit} | {n / seconds:.0f} | {cost:.0f} | {len(changes)} | {cell} |")
        print(lines[-1], flush=True)
    text = "\n".join(lines) + "\n"
    if out:
        with open(out, "w") as f:
            f.write(text)
        print(f"\nWritten to {out}")
    print("\nHow to read this: 'update period' is how often the counter really changes."
          "\nSampling faster than that only repeats values. For energy counters (uJ), the"
          "\npower resolution at sampling period T is 'smallest step' / T.")


# On the MI300A, a process that reads amdgpu sensor files 10 times a second or more keeps its own
# socket out of deep idle: about +46 W and the memory clock at 1283 MHz instead of about 900 MHz.
# Up to 7 Hz there is no effect (node002, jobs 3430 and 3431, 8 December 2026).
MAX_CLEAN_HZ = 7


def sample(src, args):
    src = [s for s in src if s.fh is not None]
    if args.hz > MAX_CLEAN_HZ and args.backend != "mock":
        print(f"[sampler] WARNING: {args.hz:g} Hz is above {MAX_CLEAN_HZ} Hz. On the MI300A this raises the idle power of the "
              f"socket that runs the sampler by about 46 W. Use it only for timing, never for power levels.", file=sys.stderr)
    slow = [k for k in SLOW if getattr(args, k)]
    meta = {"hz": args.hz, "slow_period_s": args.slow_period, "ncpu": os.cpu_count(), "host": os.uname().nodename,
            "sources": [s.meta() for s in src], "slow": {},
            "sampler_cpus": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None}
    for k in slow:
        meta["slow"].update({n: dict(unit=u, scope=sc) for n, (u, sc) in SLOW[k][1].items()})
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out + ".sources.json", "w") as f:
        json.dump(meta, f, indent=1)

    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())
    lock = threading.Lock()
    out = open(args.out, "w")
    out.write("tick,t_wall,t_mono,source,value\n")

    def slow_loop():
        while not stop.is_set():
            for k in slow:
                try:
                    rows = SLOW[k][0]()
                except Exception as e:  # a missing tool or permission must not stop the fast loop
                    rows = []
                    print(f"[sampler] {k}: {type(e).__name__}: {e}", file=sys.stderr)
                tw, tm = time.time(), time.monotonic()
                with lock:
                    for name, val in rows:
                        out.write(f"-1,{tw:.3f},{tm:.3f},{name},{val}\n")
            stop.wait(args.slow_period)

    if slow:
        threading.Thread(target=slow_loop, daemon=True).start()

    period, tick, nxt = 1.0 / args.hz, 0, time.monotonic()
    end = nxt + args.duration if args.duration else None
    while not stop.is_set() and (end is None or nxt < end):
        tw, tm = time.time(), time.monotonic()
        rows = []
        for s in src:
            try:
                rows.append(f"{tick},{tw:.4f},{tm:.4f},{s.name},{s.read()}\n")
            except (OSError, ValueError):
                pass  # some sensors fail now and then while the device changes state
        with lock:
            out.writelines(rows)
            if tick % max(1, int(args.hz)) == 0:
                out.flush()
        tick += 1
        nxt += period
        delay = nxt - time.monotonic()
        if delay > 0:
            stop.wait(delay)
        else:
            nxt = time.monotonic()  # we are late: do not try to catch up
    out.close()


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--list", action="store_true", help="list the counters and whether they are readable")
    p.add_argument("--rate-test", action="store_true", help="measure update period and resolution of each counter")
    p.add_argument("--seconds", type=float, default=10, help="rate test: seconds per counter")
    p.add_argument("--out", help="CSV file to write (rate test: markdown table)")
    p.add_argument("--hz", type=float, default=5, help="sampling rate of the sysfs counters. Stay at 7 or below, see MAX_CLEAN_HZ")
    p.add_argument("--duration", type=float, default=0, help="stop after this many seconds (default: run until SIGTERM)")
    p.add_argument("--cores", action="store_true", help="also record the per-core energy counters of amd_energy")
    p.add_argument("--ipmi", action="store_true", help="also poll node power from the BMC (ipmitool dcmi power reading)")
    p.add_argument("--amd-smi", dest="amd_smi", action="store_true", help="also poll amd-smi metric -p --json")
    p.add_argument("--slurm", action="store_true", help="also poll CurrentWatts of this node from Slurm (scontrol show node)")
    p.add_argument("--sstat", action="store_true", help="also record the energy of the whole node from Slurm (sstat on the batch step of this job)")
    p.add_argument("--cpuidle", action="store_true", help="also record the time the cores spend in their idle states")
    p.add_argument("--slow-period", type=float, default=5, help="period of the external commands, in seconds")
    p.add_argument("--backend", choices=["sysfs", "mock"], default="sysfs")
    p.add_argument("--mock-follow", help="mock backend: states.csv whose last state sets the power level")
    args = p.parse_args()

    src = discover(args)
    if args.list:
        list_sources(src)
    elif args.rate_test:
        rate_test(src, args.seconds, args.out)
    elif args.out:
        sample(src, args)
    else:
        p.error("give --list, --rate-test or --out FILE")


if __name__ == "__main__":
    main()
