"""Per-customer charts (matplotlib, dark theme to match the site) returned as PNG data URIs."""
import base64
import io

import numpy as np
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

TXT, MUTED, GRID = "#f3ece8", "#b9aaa5", "#ffffff22"
ORANGE, GREEN, RED = "#ff8a3d", "#3ddc97", "#ff5c70"
SEG = ["#4C78A8", "#F58518", "#54A24B", "#E45756"]


def seg_color(i):
    return SEG[i % len(SEG)]


def _fig(w, h):
    fig = Figure(figsize=(w, h))
    ax = fig.subplots()
    ax.set_facecolor("none")
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#ffffff40")
    ax.tick_params(colors=MUTED, labelsize=9)
    return fig, ax


def _uri(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=170, transparent=True, bbox_inches="tight")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def probabilities(res):
    cls, P, best, thr = res["classes"], res["probs"], res["best"], res["threshold"]
    fig, ax = _fig(6.4, 0.75 + 0.62 * len(cls))
    y = np.arange(len(cls))[::-1]
    bars = ax.barh(y, [p * 100 for p in P], color=[seg_color(i) for i in range(len(cls))], height=.58)
    for i, b in enumerate(bars):
        if i != best:
            b.set_alpha(.45)
        else:
            b.set_edgecolor("white"); b.set_linewidth(1.6)
        ax.text(P[i] * 100 + 1.5, y[i], f"{P[i] * 100:.1f}%", va="center", color=TXT,
                fontsize=10, fontweight="bold" if i == best else "normal")
    if thr is not None:
        ax.axvline(thr * 100, color=ORANGE, ls="--", lw=1.4)
        ax.text(thr * 100, len(cls) - .38, f" decision threshold {thr * 100:.0f}%", color=ORANGE, fontsize=8.5, va="bottom")
    ax.set_yticks(y, cls, color=TXT, fontsize=10)
    ax.set_xlim(0, 108); ax.set_xlabel("Probability (%)", color=MUTED, fontsize=9)
    ax.grid(axis="x", color=GRID, lw=.6); ax.set_axisbelow(True)
    return _uri(fig)


def factors(res):
    f = res["factors"][:7][::-1]
    fig, ax = _fig(6.4, 0.7 + 0.46 * len(f))
    vals = [x["effect"] * 100 for x in f]
    ax.barh(range(len(f)), vals, color=[GREEN if v >= 0 else RED for v in vals], height=.58)
    span = max(1, max(abs(v) for v in vals))
    for i, v in enumerate(vals):
        ax.text(v + (span * .03 if v >= 0 else -span * .03), i, f"{v:+.1f}", va="center",
                ha="left" if v >= 0 else "right", color=TXT, fontsize=9)
    ax.set_yticks(range(len(f)), [f"{x['feature']} = {x['value']}" for x in f], color=TXT, fontsize=9)
    ax.axvline(0, color="#ffffff66", lw=1)
    ax.set_xlim(-span * 1.3, span * 1.3)
    ax.set_xlabel(f"Effect on the probability of '{res['predicted']}' (percentage points)", color=MUTED, fontsize=9)
    ax.grid(axis="x", color=GRID, lw=.6); ax.set_axisbelow(True)
    return _uri(fig)


def compare(items, classes):
    """One strip per numeric trait: segment medians (coloured dots) and this customer (orange line)."""
    if not items:
        return None
    fig = Figure(figsize=(6.4, 0.5 + 1.0 * len(items)))
    axes = fig.subplots(len(items), 1, squeeze=False)[:, 0]
    for ax, it in zip(axes, items):
        vals = np.array(it["medians"] + [it["you"]], float)
        logx = vals.max() > 0 and vals.max() / max(vals[vals > 0].min(), 1e-9) > 40
        tx = (lambda v: np.log10(1 + np.asarray(v, float))) if logx else (lambda v: np.asarray(v, float))
        ax.set_facecolor("none")
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
        ax.spines["bottom"].set_color("#ffffff40"); ax.tick_params(colors=MUTED, labelsize=8.5)
        ax.set_yticks([])
        xs = tx(it["medians"])
        ax.scatter(xs, np.zeros(len(xs)), s=210, c=[seg_color(i) for i in range(len(xs))], zorder=3,
                   edgecolors="white", linewidths=1)
        for i, x in enumerate(xs):
            ax.text(x, 0, classes[i][:1].upper(), ha="center", va="center",
                    fontsize=7.5, color="white", fontweight="bold", zorder=4)
        ax.axvline(tx(it["you"]), color=ORANGE, lw=2, zorder=2)
        lo, hi = min(xs.min(), tx(it["you"])), max(xs.max(), tx(it["you"]))
        pad = (hi - lo) * .12 or 1
        ax.set_xlim(lo - pad, hi + pad); ax.set_ylim(-1, 1)
        if logx:
            ticks = [t for t in [0, 10, 100, 1000, 10000, 100000, 1000000] if lo - pad <= np.log10(1 + t) <= hi + pad]
            ax.set_xticks([np.log10(1 + t) for t in ticks], [f"{t:,}" for t in ticks])
        ax.set_title(f"{it['label']}   (you: {it['you']:,.4g})", loc="left", color=TXT, fontsize=9.5, pad=4)
    fig_h = 0.5 + 1.0 * len(items)
    fig.tight_layout(h_pad=1.2, rect=(0, 0, 1, 1 - 0.42 / fig_h))
    handles = [Line2D([0], [0], marker="o", ls="", color=seg_color(i), markeredgecolor="white", markersize=9, label=f"{cl}  (typical)")
               for i, cl in enumerate(classes)] + [Line2D([0], [0], color=ORANGE, lw=2.5, label="Your customer")]
    fig.legend(handles=handles, loc="upper center", ncol=min(len(handles), 3), frameon=False, labelcolor=TXT, fontsize=8.5,
               bbox_to_anchor=(0.5, 1.0))
    return _uri(fig)
