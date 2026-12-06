"""Stage 6b - two playable data animations (Plotly, exported as self-contained HTML)."""
from pathlib import Path
import numpy as np


def _controls(frame_ms=250):
    return [dict(type="buttons", direction="left", x=0.0, y=-0.18, showactive=False, buttons=[
        dict(label="Play", method="animate",
             args=[None, dict(frame=dict(duration=frame_ms, redraw=True), fromcurrent=True, transition=dict(duration=0))]),
        dict(label="Pause", method="animate",
             args=[[None], dict(frame=dict(duration=0, redraw=False), mode="immediate", transition=dict(duration=0))]),
    ])]


def _slider(names, prefix):
    return [dict(active=0, x=0.18, y=-0.12, len=0.8, currentvalue=dict(prefix=prefix),
                 steps=[dict(label=str(n), method="animate",
                             args=[[str(n)], dict(mode="immediate", frame=dict(duration=0, redraw=True),
                                                  transition=dict(duration=0))]) for n in names])]


def make_animations(df, curves, cfg, outdir):
    import plotly.graph_objects as go
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    gc, ga, gb = cfg["group_col"], cfg["group_a"], cfg["group_b"]
    a, b = cfg["var_a"], cfg["var_b"]
    colors = {ga: "#C41E3A", gb: "#2B6CB0"}
    results = []

    # ---- Animation 1: chronological reveal of mean recovery curves (frame = seconds since exercise end)
    means = {}
    for g in (ga, gb):
        piv = curves[curves[gc] == g].pivot_table(index="t_rel_s", columns="participant", values="hr_bpm")
        means[g] = piv.mean(axis=1)
    t0, t1 = cfg["anim_t_range_s"]
    frames_t = list(range(t0, t1 + 1, cfg["anim_step_s"]))
    ymin = float(min(m.min() for m in means.values())) - 5
    ymax = float(max(m.max() for m in means.values())) + 5

    def trace(g, T):
        s = means[g][means[g].index <= T]
        return go.Scatter(x=s.index, y=s.values, mode="lines", name=f"{g} mean", line=dict(color=colors[g], width=3))
    fig = go.Figure(data=[trace(ga, frames_t[0]), trace(gb, frames_t[0])],
                    frames=[go.Frame(data=[trace(ga, T), trace(gb, T)], name=str(T)) for T in frames_t])
    fig.update_layout(
        title="Animation 1 - Heart-rate recovery curve revealed over time (frame = seconds relative to end of exercise)",
        xaxis=dict(title="Time relative to end of exercise (s)", range=[t0, t1]),
        yaxis=dict(title="Mean heart rate (bpm)", range=[ymin, ymax]),
        updatemenus=_controls(), sliders=_slider(frames_t, "t = "), margin=dict(b=120),
        shapes=[dict(type="line", x0=0, x1=0, y0=ymin, y1=ymax, line=dict(dash="dot", color="black"))])
    f1 = "anim1_recovery_reveal.html"
    fig.write_html(str(outdir / f1), include_plotlyjs=True, full_html=True, auto_play=False)
    results.append({"file": f1, "title": "Recovery curve reveal (time-based)",
                    "frame_variable": "Seconds relative to the end of exercise (s); valid chronological frames from the tag-defined end of exercise.",
                    "scale": "Axes are fixed across frames.", "key": "anim1"})

    # ---- Animation 2: cumulative observations (frame = number of sessions accumulated)
    d = df.sort_values(["participant", gc]).reset_index(drop=True)
    N = len(d)
    xr = [float(d[b].min()) - 5, float(d[b].max()) + 5]
    yr = [float(d[a].min()) - 3, float(d[a].max()) + 3]

    def sc(upto):
        out = []
        for g in (ga, gb):
            s = d.iloc[:upto]
            s = s[s[gc] == g]
            out.append(go.Scatter(x=s[b], y=s[a], mode="markers", name=g, text=s["participant"],
                                  marker=dict(color=colors[g], size=11)))
        return out
    steps = list(range(1, N + 1))
    fig2 = go.Figure(data=sc(1), frames=[go.Frame(data=sc(k), name=str(k)) for k in steps])
    fig2.update_layout(
        title="Animation 2 - Sessions accumulate one by one (cross-sectional; frame = cumulative sessions, ordered by participant ID)",
        xaxis=dict(title=cfg["labels"][b], range=xr), yaxis=dict(title=cfg["labels"][a], range=yr),
        updatemenus=_controls(350), sliders=_slider(steps, "sessions shown = "), margin=dict(b=120))
    f2 = "anim2_cumulative_sessions.html"
    fig2.write_html(str(outdir / f2), include_plotlyjs=True, full_html=True, auto_play=False)
    results.append({"file": f2, "title": "Cumulative sessions (observation-based)",
                    "frame_variable": "Number of sessions accumulated, ordered by participant ID. NOT a time axis: sessions come from different people.",
                    "scale": "Axes are fixed across frames.", "key": "anim2"})
    return results
