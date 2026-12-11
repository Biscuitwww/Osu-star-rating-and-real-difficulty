"""Shared paths and settings. All scripts take --data sample|full (default: sample)."""
import argparse
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SQL_DIR = os.path.join(ROOT, "sql")
RESULTS = os.path.join(ROOT, "results")
FIG_DIR = os.path.join(RESULTS, "figures")
TAB_DIR = os.path.join(RESULTS, "tables")

# Analysis settings (documented in the report)
MIN_SCORES_PER_MAP = 30      # also hard-coded in sql/build_analysis.sql
EFFECT_SIZE = 0.02           # |mean residual| > 2 accuracy points to label a map
N_FOLDS = 5
N_BOOT = 1000
SEED = 0

# CSV files expected in the data folder (produced by src/extract_dump.py)
CSV_FILES = {
    "users": "users.csv",
    "beatmapsets": "beatmapsets.csv",
    "beatmaps": "beatmaps.csv",
    "beatmaps_meta": "beatmaps_meta.csv",
    "difficulty_nomod": "difficulty_nomod.csv",
    "difficulty_attribs": "attribs_wide.csv",
    "scores": "scores_high.csv.gz",
}


def get_args(description=""):
    p = argparse.ArgumentParser(description=description)
    p.add_argument("--data", choices=["sample", "full"], default="sample",
                   help="sample = small dataset shipped in data/sample (default); "
                        "full = complete extracted dump in data/raw")
    return p.parse_args()


def data_dir(which):
    return os.path.join(ROOT, "data", "sample" if which == "sample" else "raw")


def db_path(which):
    os.makedirs(os.path.join(ROOT, "db"), exist_ok=True)
    return os.path.join(ROOT, "db", f"osu_{which}.db")


def out_dirs(which):
    """Results go to results/<which>/figures and results/<which>/tables."""
    fig = os.path.join(RESULTS, which, "figures")
    tab = os.path.join(RESULTS, which, "tables")
    os.makedirs(fig, exist_ok=True)
    os.makedirs(tab, exist_ok=True)
    return fig, tab


def read_sql_blocks(path, marker="-- name:"):
    """Split a .sql file into {name: statement} using '-- name: <name>' markers."""
    blocks, name, buf = {}, None, []
    for line in open(path, encoding="utf-8"):
        if line.startswith(marker):
            if name:
                blocks[name] = "".join(buf).strip()
            name, buf = line[len(marker):].strip(), []
        elif name is not None:
            buf.append(line)
    if name:
        blocks[name] = "".join(buf).strip()
    return blocks
