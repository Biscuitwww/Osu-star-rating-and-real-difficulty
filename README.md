My project is in the osu_project/ folder.

To view it: open osu_project/osu_project.ipynb. The notebook was already run, so every table, figure and result is visible without running anything.
To re-run it: open the notebook from inside the osu_project/ folder and choose Run → Run All Cells.

What the notebook does:
Builds a SQLite database (db/osu_sample.db) from the data in data/sample/, using the SQL files in sql/.
Runs the data-quality checks, exploratory analysis, model comparison, per-map analysis (RQ1–RQ3) and SQL queries.

Data:
data/sample/ is a 1,500-beatmap sample of ppy's official osu! data dump (https://data.ppy.sh, November 2026).
The full dump is not included because ppy asks that it not be republished. README.md explains how to download and process it.
The numbers in my report come from the full dataset. Those results are saved in results/full/, so the notebook's numbers on the sample are similar but not identical.

The src folder in the submited folder is empty but I cannot delete it because it still shows "Delete Failed Directory /home/zs481/assignments/Final Project Submission/src not empty", it has nothing to do with any part of the proejct.
