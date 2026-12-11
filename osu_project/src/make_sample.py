"""Create the small dataset in data/sample from the full CSVs in data/raw.

Picks 1,500 random ranked osu! standard maps that have >= 30 NoMod scores and keeps ALL
their scores (every mod combination, so the deduplication step is still exercised), the
players who set them, and the matching beatmap, set, star-rating and attribute rows.

Usage:  python src/make_sample.py      (needs the full database: build_db.py --data full)
"""
import os
import sqlite3

import numpy as np
import pandas as pd

import config as C

N_MAPS = 1500


def main():
    con = sqlite3.connect(C.db_path("full"))
    out = C.data_dir("sample")
    os.makedirs(out, exist_ok=True)
    pool = pd.read_sql("SELECT DISTINCT beatmap_id FROM analysis_filtered", con).beatmap_id.values
    maps = np.sort(np.random.default_rng(C.SEED).choice(pool, N_MAPS, replace=False))
    con.execute("CREATE TEMP TABLE pick(beatmap_id INTEGER PRIMARY KEY)")
    con.executemany("INSERT INTO pick VALUES (?)", [(int(m),) for m in maps])

    scores = pd.read_sql("SELECT s.* FROM scores s JOIN pick USING (beatmap_id)", con)
    users = pd.read_sql("SELECT * FROM users WHERE user_id IN (SELECT DISTINCT user_id FROM scores "
                        "WHERE beatmap_id IN (SELECT beatmap_id FROM pick))", con)
    beatmaps = pd.read_sql("SELECT b.* FROM beatmaps b JOIN pick USING (beatmap_id)", con)
    sets = pd.read_sql("SELECT * FROM beatmapsets WHERE beatmapset_id IN (SELECT beatmapset_id FROM beatmaps "
                       "WHERE beatmap_id IN (SELECT beatmap_id FROM pick))", con)
    diff = pd.read_sql("SELECT d.* FROM difficulty_nomod d JOIN pick USING (beatmap_id)", con)
    attr = pd.read_sql("SELECT a.* FROM difficulty_attribs a JOIN pick USING (beatmap_id)", con)

    f = C.CSV_FILES
    scores.to_csv(os.path.join(out, f["scores"]), index=False)
    users.to_csv(os.path.join(out, f["users"]), index=False)
    beatmaps.drop(columns="osu_file_version").to_csv(os.path.join(out, f["beatmaps"]), index=False)
    beatmaps[["beatmap_id", "beatmapset_id", "osu_file_version"]].assign(last_update="") \
        .to_csv(os.path.join(out, f["beatmaps_meta"]), index=False)
    sets.to_csv(os.path.join(out, f["beatmapsets"]), index=False)
    diff.to_csv(os.path.join(out, f["difficulty_nomod"]), index=False, header=False)
    attr.to_csv(os.path.join(out, f["difficulty_attribs"]), index=False)
    print(f"sample: {len(maps)} maps, {len(scores):,} scores, {len(users):,} players -> {out}")


if __name__ == "__main__":
    main()
