"""Copy only the needed files (HR.csv, tags.csv, subject-info.csv, notes) from the downloaded PhysioNet
dataset into data/raw/Wearable_Dataset. Original files are copied byte-for-byte, never modified.

Usage:  python scripts/prepare_data.py PATH_TO_EXTRACTED_DATASET
"""
import shutil, sys
from pathlib import Path

KEEP = {"HR.csv", "tags.csv"}
EXTRA = {"subject-info.csv", "data_constraints.txt", "LICENSE.txt", "SHA256SUMS.txt"}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    src = Path(sys.argv[1])
    hits = list(src.rglob("Wearable_Dataset"))
    if not hits:
        sys.exit("Could not find a 'Wearable_Dataset' folder under " + str(src))
    ds = hits[0]
    dst = Path(__file__).resolve().parent.parent / "data/raw/Wearable_Dataset"
    n = 0
    for kind in ("AEROBIC", "ANAEROBIC"):
        for sub in sorted(p for p in (ds / kind).iterdir() if p.is_dir()):
            for name in KEEP:
                f = sub / name
                if f.is_file():
                    out = dst / kind / sub.name / name
                    out.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(f, out); n += 1
    for extra in list(ds.glob("*")) + list(ds.parent.glob("*")):
        if extra.name in EXTRA and extra.is_file():
            dst.mkdir(parents=True, exist_ok=True)
            shutil.copy2(extra, dst / extra.name)
    print(f"Copied {n} files to {dst}")


if __name__ == "__main__":
    main()
