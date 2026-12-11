"""Step 0 (only for the FULL dataset): turn the official MySQL dump into the CSVs in data/raw.

The dump (e.g. 2026_11_01_performance_osu_random_10000.tar.bz2) is downloaded from
https://data.ppy.sh and extracted into a folder of .sql files. This script streams the
INSERT statements (no MySQL server needed) and keeps only the columns the project uses.
The 4.7 GB attribute file is filtered to NoMod rows and pivoted to one row per map.

Usage:  python src/extract_dump.py --dump /path/to/extracted_sql_folder
Not needed for the shipped sample in data/sample.
"""
import argparse
import csv
import os
import re

import pandas as pd

import config as C

TOKEN = re.compile(r"'((?:[^'\\]|\\.)*)'|(NULL)|([^,()']+)|(\),\()|(,)")
ATTRIB_NAMES = {1: "aim", 3: "speed", 9: "max_combo_attr", 11: "star_attr", 19: "slider_factor",
                21: "speed_note_count", 23: "speed_difficult_strain_count",
                25: "aim_difficult_strain_count", 31: "aim_difficult_slider_count"}


def rows_simple(path):
    """Fast path for numeric tables without commas inside strings."""
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith("INSERT INTO"):
                body = line[line.index("VALUES (") + 8:].rstrip().rstrip(";").rstrip(")")
                for t in body.split("),("):
                    yield [x.strip("'") for x in t.split(",")]


def rows_quoted(path):
    """Tokenizer for tables whose text fields may contain commas or parentheses."""
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            if not line.startswith("INSERT INTO"):
                continue
            body = line[line.index("VALUES (") + 8:].rstrip().rstrip(";")
            body = body[:-1] if body.endswith(")") else body
            row = []
            for m in TOKEN.finditer(body):
                q, n, v, sep, _ = m.groups()
                if sep:
                    yield row
                    row = []
                elif q is not None:
                    row.append(q.replace("\\'", "'"))
                elif n:
                    row.append("")
                elif v is not None:
                    row.append(v)
            if row:
                yield row


def write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as o:
        w = csv.writer(o)
        w.writerow(header)
        w.writerows(rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dump", required=True, help="folder with the extracted .sql files")
    d = p.parse_args().dump
    out = C.data_dir("full")
    os.makedirs(out, exist_ok=True)
    f = lambda name: os.path.join(d, name)

    write(os.path.join(out, "users.csv"),
          ["user_id", "pp", "global_rank", "playcount", "user_acc", "country", "seconds_played"],
          ([r[0], r[23], r[16], r[8], r[25], r[22], r[28]] for r in rows_simple(f("osu_user_stats.sql"))))

    bm_idx = [0, 1, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 19, 20, 21, 22, 27]
    bm_cols = ["beatmap_id", "beatmapset_id", "version", "total_length", "hit_length", "countTotal",
               "countNormal", "countSlider", "countSpinner", "diff_drain", "diff_size", "diff_overall",
               "diff_approach", "playmode", "approved", "difficultyrating", "max_combo", "playcount",
               "passcount", "bpm"]
    bms = [r for r in rows_quoted(f("osu_beatmaps.sql")) if len(r) == 29]
    write(os.path.join(out, "beatmaps.csv"), bm_cols, ([r[i] for i in bm_idx] for r in bms))
    write(os.path.join(out, "beatmaps_meta.csv"), ["beatmap_id", "beatmapset_id", "osu_file_version", "last_update"],
          ([r[0], r[1], r[25], r[18]] for r in bms if r[16] == "0"))

    write(os.path.join(out, "beatmapsets.csv"), ["beatmapset_id", "artist", "title", "creator", "approved_date"],
          ([r[0], r[3], r[5], r[7], r[17]] for r in rows_quoted(f("osu_beatmapsets.sql"))
           if len(r) >= 19 and r[0].isdigit()))

    write(os.path.join(out, "difficulty_nomod.csv.tmp"), ["beatmap_id", "star_rating"],
          ([r[0], r[3]] for r in rows_simple(f("osu_beatmap_difficulty.sql")) if r[1] == "0" and r[2] == "0"))
    pd.read_csv(os.path.join(out, "difficulty_nomod.csv.tmp")).to_csv(
        os.path.join(out, "difficulty_nomod.csv"), index=False, header=False)   # headerless, as loaded
    os.remove(os.path.join(out, "difficulty_nomod.csv.tmp"))

    long = ((int(r[0]), int(r[3]), float(r[4] or "nan")) for r in rows_simple(f("osu_beatmap_difficulty_attribs.sql"))
            if r[1] == "0" and r[2] == "0" and int(r[3]) in ATTRIB_NAMES)
    a = pd.DataFrame(long, columns=["beatmap_id", "attrib_id", "value"])
    a.pivot(index="beatmap_id", columns="attrib_id", values="value").rename(columns=ATTRIB_NAMES) \
        .reset_index().to_csv(os.path.join(out, "attribs_wide.csv"), index=False)

    sc_idx = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 13, 14, 15]
    sc_cols = ["score_id", "beatmap_id", "user_id", "score", "maxcombo", "rank", "count50", "count100",
               "count300", "countmiss", "enabled_mods", "date", "pp"]
    write(os.path.join(out, "scores_high.csv"), sc_cols,
          ([r[i] for i in sc_idx] for r in rows_simple(f("osu_scores_high.sql"))))
    pd.read_csv(os.path.join(out, "scores_high.csv")).to_csv(os.path.join(out, "scores_high.csv.gz"), index=False)
    os.remove(os.path.join(out, "scores_high.csv"))
    print("CSVs written to", out)


if __name__ == "__main__":
    main()
