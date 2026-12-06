"""Stage 5 - Analyze. All core statistics use NumPy."""
import numpy as np
import pandas as pd
from .errors import PipelineError


def skewness(x):
    """Fisher-Pearson moment coefficient g1 = m3 / m2^1.5 (population moments)."""
    x = np.asarray(x, float)
    m2 = np.mean((x - x.mean()) ** 2)
    if m2 == 0:
        return None
    return float(np.mean((x - x.mean()) ** 3) / m2 ** 1.5)


def iqr_bounds(x, k):
    q1, q3 = np.percentile(x, [25, 75])
    iqr = q3 - q1
    return float(q1 - k * iqr), float(q3 + k * iqr)


def describe(x, ddof, k=1.5):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if x.size <= ddof or x.size < 2:
        raise PipelineError(f"Insufficient data: {x.size} observation(s) cannot give a sample SD (ddof={ddof}).")
    q1, q3 = np.percentile(x, [25, 75])
    lo, hi = iqr_bounds(x, k)
    return {
        "n": int(x.size), "mean": float(np.mean(x)), "median": float(np.median(x)),
        "std": float(np.std(x, ddof=ddof)), "variance": float(np.var(x, ddof=ddof)),
        "min": float(x.min()), "max": float(x.max()), "range": float(np.ptp(x)),
        "q1": float(q1), "q3": float(q3), "iqr": float(q3 - q1),
        "skewness": skewness(x),
        "outlier_low_bound": lo, "outlier_high_bound": hi,
        "outliers_flagged": int(np.sum((x < lo) | (x > hi))),
    }


def pearson(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if x.size < 3:
        return {"r": None, "note": "fewer than 3 pairs"}
    if np.std(x) == 0 or np.std(y) == 0:
        return {"r": None, "note": "a variable is constant; Pearson r is undefined"}
    return {"r": float(np.corrcoef(x, y)[0, 1]), "note": ""}


def spearman(x, y):
    rx = pd.Series(x).rank().to_numpy()
    ry = pd.Series(y).rank().to_numpy()
    return pearson(rx, ry)


def strength_word(r):
    if r is None:
        return "undefined"
    a = abs(r)
    return "very weak" if a < .2 else "weak" if a < .4 else "moderate" if a < .6 else "strong" if a < .8 else "very strong"


def compare_groups(df, var, group_col, groups, ddof, min_n, k=1.5):
    out = {}
    for g in groups:
        vals = df.loc[df[group_col] == g, var].to_numpy(float)
        vals = vals[np.isfinite(vals)]
        if vals.size < min_n:
            out[g] = {"n": int(vals.size), "insufficient": True}
        else:
            out[g] = describe(vals, ddof, k)
    ga, gb = groups
    diff = None
    if not out[ga].get("insufficient") and not out[gb].get("insufficient"):
        a, b = out[ga], out[gb]
        sp = np.sqrt(((a["n"] - 1) * a["std"] ** 2 + (b["n"] - 1) * b["std"] ** 2) / (a["n"] + b["n"] - 2)) \
            if ddof == 1 else None
        diff = {"mean_difference": a["mean"] - b["mean"],
                "cohens_d": float((a["mean"] - b["mean"]) / sp) if sp else None}
    return {"groups": out, "difference": diff}


def run_analysis(df, cfg):
    ddof, k = cfg["ddof"], cfg["outlier_k"]
    a, b = cfg["var_a"], cfg["var_b"]
    if len(df) < cfg["min_group_n"] * 2:
        raise PipelineError(f"Insufficient data: only {len(df)} valid sessions remain after cleaning.")
    res = {"descriptive": {a: describe(df[a], ddof, k), b: describe(df[b], ddof, k)}}
    pr, sr = pearson(df[a], df[b]), spearman(df[a], df[b])
    res["correlation"] = {"pearson": pr, "spearman": sr, "n": int(len(df)),
                          "pair": [a, b]}
    groups = [cfg["group_a"], cfg["group_b"]]
    res["comparison"] = {a: compare_groups(df, a, cfg["group_col"], groups, ddof, cfg["min_group_n"], k),
                         b: compare_groups(df, b, cfg["group_col"], groups, ddof, cfg["min_group_n"], k)}
    return res


def interpret(res, cfg):
    """Data-driven plain-language findings (edit/extend them in your own words in the paper)."""
    a, b = cfg["var_a"], cfg["var_b"]
    u = cfg["units"]
    d = res["descriptive"][a]
    t = {}
    gap = d["mean"] - d["median"]
    skew = d["skewness"]
    sk = "roughly symmetric" if skew is None or abs(skew) < .5 else ("right-skewed" if skew > 0 else "left-skewed")
    t["distribution"] = (
        f"Across n={d['n']} sessions, {a} has mean {d['mean']:.1f} {u[a]}, median {d['median']:.1f} {u[a]} "
        f"(mean - median = {gap:+.1f}), SD {d['std']:.1f} {u[a]}. The distribution is {sk} "
        f"(skewness {skew:.2f}) and {d['outliers_flagged']} value(s) were flagged by the "
        f"{cfg['outlier_k']}xIQR rule. A flag marks an unusual value only; it is not proof of a "
        f"sensor fault or abnormal physiology." if skew is not None else
        f"{a}: mean {d['mean']:.1f}, median {d['median']:.1f}; skewness undefined (constant data).")
    cmp = res["comparison"][a]
    ga, gb = cfg["group_a"], cfg["group_b"]
    A, B = cmp["groups"][ga], cmp["groups"][gb]
    if cmp["difference"] and not A.get("insufficient") and not B.get("insufficient"):
        df_ = cmp["difference"]
        d_txt = f" (Cohen's d = {df_['cohens_d']:.2f})" if df_["cohens_d"] is not None else ""
        t["comparison"] = (
            f"{ga} (n={A['n']}) had mean {a} {A['mean']:.1f} {u[a]} versus {B['mean']:.1f} {u[a]} for "
            f"{gb} (n={B['n']}); difference {df_['mean_difference']:+.1f} {u[a]}{d_txt}. This describes the "
            "observed sample and does not by itself show that exercise type causes the difference.")
    else:
        t["comparison"] = "At least one comparison group has too few sessions for a reliable summary."
    c = res["correlation"]
    pr = c["pearson"]["r"]
    if pr is None:
        t["correlation"] = f"Correlation is not reported: {c['pearson']['note']}."
    else:
        sr = c["spearman"]["r"]
        direction = "positive" if pr > 0 else "negative"
        t["correlation"] = (
            f"Pearson r = {pr:.2f} ({strength_word(pr)} {direction}) and Spearman rho = "
            f"{sr:.2f} between {b} and {a} (n={c['n']}). Association is not causation, and Pearson r "
            "captures linear relationships only; the two sessions types are pooled here.")
    return t
