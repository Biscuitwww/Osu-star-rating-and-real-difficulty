"""Step 2: exploratory data analysis. Reads from the SQLite database (not from CSVs).

Usage:  python src/eda.py --data sample
Outputs: results/<data>/figures/fig_eda_*.png, results/<data>/tables/eda_summary.json
"""
import json
import os
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

import config as C
from plot_style import BLUE, RED, setup

setup()


def main():
    args = C.get_args(__doc__)
    fig_dir, tab_dir = C.out_dirs(args.data)
    con = sqlite3.connect(C.db_path(args.data))
    df = pd.read_sql("SELECT * FROM analysis_filtered", con)
    mc = pd.read_sql("SELECT n_scores FROM map_counts", con)
    out = {"n_rows": len(df), "n_maps": int(df.beatmap_id.nunique()), "n_players": int(df.user_id.nunique())}

    # --- per-map aggregates (selection bias) ---
    pm = df.groupby("beatmap_id").agg(star=("star_rating", "first"), mean_acc=("accuracy", "mean"),
                                      mean_pp=("player_pp", "mean"), n=("accuracy", "size")).reset_index()
    r1, p1 = spearmanr(pm.star, pm.mean_acc)
    r2, p2 = spearmanr(pm.star, pm.mean_pp)
    out.update(spearman_star_vs_mean_acc=r1, p_star_vs_mean_acc=p1,
               spearman_star_vs_mean_player_pp=r2, p_star_vs_mean_player_pp=p2)

    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.8))
    axs[0].hexbin(pm.star, pm.mean_acc * 100, gridsize=45, cmap="Blues", mincnt=1, bins="log")
    axs[0].set(xlabel="Star rating", ylabel="Mean accuracy on map (%)",
               title=f"Naive view (Spearman ρ = {r1:+.2f})")
    axs[1].hexbin(pm.star, pm.mean_pp, gridsize=45, cmap="Blues", mincnt=1, bins="log")
    axs[1].set(xlabel="Star rating", ylabel="Mean pp of players on map",
               title=f"Who plays each map (ρ = {r2:+.2f})")
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig_eda_selection_bias.png"))
    plt.close(fig)

    # --- distributions: accuracy, player pp, scores per map ---
    users = df.groupby("user_id").player_pp.first()
    out.update(acc_mean=df.accuracy.mean(), acc_median=df.accuracy.median(), acc_skew=df.accuracy.skew(),
               acc_share_above_90=(df.accuracy > 0.9).mean(), pp_median=users.median(), pp_skew=users.skew(),
               logpp_skew=np.log(users).skew(), maps_total=len(mc),
               maps_below_30=int((mc.n_scores < 30).sum()), median_scores_per_map=float(mc.n_scores.median()))
    fig, axs = plt.subplots(1, 3, figsize=(7.2, 2.3))
    axs[0].hist(df.accuracy * 100, bins=70, color=BLUE)
    axs[0].set(xlabel="Accuracy (%)", ylabel="Scores", title="Accuracy (left-skewed)")
    axs[1].hist(np.log10(users), bins=50, color=BLUE)
    axs[1].set(xlabel="log10(player pp)", ylabel="Players", title="Player skill")
    axs[2].hist(np.log10(mc.n_scores), bins=50, color=BLUE)
    axs[2].axvline(np.log10(C.MIN_SCORES_PER_MAP), color=RED, ls="--", lw=1)
    axs[2].set(xlabel="log10(scores per map)", ylabel="Maps", title="Scores per map")
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig_eda_distributions.png"))
    plt.close(fig)

    # --- what star rating is made of: rank correlations between map attributes ---
    cols = ["star_rating", "aim", "speed", "ar", "od", "cs", "bpm", "note_density", "slider_ratio", "hit_length"]
    maps = df.groupby("beatmap_id")[cols].first()
    corr = maps.corr(method="spearman")
    corr.round(3).to_csv(os.path.join(tab_dir, "eda_attribute_correlations.csv"))
    fig, ax = plt.subplots(figsize=(4.6, 3.8))
    im = ax.imshow(corr.values, cmap="RdBu_r", vmin=-1, vmax=1)
    ax.set_xticks(range(len(cols)), cols, rotation=60, ha="right")
    ax.set_yticks(range(len(cols)), cols)
    for i in range(len(cols)):
        for j in range(len(cols)):
            ax.text(j, i, f"{corr.values[i, j]:.1f}", ha="center", va="center", fontsize=6,
                    color="white" if abs(corr.values[i, j]) > 0.6 else "black")
    fig.colorbar(im, ax=ax, shrink=0.8, label="Spearman ρ")
    ax.set_title("Map attributes (per map)")
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig_eda_attribute_corr.png"))
    plt.close(fig)
    out["spearman_star_with"] = corr["star_rating"].drop("star_rating").round(3).to_dict()

    json.dump(out, open(os.path.join(tab_dir, "eda_summary.json"), "w"), indent=1, default=float)
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
