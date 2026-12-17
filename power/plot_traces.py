#!/usr/bin/env python3
"""Draw the power traces of one or more runs, with every stage of the protocol marked.

  python power/plot_traces.py runs/x3_states_12345 [more run folders ...]

For each run it writes three figures into <run>/analysis/ (PDF and PNG):

  trace_full         the whole run over time: sum of the sockets and the node (top),
                     the four sockets (bottom). A strip above the plot names each stage.
  trace_repetitions  all repetitions laid over each other, aligned at the start of the
                     first work phase. Thin lines are the repetitions, the thick line is
                     their mean, the band is lowest to highest. This shows the variation.
  trace_transitions  the seconds around SIGTSTP and around SIGCONT, all repetitions.
                     This shows how fast the power falls and returns.

Repetition 0 warms the node up. It is drawn dashed and is not part of the mean and the band.
Needs matplotlib (numpy comes with it). Reads the same files as analyze.py.
"""
import argparse
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze  # noqa: E402

# colors: fixed order per series, never by rank (validated default palette of the dataviz guide)
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]   # socket 0..3
C_SUM, C_NODE = "#257de0", "#f47230"
# stages: neutral shades only, the name is always written out
STAGE = {"startup": ("starting", "#f3f3f3"), "work": ("working", "#ffffff"), "paused": ("paused", "#dcdcdc"),
         "to_loaded": ("to loaded", "#f3f3f3"), "loaded": ("loaded, no work", "#ebebeb"),
         "ending": ("ending", "#f3f3f3"), "idle": ("idle", "#e3e3e3")}
SHORT = {"startup": "start", "to_loaded": "", "ending": "", "loaded": "loaded", "work": "work"}

