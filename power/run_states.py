#!/usr/bin/env python3
"""Driver: start a workload and walk it through the states of the pause test.

Protocols
  states     per repetition: startup, work1, paused, work2, to_loaded, loaded, work3, ending, idle
             (the protocol of the paper: work 60 s, every other state 120 s)
  reference  per repetition: startup, work (3 x work time), ending, idle. Never paused.
  longpause  per repetition: startup, work1, paused (--pause-seconds), work2, ending, idle
  holdpause  per repetition: startup, work1, to_loaded, loaded, paused (--pause-seconds), work2, ending, idle.
             The job first finishes its training step and holds, and only then it is paused.
             Tests whether a pause between two steps leaves all GPUs free.
  manypause  one job, --cycles pauses: startup, then work1 and paused (--pause-seconds) in turn, ending, idle.
             Each work phase lasts --work plus a random time up to --work-jitter (one training step),
             so the pauses fall on random points of a step. Gives the rate of pauses with a busy GPU.
  idle       no workload: idle for --other seconds per repetition

The driver writes <out>/states.csv with one row per state start and per signal:
  t_wall,rep,kind,name      kind is "state" or "event"
Signals give two events: signal_tstp when the command is given, signal_tstp_done when it returned.
Each repetition gets its own folder <out>/repNN, which the workload uses as POWER_RUN_DIR.

How it pauses (launcher srun): the workload runs as its own job step. The driver sends
SIGTSTP to this step with scancel, then SIGSTOP two seconds later, as "scontrol suspend"
does. SIGCONT continues it. The driver and the power sampler are in the batch step and
keep running.

  python power/run_states.py --out runs/x2 --launcher srun --srun-args "--ntasks=1 --gres=gpu:1" \
      -- python power/train_instrumented.py --config configs/power_lora.yaml
"""
import argparse
import json
import os
import random
import shlex
import signal
import subprocess
import sys
import time


