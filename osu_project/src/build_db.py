"""Step 1: create the SQLite database, load the CSVs, build indexes and the analysis table.

Usage:  python src/build_db.py --data sample      (or --data full)
"""
import os
import sqlite3
import time

import pandas as pd

import config as C


def load_csvs(con, ddir):
    f = C.CSV_FILES
    beatmaps = pd.read_csv(os.path.join(ddir, f["beatmaps"]))
    meta = pd.read_csv(os.path.join(ddir, f["beatmaps_meta"]))[["beatmap_id", "osu_file_version"]]
    beatmaps = beatmaps.merge(meta, on="beatmap_id", how="left")
    diff = pd.read_csv(os.path.join(ddir, f["difficulty_nomod"]), header=None,
                       names=["beatmap_id", "star_rating"])
    tables = {
        "users": pd.read_csv(os.path.join(ddir, f["users"])),
        "beatmapsets": pd.read_csv(os.path.join(ddir, f["beatmapsets"])),
        "beatmaps": beatmaps,
        "difficulty_nomod": diff,
        "difficulty_attribs": pd.read_csv(os.path.join(ddir, f["difficulty_attribs"])),
        "scores": pd.read_csv(os.path.join(ddir, f["scores"])),
    }
    for name, df in tables.items():
        # append into the tables created by schema.sql (keeps types, keys)
        df = df.drop_duplicates(subset=df.columns[0])
        df.to_sql(name, con, if_exists="append", index=False, chunksize=50_000)
        print(f"  loaded {name:<20} {len(df):>10,} rows")


def run_quality_checks(con, tab_dir):
    rows = []
    text = open(os.path.join(C.SQL_DIR, "quality_checks.sql"), encoding="utf-8").read()
    for chunk in text.split(";"):
        lines = [l for l in chunk.strip().splitlines() if l.strip()]
        comments = [l for l in lines if l.startswith("--")]
        sql = "\n".join(l for l in lines if not l.startswith("--"))
        if not sql:
            continue
        name = comments[-1][2:].strip()
        rows.append({"check": name, "value": con.execute(sql).fetchone()[0]})
    # foreign-key integrity check (SQLite reports every violating row)
    con.execute("PRAGMA foreign_keys = ON")
    fk = con.execute("PRAGMA foreign_key_check").fetchall()
    rows.append({"check": "foreign_key_violations (PRAGMA foreign_key_check)", "value": len(fk)})
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(tab_dir, "quality_checks.csv"), index=False)
    print(df.to_string(index=False))


def main():
    args = C.get_args(__doc__)
    ddir, db = C.data_dir(args.data), C.db_path(args.data)
    _, tab_dir = C.out_dirs(args.data)
    if os.path.exists(db):
        os.remove(db)
    con = sqlite3.connect(db)
    t = time.time()
    con.executescript(open(os.path.join(C.SQL_DIR, "schema.sql"), encoding="utf-8").read())
    print(f"Loading CSVs from {ddir}")
    load_csvs(con, ddir)
    con.executescript(open(os.path.join(C.SQL_DIR, "indexes.sql"), encoding="utf-8").read())
    print("Building analysis table (sql/build_analysis.sql)")
    con.executescript(open(os.path.join(C.SQL_DIR, "build_analysis.sql"), encoding="utf-8").read())
    con.commit()
    print("Quality checks:")
    run_quality_checks(con, tab_dir)
    con.close()
    print(f"Database ready: {db}  ({time.time() - t:.0f} s)")


if __name__ == "__main__":
    main()
