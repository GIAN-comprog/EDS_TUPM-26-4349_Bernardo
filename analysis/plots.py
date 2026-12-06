"""Stage 6a - static graphs (Matplotlib, saved as PNG)."""
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

COL = {"A": "#C41E3A", "B": "#2B6CB0"}


def make_static_plots(df, curves, cfg, outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    a, b = cfg["var_a"], cfg["var_b"]
    ga, gb = cfg["group_a"], cfg["group_b"]
    gc = cfg["group_col"]
    la, lb = cfg["labels"][a], cfg["labels"][b]
    A, B = df[df[gc] == ga], df[df[gc] == gb]
    n_txt = f"n = {len(A)} {ga.lower()}, {len(B)} {gb.lower()} sessions"
    figs = []

    # 1 histogram
    fig, ax = plt.subplots(figsize=(7, 4.2))
    allv = df[a].to_numpy(float)
    bins = np.histogram_bin_edges(allv, bins=10)
    ax.hist(A[a], bins=bins, alpha=.65, color=COL["A"], label=f"{ga} (n={len(A)})")
    ax.hist(B[a], bins=bins, alpha=.65, color=COL["B"], label=f"{gb} (n={len(B)})")
    ax.set_xlabel(la); ax.set_ylabel("Number of sessions")
    ax.set_title("Distribution of 60-s heart rate recovery"); ax.legend(); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(outdir / "fig1_hrr60_histogram.png", dpi=150); plt.close(fig)
    figs.append({"file": "fig1_hrr60_histogram.png", "type": "Histogram",
                 "title": "Distribution of HRR60",
                 "question": f"How are HRR60 values distributed, and do the two session types overlap? ({n_txt})",
                 "key": "distribution"})

    # 2 boxplot
    fig, ax = plt.subplots(figsize=(6, 4.4))
    bp = ax.boxplot([A[a], B[a]], patch_artist=True, showmeans=True)
    ax.set_xticks([1, 2]); ax.set_xticklabels([ga, gb])
    for patch, c in zip(bp["boxes"], (COL["A"], COL["B"])):
        patch.set_facecolor(c); patch.set_alpha(.6)
    ax.set_ylabel(la); ax.set_title("HRR60 by exercise type"); ax.grid(axis="y", alpha=.3)
    fig.tight_layout(); fig.savefig(outdir / "fig2_hrr60_boxplot.png", dpi=150); plt.close(fig)
    figs.append({"file": "fig2_hrr60_boxplot.png", "type": "Boxplot",
                 "title": "HRR60 by exercise type",
                 "question": f"Does recovery differ between {ga.lower()} and {gb.lower()} sessions? ({n_txt}; triangle = mean)",
                 "key": "comparison"})

    # 3 scatter + least-squares line
    fig, ax = plt.subplots(figsize=(6.6, 4.6))
    ax.scatter(A[b], A[a], c=COL["A"], label=ga, alpha=.8)
    ax.scatter(B[b], B[a], c=COL["B"], label=gb, alpha=.8)
    x, y = df[b].to_numpy(float), df[a].to_numpy(float)
    if np.std(x) > 0:
        m, c0 = np.polyfit(x, y, 1)
        xs = np.linspace(x.min(), x.max(), 50)
        ax.plot(xs, m * xs + c0, "k--", lw=1.2, label="Least-squares fit (all sessions)")
    ax.set_xlabel(lb); ax.set_ylabel(la)
    ax.set_title("HRR60 versus heart rate at end of exercise"); ax.legend(); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(outdir / "fig3_hrr60_vs_hrend.png", dpi=150); plt.close(fig)
    figs.append({"file": "fig3_hrr60_vs_hrend.png", "type": "Scatter plot",
                 "title": "HRR60 vs. HR at end of exercise",
                 "question": f"Is a higher end-of-exercise heart rate associated with a larger 60-s drop? ({n_txt})",
                 "key": "correlation"})

    # 4 mean recovery curves (extra view)
    fig, ax = plt.subplots(figsize=(7, 4.4))
    for g, c in ((ga, COL["A"]), (gb, COL["B"])):
        sub = curves[curves[gc] == g]
        piv = sub.pivot_table(index="t_rel_s", columns="participant", values="hr_bpm")
        mu, sd = piv.mean(axis=1), piv.std(axis=1, ddof=cfg["ddof"])
        ax.plot(mu.index, mu.values, color=c, lw=2, label=f"{g} mean (n={piv.shape[1]})")
        ax.fill_between(mu.index, (mu - sd).values, (mu + sd).values, color=c, alpha=.15)
    ax.axvline(0, color="k", ls=":", lw=1); ax.axvline(60, color="gray", ls=":", lw=1)
    ax.set_xlabel("Time relative to end of exercise (s)"); ax.set_ylabel("Heart rate (bpm)")
    ax.set_title("Mean heart-rate recovery curves (band = +/-1 SD)"); ax.legend(); ax.grid(alpha=.3)
    fig.tight_layout(); fig.savefig(outdir / "fig4_recovery_curves.png", dpi=150); plt.close(fig)
    figs.append({"file": "fig4_recovery_curves.png", "type": "Line plot",
                 "title": "Mean recovery curves",
                 "question": "How does heart rate fall over time after exercise ends (t = 0 s)? Dotted line at 60 s marks the HRR60 sample.",
                 "key": "curves"})
    return figs
