"""Stage 1 - Load. Reads the approved, unmodified Empatica E4 files."""
import re
from pathlib import Path
import numpy as np
import pandas as pd
from .errors import PipelineError

FOLDER_RE = re.compile(r"^([A-Za-z])(\d+)(?:_([a-z]))?$")


def discover_sessions(base_dir, cfg):
    """List every session folder and verify the required files exist."""
    root = Path(base_dir) / cfg["data_root"]
    if not root.is_dir():
        raise PipelineError(
            f"Dataset folder not found: {cfg['data_root']}. Run scripts/prepare_data.py "
            "(see README, section 'Get the dataset').")
    sessions, log = [], []
    for session_type, folder in cfg["session_folders"].items():
        sdir = root / folder
        if not sdir.is_dir():
            raise PipelineError(f"Missing folder {sdir}. Check the dataset copy.")
        for sub in sorted(p for p in sdir.iterdir() if p.is_dir()):
            m = FOLDER_RE.match(sub.name)
            missing = [f for f in cfg["required_files"] if not (sub / f).is_file()]
            if not m:
                log.append(f"{session_type}/{sub.name}: unrecognised folder name, skipped")
                continue
            if missing:
                log.append(f"{session_type}/{sub.name}: missing {', '.join(missing)}, skipped")
                continue
            letter, num, part = m.groups()
            sessions.append({
                "folder": str(sub), "participant": f"{letter}{num}",
                "session": session_type,
                "cohort": "V1" if letter == "S" else "V2",
                "split_part": part,       # None unless recording is split in two files
            })
    if not sessions:
        raise PipelineError("No usable session folders were found in the dataset.")
    return sessions, log


def read_hr(path):
    """HR.csv: row 1 = start time (UTC), row 2 = sample rate (Hz), then bpm values."""
    raw = pd.read_csv(path, header=None, dtype=str, skip_blank_lines=False)
    if len(raw) < 3:
        raise ValueError("HR.csv has no samples")
    start = pd.to_datetime(raw.iloc[0, 0], errors="raise")
    fs = float(raw.iloc[1, 0])
    if fs <= 0:
        raise ValueError("invalid sample rate")
    vals = pd.to_numeric(raw.iloc[2:, 0], errors="coerce").to_numpy(float)
    failures = int(np.isnan(vals).sum())
    t = np.arange(vals.size) / fs                  # seconds since start
    return start, t, vals, failures


def read_tags(path, start):
    try:
        raw = pd.read_csv(path, header=None)
    except pd.errors.EmptyDataError:
        return np.array([])
    ts = pd.to_datetime(raw.iloc[:, 0], errors="coerce").dropna()
    return np.sort(((ts - start).dt.total_seconds()).to_numpy(float))
