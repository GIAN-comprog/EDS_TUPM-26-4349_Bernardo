"""VERIFY THE RECOVERY-EVENT RULE before trusting results.
Prints, for every session, the number of tags and the seconds between consecutive tags, plus the
interval between the last two tags (expected ~240 s for cohort V1 aerobic/anaerobic cool-downs).
Usage:  python scripts/inspect_tags.py
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import numpy as np
from analysis.topic_config import TOPIC
from analysis.loader import discover_sessions, read_hr, read_tags

base = Path(__file__).resolve().parent.parent
sessions, notes = discover_sessions(base, TOPIC)
for n in notes:
    print("NOTE:", n)
for s in sessions:
    try:
        start, t, hr, _ = read_hr(Path(s["folder"]) / "HR.csv")
        tags = read_tags(Path(s["folder"]) / "tags.csv", start)
    except Exception as e:
        print(f"{s['session']:9s} {s['participant']:4s} ERROR {e}"); continue
    gaps = np.diff(tags).round(0).astype(int).tolist()
    print(f"{s['session']:9s} {s['participant']:4s}{('_'+s['split_part']) if s['split_part'] else '':3s} "
          f"tags={len(tags):2d} gaps(s)={gaps}  recording={t[-1]:.0f}s")