plt.rcParams.update({"font.size": 8, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "text.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "grid.color": GRID, "grid.linewidth": 0.6, "legend.frameon": False, "pdf.fonttype": 42})


def base(state):
    return state.rstrip("0123456789") if not state.startswith("to_") else state


def socket_label(name):
    return "socket " + name.split(":")[1][:4].lstrip("0").rjust(1, "0") if ":" in name else name


def stage_strip(ax, spans, x0, x1):
    """Shade each stage in the plot and name it in a strip above the plot."""
    for name, a, b in spans:
        a, b = max(a, x0), min(b, x1)
        if b <= a:
            continue
        label, shade = STAGE.get(base(name), (name, "#f3f3f3"))
        ax.axvspan(a, b, color=shade, lw=0, zorder=0)
        ax.axvline(a, color=AXIS, lw=0.6, zorder=1)
        ax.add_patch(plt.Rectangle((a, 1.0), b - a, 0.09, transform=ax.get_xaxis_transform(), clip_on=False,
                                   facecolor=shade, edgecolor=AXIS, lw=0.6, zorder=3))
        wide = (b - a) / (x1 - x0)
        text = label if wide > 0.075 else SHORT.get(base(name), label) if wide > 0.03 else ""
        ax.text((a + b) / 2, 1.045, text, transform=ax.get_xaxis_transform(), ha="center", va="center",
                fontsize=6.5, color=INK, zorder=4, clip_on=False)


def signals(ax, events, shift=0.0, labels=True):
    for name, t in events:
        if name in ("signal_tstp", "signal_cont"):
            ax.axvline(t - shift, color=INK, lw=0.8, ls=(0, (3, 2)), zorder=2)
            if labels:
                ax.text(t - shift, 0.02, " SIGTSTP" if name == "signal_tstp" else " SIGCONT", transform=ax.get_xaxis_transform(),
                        fontsize=6, color=INK2, rotation=90, va="bottom", ha="left")


def finish(fig, run, name):
    out = os.path.join(run, "analysis", name)
    fig.savefig(out + ".pdf")
    fig.savefig(out + ".png", dpi=170)
    plt.close(fig)
    return out + ".pdf"


def pick(series, scopes, units):
    socks = sorted(n for n in series if scopes[n] == "gpu_socket" and units[n] == "W")
    total = "SUM gpu_socket" if "SUM gpu_socket" in series else (socks[0] if socks else None)
    node = next((n for n in series if scopes[n] == "node" and units[n] == "W" and len({v for _, v in series[n]}) > 1), None)
    return socks, total, node


def xy(pts, t0=0.0, a=None, b=None):
    sel = [(t - t0, v) for t, v in pts if (a is None or t >= a) and (b is None or t < b)]
    return [p[0] for p in sel], [p[1] for p in sel]


def fig_full(run, series, socks, total, node, intervals, events, title):
    t0 = intervals[0][2]
    x1 = intervals[-1][3] - t0
    fig, axes = plt.subplots(2, 1, figsize=(11, 5.6), sharex=True, gridspec_kw={"hspace": 0.32})
    spans = [(s, a - t0, b - t0) for _, s, a, b in intervals]
    top, bot = axes
    for ax in axes:
        stage_strip(ax, spans, 0, x1)
        signals(ax, [(n, t) for _, n, t in events], t0, labels=ax is top)
        ax.grid(axis="y")
        ax.set_xlim(0, x1)
        ax.set_ylabel("power (W)")
    if node:
        x, y = xy(series[node], t0)
        top.plot(x, y, color=C_NODE, lw=1.4, label="whole node (Slurm, every 5 s)", drawstyle="steps-pre")
    x, y = xy(series[total], t0)
    top.plot(x, y, color=C_SUM, lw=1.2, label="sum of the four sockets")
    top.set_ylim(bottom=0)
    top.legend(loc="upper right", ncol=2, fontsize=7, bbox_to_anchor=(1, -0.02), borderaxespad=0)
    for i, n in enumerate(socks[:4]):
        x, y = xy(series[n], t0)
        bot.plot(x, y, color=SERIES[i], lw=1.0, label=socket_label(n))
    bot.set_ylim(bottom=0)
    bot.legend(loc="upper right", ncol=4, fontsize=7, bbox_to_anchor=(1, -0.12), borderaxespad=0)
    bot.set_xlabel("time since the start of the run (s)")
    # repetition numbers under the strip of the top panel
    for rep in sorted({r for r, *_ in intervals}):
        a = min(x for r, _, x, _ in intervals if r == rep) - t0
        top.text(a, 1.16, f" repetition {rep}" + (" (warm-up)" if rep == 0 and len({r for r, *_ in intervals}) > 1 else ""),
                 transform=top.get_xaxis_transform(), fontsize=7, color=INK2, va="bottom")
    fig.suptitle(title, x=0.01, ha="left", fontsize=10, y=0.995)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.86, bottom=0.12)
    return finish(fig, run, "trace_full")


def rep_frames(intervals, events, anchor="work1"):
    """Per repetition: start, end, time of the anchor, its states and events."""
    out = {}
    for rep in sorted({r for r, *_ in intervals}):
        iv = [(s, a, b) for r, s, a, b in intervals if r == rep]
        t_anchor = next((a for s, a, _ in iv if s == anchor), iv[0][1])
        out[rep] = dict(t0=t_anchor, a=iv[0][1], b=iv[-1][2], states=iv, events=[(n, t) for r, n, t in events if r == rep])
    return out


def band(curves, grid):
    """Mean, lowest and highest of several (x, y) curves on a common grid."""
    ys = np.array([np.interp(grid, x, y, left=np.nan, right=np.nan) for x, y in curves if len(x) > 1])
    if not len(ys):
        return None
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", category=RuntimeWarning)  # grid points that no repetition covers
        return np.nanmean(ys, axis=0), np.nanmin(ys, axis=0), np.nanmax(ys, axis=0)


def draw_reps(ax, pts, frames, color, lo, hi, step=False, label_reps=True):
    measured = [r for r in frames if not (r == 0 and len(frames) > 1)]
    curves = {}
    for rep, f in frames.items():
        x, y = xy(pts, f["t0"], f["t0"] + lo, f["t0"] + hi)
        curves[rep] = (x, y)
        warm = rep not in measured
        ax.plot(x, y, color=INK2 if warm else color, lw=0.7, alpha=0.9 if warm else 0.45, ls=(0, (4, 2)) if warm else "-",
                drawstyle="steps-pre" if step else "default",
                label=("warm-up repetition" if warm else "single repetitions") if label_reps and (warm or rep == measured[0]) else None)
    if len(measured) > 1 and not step:
        grid = np.arange(lo, hi, 0.2)
        res = band([curves[r] for r in measured], grid)
        if res is not None:
            mean, low, high = res
            ax.fill_between(grid, low, high, color=color, alpha=0.18, lw=0, label="lowest to highest" if label_reps else None)
            ax.plot(grid, mean, color=color, lw=1.6, label=f"mean of {len(measured)} repetitions" if label_reps else None)


def fig_reps(run, series, total, node, intervals, events, title):
    frames = rep_frames(intervals, events)
    ref = frames[max(frames)]  # stage boundaries of the last repetition, the others differ by fractions of a second
    lo, hi = min(f["a"] - f["t0"] for f in frames.values()), max(f["b"] - f["t0"] for f in frames.values())
    rows = [(total, "sum of the four sockets", C_SUM, False)] + ([(node, "whole node (Slurm, every 5 s)", C_NODE, True)] if node else [])
    fig, axes = plt.subplots(len(rows), 1, figsize=(11, 2.7 * len(rows) + 0.9), sharex=True, squeeze=False, gridspec_kw={"hspace": 0.42})
    for ax, (name, label, color, step) in zip(axes[:, 0], rows):
        stage_strip(ax, [(s, a - ref["t0"], b - ref["t0"]) for s, a, b in ref["states"]], lo, hi)
        signals(ax, ref["events"], ref["t0"])
        draw_reps(ax, series[name], frames, color, lo, hi, step=step)
        ax.set_xlim(lo, hi)
        ax.set_ylim(bottom=0)
        ax.grid(axis="y")
        ax.set_ylabel("power (W)")
        ax.set_title(label, loc="left", fontsize=8, color=INK, pad=20)
        ax.legend(loc="lower right", ncol=4, fontsize=7, bbox_to_anchor=(1, 1.1), borderaxespad=0)
    axes[-1, 0].set_xlabel("time since the start of the first work phase (s)")
    fig.suptitle(title + ": repetitions laid over each other", x=0.01, ha="left", fontsize=10, y=0.995)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.86 if len(rows) > 1 else 0.78, bottom=0.09 if len(rows) > 1 else 0.14)
    return finish(fig, run, "trace_repetitions")