class Run:
    def __init__(self, args, cmd):
        self.a, self.cmd = args, cmd
        os.makedirs(args.out, exist_ok=True)
        path = os.path.join(args.out, "states.csv")
        new = not os.path.exists(path)
        self.log = open(path, "a", buffering=1)
        if new:
            self.log.write("t_wall,rep,kind,name\n")
        self.rep, self.proc, self.step = 0, None, None
        self.random = random.Random(args.seed)

    # ------------------------------------------------------------ logging
    def mark(self, kind, name, t=None):
        self.log.write(f"{time.time() if t is None else t:.4f},{self.rep},{kind},{name}\n")
        print(f"[driver] rep {self.rep} {kind} {name}", flush=True)

    def state(self, name, seconds=0.0, first=None):
        """Mark the start of a state, run `first` (the signal that causes it), wait out the state.
        The mark comes before the signal, so the power change belongs to the new state."""
        self.mark("state", name)
        end = time.monotonic() + seconds
        if first:
            first()
        while time.monotonic() < end:
            time.sleep(min(0.5, end - time.monotonic()))
            if self.proc is not None and self.proc.poll() is not None and name != "idle":
                self.mark("event", f"workload_exited_rc{self.proc.returncode}")
                return False
        return True

    def set_mode(self, mode):
        tmp = os.path.join(self.run_dir, "mode.tmp")
        with open(tmp, "w") as f:
            f.write(mode + "\n")
        os.replace(tmp, os.path.join(self.run_dir, "mode"))

    # ------------------------------------------------------------ workload
    def launch(self):
        self.run_dir = os.path.join(self.a.out, f"rep{self.rep:02d}")
        os.makedirs(self.run_dir, exist_ok=True)
        for f in ("ready", "mode"):
            if os.path.exists(os.path.join(self.run_dir, f)):
                os.remove(os.path.join(self.run_dir, f))
        env = dict(os.environ, POWER_RUN_DIR=os.path.abspath(self.run_dir))
        log = open(os.path.join(self.run_dir, "workload.log"), "w")
        if self.a.launcher == "srun":
            self.step_name = f"pw{self.rep}"
            full = ["srun", f"--job-name={self.step_name}"] + shlex.split(self.a.srun_args) + self.cmd
        else:
            full = self.cmd
        self.proc = subprocess.Popen(full, env=env, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        self.step = None

    def find_step(self):
        """Slurm id (job.step) of the workload step."""
        job = os.environ["SLURM_JOB_ID"]
        for _ in range(60):
            out = subprocess.run(["squeue", "-s", "-j", job, "-h", "-o", "%i|%j"], capture_output=True, text=True).stdout
            for line in out.splitlines():
                sid, _, name = line.partition("|")
                if name.strip() == self.step_name:
                    return sid.strip()
            time.sleep(1)
        raise RuntimeError("workload step not found in squeue -s")

    def sig(self, name):
        """Send a signal to the workload. signal_<name> is the time just before the command
        is given, signal_<name>_done the time it returned. The time to fall counts from the
        first one, so it includes the time Slurm needs to deliver the signal."""
        if self.a.launcher == "srun" and self.step is None:
            self.step = self.find_step()
        t = time.time()
        if self.a.launcher == "srun":
            rc = subprocess.run(["scancel", "-s", name, self.step], check=False).returncode
        else:
            os.killpg(self.proc.pid, getattr(signal, "SIG" + name))
            rc = 0
        done = time.time()
        self.mark("event", f"signal_{name.lower()}", t)
        self.mark("event", f"signal_{name.lower()}_done", done)
        if rc:
            self.mark("event", f"signal_{name.lower()}_failed_rc{rc}", done)

    def pause(self):
        self.sig("TSTP")
        time.sleep(self.a.stop_delay)
        self.sig("STOP")
        # Optional: what a site can do without a change to the job. Check the GPUs a few seconds after the
        # pause. If one is still busy, continue the job briefly and pause it again. Each try is logged.
        for attempt in range(1, self.a.repause_max + 1):
            if self.a.repause_check <= 0:
                break
            time.sleep(self.a.repause_check)
            busy = self.busy_gpus()
            self.mark("event", f"repause_check_{attempt}_busy_{busy}")
            if busy == 0:
                break
            self.sig("CONT")
            time.sleep(self.a.repause_continue)
            self.sig("TSTP")
            time.sleep(self.a.stop_delay)
            self.sig("STOP")
        else:
            if self.a.repause_check > 0:
                time.sleep(self.a.repause_check)
                self.mark("event", f"repause_final_busy_{self.busy_gpus()}")

    @staticmethod
    def busy_gpus(seconds=1.0, reads=5):
        """Number of GPUs that the driver reports as more than 50% busy, mean of a few readings."""
        import glob
        files = sorted(glob.glob("/sys/class/drm/card*/device/gpu_busy_percent"))
        total = [0.0] * len(files)
        for _ in range(reads):
            for i, f in enumerate(files):
                try:
                    with open(f) as fh:
                        total[i] += float(fh.read().strip() or 0)
                except (OSError, ValueError):
                    pass
            time.sleep(seconds / reads)
        return sum(1 for t in total if t / reads > 50)

    def wait_ready(self):
        ready = os.path.join(self.run_dir, "ready")
        end = time.monotonic() + self.a.startup_timeout
        while not os.path.exists(ready):
            if self.proc.poll() is not None:
                raise RuntimeError(f"workload ended during startup, see {self.run_dir}/workload.log")
            if time.monotonic() > end:
                raise RuntimeError("workload not ready in time")
            time.sleep(0.2)

    def wait_holding(self):
        """The job reads the control file only between training steps, and a step can take
        20 s. The loaded state must not start before the job really holds, so wait for the
        file "holding" that the job writes. The wait is its own state, to_loaded."""
        self.mark("state", "to_loaded")
        flag = os.path.join(self.run_dir, "holding")
        end = time.monotonic() + self.a.hold_timeout
        while not os.path.exists(flag):
            if self.proc.poll() is not None:
                return
            if time.monotonic() > end:
                self.mark("event", "hold_timeout")
                return
            time.sleep(0.1)

    def finish(self):
        self.mark("state", "ending")
        self.set_mode("stop")
        try:
            self.proc.wait(timeout=self.a.end_timeout)
        except subprocess.TimeoutExpired:
            self.mark("event", "forced_end")
            if self.a.launcher == "srun" and self.step:
                subprocess.run(["scancel", self.step], check=False)
            else:
                os.killpg(self.proc.pid, signal.SIGKILL)
            self.proc.wait()
        rc = self.proc.returncode
        self.mark("event", f"workload_rc{rc}")
        self.proc = None
        return rc

    def steps_done(self):
        """Last training step that rank 0 logged, or None."""
        try:
            with open(os.path.join(self.run_dir, "steps_rank0.csv")) as f:
                rows = [r for r in f.read().splitlines()[1:] if r.endswith(",step")]
            return int(rows[-1].split(",")[0]) if rows else 0
        except OSError:
            return None

    # ------------------------------------------------------------ protocols
    def repetition(self):
        a = self.a
        if a.protocol == "idle":
            self.state("idle", a.other)
            return
        self.mark("state", "startup")
        self.launch()
        self.wait_ready()
        result = {"rep": self.rep, "protocol": a.protocol}
        if a.protocol == "reference":
            ok = self.state("work1", 3 * a.work)
        elif a.protocol == "longpause":
            ok = self.state("work1", a.work)
            if ok:
                before = self.steps_done()
                self.state("paused", a.pause_seconds, first=self.pause)
                ok = self.state("work2", a.work, first=lambda: self.sig("CONT"))
                after = self.steps_done()
                result.update(pause_seconds=a.pause_seconds, steps_before_pause=before, steps_at_end=after,
                              alive_after_pause=ok, continued=(after is None or after > (before or 0)) and ok)
        elif a.protocol == "holdpause":
            ok = self.state("work1", a.work)
            if ok:
                self.set_mode("hold")
                self.wait_holding()          # state to_loaded: the job finishes its current step
                self.state("loaded", a.other)
                self.state("paused", a.pause_seconds, first=self.pause)

                def go():                    # continue the processes, then let the job leave the hold
                    self.sig("CONT")
                    self.set_mode("work")
                ok = self.state("work2", a.work, first=go)
        elif a.protocol == "manypause":
            ok = True
            for cycle in range(a.cycles):
                extra = self.random.uniform(0, a.work_jitter)
                self.mark("event", f"cycle_{cycle}_work_{a.work + extra:.2f}s")
                ok = self.state("work1", a.work + extra, first=(lambda: self.sig("CONT")) if cycle else None)
                if not ok:
                    break
                self.state("paused", a.pause_seconds, first=self.pause)
            if ok:
                ok = self.state("work2", a.work, first=lambda: self.sig("CONT"))
        else:
            ok = self.state("work1", a.work)
            if ok:
                self.state("paused", a.other, first=self.pause)
                ok = self.state("work2", a.work, first=lambda: self.sig("CONT"))
            if ok:
                self.set_mode("hold")
                self.wait_holding()          # state to_loaded: the job finishes its current step
                self.state("loaded", a.other)
                self.set_mode("work")
                ok = self.state("work3", a.work)
        result["exit_code"] = self.finish()
        with open(os.path.join(self.run_dir, "result.json"), "w") as f:
            json.dump(result, f, indent=1)
        self.state("idle", a.other)

    def main(self):
        for self.rep in range(self.a.reps):
            self.repetition()
        self.mark("state", "end")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", required=True, help="folder of this run")
    p.add_argument("--protocol", choices=["states", "reference", "longpause", "holdpause", "manypause", "idle"], default="states")
    p.add_argument("--reps", type=int, default=6, help="repetitions, the first one warms the node up")
    p.add_argument("--work", type=float, default=60, help="length of a work phase in seconds")
    p.add_argument("--other", type=float, default=120, help="length of every other state in seconds")
    p.add_argument("--pause-seconds", type=float, default=120, help="longpause: length of the pause")
    p.add_argument("--cycles", type=int, default=30, help="manypause: number of pauses in one job")
    p.add_argument("--work-jitter", type=float, default=0, help="manypause: longest random time added to each work phase (one training step)")
    p.add_argument("--seed", type=int, default=1, help="manypause: seed of the random work times")
    p.add_argument("--repause-check", type=float, default=0, help="seconds after SIGSTOP at which the GPUs are checked. 0: no check (default)")
    p.add_argument("--repause-continue", type=float, default=2, help="seconds the job continues before it is paused again")
    p.add_argument("--repause-max", type=int, default=3, help="most tries to pause again")
    p.add_argument("--stop-delay", type=float, default=2, help="seconds between SIGTSTP and SIGSTOP, as in Slurm")
    p.add_argument("--launcher", choices=["srun", "local"], default="srun")
    p.add_argument("--srun-args", default="--ntasks=1", help="resources of the workload step")
    p.add_argument("--startup-timeout", type=float, default=3600)
    p.add_argument("--end-timeout", type=float, default=300)
    p.add_argument("--hold-timeout", type=float, default=600, help="longest wait for the job to enter the loaded state")
    p.add_argument("cmd", nargs=argparse.REMAINDER, help="-- workload command")
    args = p.parse_args()
    cmd = args.cmd[1:] if args.cmd[:1] == ["--"] else args.cmd
    if args.protocol != "idle" and not cmd:
        p.error("give the workload command after --")
    try:
        Run(args, cmd).main()
    except RuntimeError as e:
        sys.exit(f"[driver] {e}")


if __name__ == "__main__":
    main()
