"""
Research pipeline (no Flask code here):
1 Load  2 Standardize  3 Filter  4 Clean  5 Analyze  6 Visualize  8 Export
(Stage 7 "Present" happens in the Flask views.)
"""
import json, logging, platform, time
from datetime import datetime
from pathlib import Path
import numpy as np
import pandas as pd

from .errors import PipelineError
from .loader import discover_sessions, read_hr, read_tags
from .stats import run_analysis, interpret
from . import plots, animations

log = logging.getLogger("pipeline")

OPS = {
    "==": lambda s, v: s == v, "!=": lambda s, v: s != v,
    "in": lambda s, v: s.isin(v), "not_in": lambda s, v: ~s.isin(v),
}


def _native(o):
    if isinstance(o, dict):
        return {str(k): _native(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_native(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    return o


def standardize(sessions, cfg):
    """Stage 2: parse HR/tags, convert numerics, flag invalid HR. Returns parsed sessions + log lines."""
    lo, hi = cfg["hr_valid_range_bpm"]
    parsed, notes, conv_fail, invalid = [], [], 0, 0
    for s in sessions:
        try:
            start, t, hr, fails = read_hr(Path(s["folder"]) / "HR.csv")
            tags = read_tags(Path(s["folder"]) / "tags.csv", start)
        except Exception as e:                      # targeted per-file failure, logged
            notes.append(f"{s['session']}/{s['participant']}: unreadable file ({type(e).__name__}: {e})")
            continue
        bad = np.isfinite(hr) & ((hr < lo) | (hr > hi))
        invalid += int(bad.sum())
        hr = hr.copy(); hr[bad] = np.nan
        conv_fail += fails
        parsed.append({**s, "t": t, "hr": hr, "tags": tags})
    return parsed, notes, conv_fail, invalid


def apply_session_filters(table, cfg):
    notes = []
    out = table
    for f in cfg["filters"]:
        if f.get("stage", "session") != "session":
            continue
        if f["column"] not in out.columns:
            raise PipelineError(f"Filter column '{f['column']}' does not exist.")
        before = len(out)
        out = out[OPS[f["op"]](out[f["column"]], f["value"])]
        notes.append(f"Stage 3 (session table): {f['column']} {f['op']} {f['value']} -> {before} to {len(out)} sessions")
    return out, notes


def _window_mean(t, hr, t0, t1, min_n):
    m = (t >= t0) & (t <= t1) & np.isfinite(hr)
    return (float(np.mean(hr[m])) if m.sum() >= min_n else np.nan), int(m.sum())


def extract_metrics(s, cfg):
    """Stage 4 helper. Returns (metrics dict | None, reason | None, curve DataFrame | None)."""
    tags = s["tags"]
    k = cfg["exercise_end_tag_from_last"]
    if len(tags) < max(3, k):
        return None, "too few tags to locate the end of exercise", None
    t_end, t_cool = tags[-k], tags[-1]
    cool = float(t_cool - t_end)
    lo, hi = cfg["cooldown_expected_s"]
    if not lo <= cool <= hi:
        return None, f"cool-down interval {cool:.0f}s outside expected {lo}-{hi}s (tag rule not satisfied)", None
    t, hr, n = s["t"], s["hr"], cfg["min_window_samples"]
    hr_end, _ = _window_mean(t, hr, t_end - cfg["window_end_s"], t_end, n)
    h = cfg["window_rec_half_s"]
    hr60, _ = _window_mean(t, hr, t_end + 60 - h, t_end + 60 + h, n)
    hr120, _ = _window_mean(t, hr, t_end + 120 - h, t_end + 120 + h, n)
    m = (t >= t_end - 30) & (t <= t_end + 15) & np.isfinite(hr)
    hr_peak = float(np.max(hr[m])) if m.sum() >= n else np.nan
    metrics = {
        "participant": s["participant"], "session": s["session"], "cohort": s["cohort"],
        "hr_end_bpm": hr_end, "hr_peak_bpm": hr_peak, "hr_60s_bpm": hr60, "hr_120s_bpm": hr120,
        "hrr60_bpm": hr_end - hr60, "hrr120_bpm": hr_end - hr120,
        "hrr60_pct": (hr_end - hr60) / hr_end * 100 if hr_end else np.nan,
        "exercise_duration_s": float(t_end - tags[0]), "cooldown_interval_s": cool,
    }
    # curve resampled at 1 s relative to t_end (for graphs/animation)
    t0, t1 = cfg["anim_t_range_s"]
    grid = np.arange(t0, t1 + 1)
    ok = np.isfinite(hr)
    if ok.sum() < 2:
        return metrics, None, None
    y = np.interp(grid + t_end, t[ok], hr[ok], left=np.nan, right=np.nan)
    curve = pd.DataFrame({"participant": s["participant"], "session": s["session"],
                          "t_rel_s": grid, "hr_bpm": y}).dropna()
    return metrics, None, curve


def run_pipeline(cfg, base_dir, make_animations=True):
    base = Path(base_dir)
    t_all = time.perf_counter()
    timing, trace, exclusions = {}, [], []

    # ---- Stage 1: Load
    t = time.perf_counter()
    sessions, load_notes = discover_sessions(base, cfg)
    timing["1_load_s"] = time.perf_counter() - t
    trace.append({"stage": "1 Load", "rows_in": len(sessions) + len(load_notes), "rows_out": len(sessions),
                  "note": f"{len(load_notes)} folder(s) skipped (missing files / bad name)"})

    # ---- Stage 2: Standardize
    t = time.perf_counter()
    parsed, std_notes, conv_fail, invalid_hr = standardize(sessions, cfg)
    n_hr = int(sum(len(p["hr"]) for p in parsed))
    timing["2_standardize_s"] = time.perf_counter() - t
    trace.append({"stage": "2 Standardize", "rows_in": len(sessions), "rows_out": len(parsed),
                  "note": f"{conv_fail} non-numeric HR sample(s) -> NaN; {invalid_hr} HR sample(s) outside "
                          f"{cfg['hr_valid_range_bpm']} bpm -> NaN (flagged)"})

    # ---- Stage 3: Filter (unique filter on session table)
    t = time.perf_counter()
    table = pd.DataFrame([{k: v for k, v in p.items() if k not in ("t", "hr", "tags")} for p in parsed])
    filtered, filt_notes = apply_session_filters(table, cfg)
    keep = set(filtered.index)
    parsed = [p for i, p in enumerate(parsed) if i in keep]
    timing["3_filter_s"] = time.perf_counter() - t
    if not parsed:
        raise PipelineError("The approved filter retained 0 sessions. Check topic_config.py filters.")
    trace.append({"stage": "3 Filter", "rows_in": len(table), "rows_out": len(parsed), "note": cfg["filter_description"]})

    # ---- Stage 4: Clean / extract per-session recovery metrics
    t = time.perf_counter()
    rows, curves = [], []
    n_before = len(parsed)
    for p in parsed:
        if cfg["exclude_split_recordings"] and p["split_part"]:
            exclusions.append({"participant": p["participant"], "session": p["session"],
                               "reason": f"recording split in two files (_{p['split_part']}); documented in dataset"})
            continue
        m, reason, curve = extract_metrics(p, cfg)
        if m is None:
            exclusions.append({"participant": p["participant"], "session": p["session"], "reason": reason})
            continue
        rows.append(m)
        if curve is not None:
            curves.append(curve)
    metrics = pd.DataFrame(rows)
    if metrics.empty:
        raise PipelineError("No session produced valid recovery metrics. Run scripts/inspect_tags.py and "
                            "check the tag rule in topic_config.py.")
    n_valid_struct = len(metrics)
    dups = int(metrics.duplicated(subset=["participant", "session"]).sum())
    metrics = metrics.drop_duplicates(subset=["participant", "session"], keep="first")
    a, b = cfg["var_a"], cfg["var_b"]
    miss = metrics[a].isna() | metrics[b].isna()
    for _, r in metrics[miss].iterrows():
        exclusions.append({"participant": r["participant"], "session": r["session"],
                           "reason": "HR window had <%d valid samples (listwise deletion)" % cfg["min_window_samples"]})
    metrics = metrics[~miss].reset_index(drop=True)
    gc = cfg["group_col"]
    metrics = metrics[metrics[gc].isin([cfg["group_a"], cfg["group_b"]])].reset_index(drop=True)
    curves = pd.concat(curves, ignore_index=True) if curves else pd.DataFrame(
        columns=["participant", "session", "t_rel_s", "hr_bpm"])
    curves = curves.merge(metrics[["participant", "session"]], on=["participant", "session"])
    # outlier flag (not removed)
    lo = np.percentile(metrics[a], 25) - cfg["outlier_k"] * np.subtract(*np.percentile(metrics[a], [75, 25]))
    hi = np.percentile(metrics[a], 75) + cfg["outlier_k"] * np.subtract(*np.percentile(metrics[a], [75, 25]))
    metrics["hrr60_outlier_flag"] = (metrics[a] < lo) | (metrics[a] > hi)
    timing["4_clean_s"] = time.perf_counter() - t
    trace.append({"stage": "4 Clean", "rows_in": n_before, "rows_out": len(metrics),
                  "note": f"{len(exclusions)} excluded, {dups} duplicate(s) removed; outliers flagged, not removed. {cfg['missing_rule']}"})

    # ---- Stage 5: Analyze
    t = time.perf_counter()
    res = run_analysis(metrics, cfg)
    text = interpret(res, cfg)
    timing["5_analyze_s"] = time.perf_counter() - t

    # ---- Stage 6: Visualize + Stage 8: Export
    t = time.perf_counter()
    out_static, out_anim, out_tab = base / "outputs/static", base / "outputs/animations", base / "outputs/tables"
    for d in (out_static, out_anim, out_tab, base / "data/processed"):
        d.mkdir(parents=True, exist_ok=True)
    figs = plots.make_static_plots(metrics, curves, cfg, out_static)
    timing["6a_static_plots_s"] = time.perf_counter() - t
    t = time.perf_counter()
    anims = animations.make_animations(metrics, curves, cfg, out_anim) if make_animations else []
    timing["6b_animations_s"] = time.perf_counter() - t

    # curve-based interpretation
    ga, gb = cfg["group_a"], cfg["group_b"]
    t60 = []
    for g in (ga, gb):
        sub = curves[curves[gc] == g]
        piv = sub.pivot_table(index="t_rel_s", columns="participant", values="hr_bpm")
        if 0 in piv.index and 60 in piv.index:
            t60.append(f"{g}: mean HR {piv.loc[0].mean():.0f} bpm at t=0 s and {piv.loc[60].mean():.0f} bpm at t=60 s")
    text["curves"] = ("; ".join(t60) + ". Curves are means of wrist-PPG-derived heart rate and can be affected by motion artifacts.") if t60 else "Curve summary unavailable."
    text["anim1"] = "Press Play to watch the group-mean heart rate fall after t = 0 s (end of exercise). Compare how fast each exercise type declines."
    text["anim2"] = "Press Play to watch sessions appear one by one. This shows how the scatter pattern builds up as the sample grows; frames are not time."

    t = time.perf_counter()
    metrics.round(3).to_csv(base / "data/processed/cleaned_metrics.csv", index=False)
    metrics.round(3).to_csv(out_tab / "cleaned_metrics.csv", index=False)
    curves.round(2).to_csv(out_tab / "recovery_curves.csv", index=False)
    pd.DataFrame(trace).to_csv(out_tab / "cleaning_summary.csv", index=False)
    pd.DataFrame(exclusions).to_csv(out_tab / "exclusions.csv", index=False)
    flat = pd.DataFrame(res["descriptive"]).T.reset_index().rename(columns={"index": "variable"})
    flat.to_csv(out_tab / "descriptive_statistics.csv", index=False)
    timing["8_export_s"] = time.perf_counter() - t
    timing["total_s"] = time.perf_counter() - t_all

    preview = metrics.head(cfg["preview_rows"]).round(2)
    results = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "topic": {k: cfg[k] for k in ("topic_id", "title", "pillar", "problem", "research_question",
                                       "dataset_name", "dataset_url", "dataset_doi", "dataset_license",
                                       "filter_description", "ddof_note", "device")},
        "n_sessions_analyzed": int(len(metrics)),
        "n_participants": int(metrics["participant"].nunique()),
        "group_sizes": metrics[gc].value_counts().to_dict(),
        "trace": trace, "load_notes": load_notes + std_notes, "filter_notes": filt_notes,
        "exclusions": exclusions, "duplicates_removed": dups,
        "stats": res, "interpretation": text, "figures": figs, "animations": anims,
        "preview_columns": list(preview.columns), "preview_rows": preview.values.tolist(),
        "timing": {**timing, "hr_samples_processed": n_hr, "sessions_loaded": len(sessions),
                   "conditions": f"Python {platform.python_version()}, {platform.system()}, wall-clock perf_counter"},
    }
    (out_tab / "results.json").write_text(json.dumps(_native(results), indent=2))
    log.info("Pipeline finished in %.2fs", timing["total_s"])
    return results
