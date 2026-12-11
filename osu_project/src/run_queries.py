"""Step 5: run the representative SQL queries and an index benchmark.

Usage:  python src/run_queries.py --data sample
Outputs: results/<data>/tables/q_<name>.csv and index_benchmark.csv
"""
import os
import sqlite3
import time

import numpy as np
import pandas as pd

import config as C


def index_benchmark(con, n=200):
    """Time a per-map lookup on analysis_scores with and without its beatmap_id index."""
    maps = [r[0] for r in con.execute(f"SELECT beatmap_id FROM map_counts ORDER BY RANDOM() LIMIT {n}")]
    q = "SELECT COUNT(*), AVG(accuracy) FROM analysis_scores WHERE beatmap_id = ?"

    def run():
        t = time.perf_counter()
        for m in maps:
            con.execute(q, (m,)).fetchall()
        return (time.perf_counter() - t) / len(maps) * 1000

    con.execute("DROP INDEX IF EXISTS idx_an_map")
    plan_without = " | ".join(r[-1] for r in con.execute("EXPLAIN QUERY PLAN " + q, (maps[0],)))
    without = run()
    con.execute("CREATE INDEX idx_an_map ON analysis_scores(beatmap_id)")
    plan_with = " | ".join(r[-1] for r in con.execute("EXPLAIN QUERY PLAN " + q, (maps[0],)))
    with_idx = run()
    return pd.DataFrame([
        {"setting": "no index", "ms_per_query": without, "query_plan": plan_without},
        {"setting": "index on beatmap_id", "ms_per_query": with_idx, "query_plan": plan_with},
    ])


def main():
    args = C.get_args(__doc__)
    _, tab_dir = C.out_dirs(args.data)
    con = sqlite3.connect(C.db_path(args.data))
    for name, sql in C.read_sql_blocks(os.path.join(C.SQL_DIR, "queries.sql")).items():
        t = time.perf_counter()
        res = pd.read_sql(sql, con)
        res.to_csv(os.path.join(tab_dir, f"q_{name}.csv"), index=False)
        print(f"\n== {name}  ({time.perf_counter() - t:.2f} s)\n{res.to_string(index=False)}")
    bench = index_benchmark(con)
    bench.to_csv(os.path.join(tab_dir, "index_benchmark.csv"), index=False)
    print("\n== index benchmark\n" + bench.to_string(index=False))
    print(f"speed-up: {bench.ms_per_query[0] / bench.ms_per_query[1]:.0f}x")
    con.commit()


if __name__ == "__main__":
    main()