def fig_transitions(run, series, socks, total, intervals, events, title):
    frames = rep_frames(intervals, events)
    if not any(n == "signal_tstp" for f in frames.values() for n, _ in f["events"]):
        return None
    fig, axes = plt.subplots(2, 2, figsize=(11, 5.4), gridspec_kw={"hspace": 0.5, "wspace": 0.16})
    for col, (sig, text, lo, hi) in enumerate((("signal_tstp", "pause: seconds after SIGTSTP", -5, 30),
                                               ("signal_cont", "continue: seconds after SIGCONT", -3, 10))):
        local = {}
        for rep, f in frames.items():
            t = dict(f["events"]).get(sig)
            if t is not None:
                local[rep] = dict(f, t0=t)
        top, bot = axes[0, col], axes[1, col]
        if not local:  # the run ended before this signal was sent
            for ax in (top, bot):
                ax.text(0.5, 0.5, f"no {sig.split('_')[1].upper()} in this run", transform=ax.transAxes, ha="center", color=INK2)
                ax.set_axis_off()
            continue
        draw_reps(top, series[total], local, C_SUM, lo, hi, label_reps=col == 0)
        top.set_title("sum of the four sockets, " + text, loc="left", fontsize=8, color=INK)
        last = local[max(local)]
        for i, n in enumerate(socks[:4]):
            x, y = xy(series[n], last["t0"], last["t0"] + lo, last["t0"] + hi)
            bot.plot(x, y, color=SERIES[i], lw=1.1, label=socket_label(n))
        bot.set_title(f"the four sockets, repetition {max(local)}", loc="left", fontsize=8, color=INK)
        for ax in (top, bot):
            ax.axvspan(lo, 0, color=STAGE["work" if sig == "signal_tstp" else "paused"][1], lw=0, zorder=0)
            ax.axvspan(0, hi, color=STAGE["paused" if sig == "signal_tstp" else "work"][1], lw=0, zorder=0)
            ax.axvline(0, color=INK, lw=0.8, ls=(0, (3, 2)))
            ax.text(0, 0.97, "SIGTSTP " if sig == "signal_tstp" else "SIGCONT ", transform=ax.get_xaxis_transform(), fontsize=6.5, color=INK2, ha="right", va="top")
            stop = dict(last["events"]).get("signal_stop")
            if sig == "signal_tstp" and stop is not None:
                ax.axvline(stop - last["t0"], color=INK2, lw=0.8, ls=(0, (1, 2)))
                ax.text(stop - last["t0"], 0.97, " SIGSTOP", transform=ax.get_xaxis_transform(), fontsize=6.5, color=INK2, ha="left", va="top")
            ax.text(lo, 0.03, " working" if sig == "signal_tstp" else " paused", transform=ax.get_xaxis_transform(), fontsize=7, color=INK2, va="bottom")
            ax.text(hi, 0.03, "paused " if sig == "signal_tstp" else "working ", transform=ax.get_xaxis_transform(), fontsize=7, color=INK2, va="bottom", ha="right")
            ax.set_xlim(lo, hi)
            ax.set_ylim(0, ax.get_ylim()[1] * 1.12)
            ax.grid(axis="y")
            if col == 0:
                ax.set_ylabel("power (W)")
        bot.set_xlabel("seconds")
    if axes[0, 0].get_legend_handles_labels()[0]:
        axes[0, 0].legend(loc="upper right", fontsize=7, bbox_to_anchor=(1, 0.9))
        axes[1, 0].legend(loc="upper right", ncol=2, fontsize=7, bbox_to_anchor=(1, 0.9))
    fig.suptitle(title + ": how fast the power falls and returns", x=0.01, ha="left", fontsize=10, y=0.995)
    fig.subplots_adjust(left=0.06, right=0.99, top=0.9, bottom=0.09)
    return finish(fig, run, "trace_transitions")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("runs", nargs="+")
    p.add_argument("--title", help="title for the figures (default: the folder name)")
    a = p.parse_args()
    for run in a.runs:
        run = run.rstrip("/")
        os.makedirs(os.path.join(run, "analysis"), exist_ok=True)
        series, units, scopes, meta = analyze.load_power(run)
        intervals, events = analyze.load_states(run)
        socks, total, node = pick(series, scopes, units)
        if total is None or not intervals:
            print(f"{run}: no socket power or no states, skipped")
            continue
        title = a.title or f"{os.path.basename(run)} on {meta.get('host')}, sampler at {meta.get('hz'):g} Hz"
        made = [fig_full(run, series, socks, total, node, intervals, events, title)]
        if len({r for r, *_ in intervals}) > 1:
            made.append(fig_reps(run, series, total, node, intervals, events, title))
        made.append(fig_transitions(run, series, socks, total, intervals, events, title))
        for m in made:
            if m:
                print("written:", m, "and .png")


if __name__ == "__main__":
    main()
