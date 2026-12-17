#!/usr/bin/env python3
"""Re-pause test: what happened at every pause when the driver checked the GPUs and paused again.

  python power/repause_summary.py campaigns/paper_repause/x3again campaigns/paper_repause/x4again [--out power/figures_paper/repause]

The driver (run_states.py --repause-check S) looks S seconds after SIGSTOP how many GPUs are busy.
If one is, it continues the job for a moment and pauses again, up to --repause-max times.
states.csv holds one event per check: repause_check_<try>_busy_<n>, and repause_final_busy_<n> when it gave up
or succeeded after the last try. This script lists, per pause, the busy GPUs at every check, and counts the outcomes.
"""
import argparse, csv, os, re
from statistics import median


def pauses(run):
    out, cur = [], None
    for r in csv.DictReader(open(os.path.join(run, "states.csv"))):
        if r["kind"] == "state":
            if r["name"] == "paused":
                cur = dict(rep=int(r["rep"]), t=float(r["t_wall"]), checks=[], final=None)
                out.append(cur)
            elif cur is not None and r["name"] not in ("paused",):
                cur = None if r["name"].startswith(("work", "idle", "loaded", "end")) else cur
        elif cur is not None:
            m = re.match(r"repause_check_(\d+)_busy_(\d+)", r["name"])
            if m:
                cur["checks"].append(int(m.group(2)))
            m = re.match(r"repause_final_busy_(\d+)", r["name"])
            if m:
                cur["final"] = int(m.group(1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    ap.add_argument("--out")
    a = ap.parse_args()
    lines = []
    for run in a.runs:
        ps = [p for p in pauses(run) if p["checks"]]
        name = os.path.basename(run.rstrip("/"))
        first_clean = sum(1 for p in ps if p["checks"][0] == 0)
        first_busy = [p for p in ps if p["checks"][0] > 0]
        cleared = [p for p in first_busy if p["checks"][-1] == 0]
        stuck = [p for p in first_busy if p["checks"][-1] > 0]
        tries = [len(p["checks"]) - 1 for p in cleared]
        lines += ["## %s" % name, "",
                  "- pauses with a check: %d" % len(ps),
                  "- no GPU busy at the first check: %d" % first_clean,
                  "- a GPU busy at the first check: %d" % len(first_busy),
                  "- of these, no GPU busy after pausing again: %d (pauses again needed: %s)" % (
                      len(cleared), ", ".join(str(t) for t in tries) or "none"),
                  "- of these, still a GPU busy at the last check: %d" % len(stuck), "",
                  "| pause | busy GPUs at each check |", "|---|---|"]
        for n, p in enumerate(ps, 1):
            lines.append("| %d | %s |" % (n, " then ".join(str(c) for c in p["checks"])))
        lines.append("")
    text = "\n".join(lines)
    print(text)
    if a.out:
        open(a.out + ".md", "w").write("# Re-pause test\n\n" + text + "\n")


if __name__ == "__main__":
    main()
