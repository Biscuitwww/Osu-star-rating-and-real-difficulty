"""Step 4: per-map analysis (RQ1-RQ3) from the out-of-fold predictions stored in SQLite.

- underrated index = mean residual (actual - Model A prediction) per map
- bootstrap 95% CI per map, Benjamini-Hochberg across maps, effect-size threshold
- RQ1: Spearman between star rating and skill-adjusted difficulty
- robustness: split-half reliability across players, miss-rate target
- RQ3: how labelled maps differ in their attributes
Writes table `map_residuals` back into the database.

Usage:  python src/analyze_maps.py --data sample
"""
import json
import os
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, spearmanr, ttest_1samp

import config as C
from plot_style import BLUE, GREY, RED, setup

setup()

ATTRS = ["star_rating", "aim", "speed", "ar", "od", "cs", "bpm", "note_density", "slider_ratio", "hit_length"]


def bh(p, alpha=0.05):
    """Benjamini-Hochberg: boolean array of discoveries."""
    p = np.asarray(p)
    order = np.argsort(p)
    thresh = alpha * np.arange(1, len(p) + 1) / len(p)
    passed = p[order] <= thresh
    k = np.where(passed)[0].max() + 1 if passed.any() else 0
    out = np.zeros(len(p), bool)
    out[order[:k]] = True
    return out


def per_map_stats(df, resid_col, rng):
    rows = []
    for bid, g in df.groupby("beatmap_id", sort=False):
        r = g[resid_col].values
        boot = r[rng.integers(0, len(r), (C.N_BOOT, len(r)))].mean(1)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        rows.append((bid, len(r), r.mean(), lo, hi, ttest_1samp(r, 0).pvalue))
    return pd.DataFrame(rows, columns=["beatmap_id", "n", "mean_resid", "ci_lo", "ci_hi", "p"])


def main():
    args = C.get_args(__doc__)
    fig_dir, tab_dir = C.out_dirs(args.data)
    con = sqlite3.connect(C.db_path(args.data))
    df = pd.read_sql("""
        SELECT a.beatmap_id, a.user_id, a.accuracy, a.miss_rate, p.pred_A, p.pred_skill, p.pred_miss_A
        FROM analysis_filtered a JOIN predictions p USING (score_id)""", con)
    maps = pd.read_sql(f"""
        SELECT a.beatmap_id, {', '.join('MIN(a.' + c + ') AS ' + c for c in ATTRS)},
               s.artist, s.title, b.version, s.approved_date
        FROM analysis_filtered a JOIN beatmaps b USING (beatmap_id)
        JOIN beatmapsets s ON s.beatmapset_id = b.beatmapset_id
        GROUP BY a.beatmap_id""", con)
    rng = np.random.default_rng(C.SEED)
    out = {}

    # --- underrated index with CI, BH and effect size ---
    df["resid"] = df.accuracy - df.pred_A
    mr = per_map_stats(df, "resid", rng).merge(maps, on="beatmap_id")
    mr["bh_sig"] = bh(mr.p.values)
    sig_under = (mr.ci_hi < 0) & mr.bh_sig
    sig_over = (mr.ci_lo > 0) & mr.bh_sig
    mr["label"] = np.select([sig_under & (mr.mean_resid < -C.EFFECT_SIZE),
                             sig_over & (mr.mean_resid > C.EFFECT_SIZE)],
                            ["underrated", "overrated"], "consistent")
    out["n_maps"] = len(mr)
    out["ci_only_share_significant"] = float(((mr.ci_hi < 0) | (mr.ci_lo > 0)).mean())
    out["bh_significant"] = int(mr.bh_sig.sum())
    out["labels"] = mr.label.value_counts().to_dict()
    out["mean_resid_sd_pts"] = float(mr.mean_resid.std() * 100)

    # --- RQ1: star rating vs skill-adjusted difficulty (expected given skill - actual) ---
    df["skill_gap"] = df.pred_skill - df.accuracy
    adj = df.groupby("beatmap_id").skill_gap.mean().rename("adj_difficulty")
    mr = mr.merge(adj, on="beatmap_id")
    rho = spearmanr(mr.star_rating, mr.adj_difficulty).correlation
    boot = []
    for _ in range(500):
        i = rng.integers(0, len(mr), len(mr))
        boot.append(spearmanr(mr.star_rating.values[i], mr.adj_difficulty.values[i]).correlation)
    out["rq1_spearman_star_vs_adjusted_difficulty"] = rho
    out["rq1_ci95"] = list(np.percentile(boot, [2.5, 97.5]))
    # within each 1-star bucket: how much does skill-adjusted difficulty still vary?
    mr["star_bucket"] = mr.star_rating.clip(upper=8).astype(int)
    within = mr.groupby("star_bucket").agg(n_maps=("beatmap_id", "size"),
                                           adj_diff_sd_pts=("adj_difficulty", lambda s: s.std() * 100),
                                           underrated=("label", lambda s: (s == "underrated").sum()),
                                           overrated=("label", lambda s: (s == "overrated").sum()))
    within.round(3).to_csv(os.path.join(tab_dir, "rq1_within_star_bucket.csv"))

    # --- Robustness 1: split-half reliability across players ---
    users = df.user_id.unique()
    half = set(rng.choice(users, len(users) // 2, replace=False))
    df["half"] = df.user_id.isin(half)
    h = df.groupby(["beatmap_id", "half"]).resid.agg(["mean", "size"]).unstack()
    h = h[(h["size"][True] >= 10) & (h["size"][False] >= 10)]
    out["split_half_maps"] = len(h)
    out["split_half_spearman"] = spearmanr(h["mean"][True], h["mean"][False]).correlation

    # --- Robustness 2: miss-rate target (not tied to OD hit windows) ---
    df["resid_miss"] = df.pred_miss_A - df.miss_rate   # positive = fewer misses than expected
    mm = df.groupby("beatmap_id").resid_miss.mean()
    mr = mr.merge(mm.rename("mean_resid_miss"), on="beatmap_id")
    out["accuracy_vs_missrate_index_spearman"] = spearmanr(mr.mean_resid, mr.mean_resid_miss).correlation
    out["od_corr_accuracy_index"] = spearmanr(mr.mean_resid, mr.od).correlation
    out["od_corr_missrate_index"] = spearmanr(mr.mean_resid_miss, mr.od).correlation

    # --- RQ3: attribute profile of under- vs overrated maps ---
    prof = []
    for a in ATTRS:
        u, o, c = (mr.loc[mr.label == k, a] for k in ["underrated", "overrated", "consistent"])
        pval = mannwhitneyu(u, o).pvalue if len(u) and len(o) else np.nan
        sd = mr[a].std()
        prof.append({"attribute": a, "median_underrated": u.median(), "median_consistent": c.median(),
                     "median_overrated": o.median(), "std_diff_under_minus_over": (u.mean() - o.mean()) / sd,
                     "mannwhitney_p": pval})
    prof = pd.DataFrame(prof)
    prof.round(4).to_csv(os.path.join(tab_dir, "rq3_attribute_profile.csv"), index=False)
    out["rq3_residual_spearman_with_attribute"] = {a: spearmanr(mr.mean_resid, mr[a]).correlation for a in ATTRS}

    # --- top lists (maps with >= 100 scores, for stable estimates) ---
    cols = ["beatmap_id", "artist", "title", "version", "star_rating", "n", "mean_resid", "ci_lo", "ci_hi",
            "od", "ar", "bpm", "label"]
    big = mr[mr.n >= 100]
    big.nsmallest(10, "mean_resid")[cols].round(4).to_csv(os.path.join(tab_dir, "top10_underrated.csv"), index=False)
    big.nlargest(10, "mean_resid")[cols].round(4).to_csv(os.path.join(tab_dir, "top10_overrated.csv"), index=False)

    # --- write per-map results back to the database ---
    keep = ["beatmap_id", "n", "mean_resid", "ci_lo", "ci_hi", "p", "bh_sig", "label", "adj_difficulty",
            "mean_resid_miss", "star_rating", "od", "ar", "bpm"]
    mr[keep].to_sql("map_residuals", con, if_exists="replace", index=False)
    con.commit()

    # --- figures ---
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.8))
    colors = {"consistent": GREY, "underrated": RED, "overrated": BLUE}
    for lab in ["consistent", "overrated", "underrated"]:
        s = mr[mr.label == lab]
        axs[0].scatter(s.star_rating, s.mean_resid * 100, s=2.5, alpha=0.6, color=colors[lab],
                       label=f"{lab} ({len(s):,})", rasterized=True)
    axs[0].axhline(0, color="k", lw=0.6)
    axs[0].set(xlabel="Star rating", ylabel="Mean residual (accuracy pts)",
               title="Per-map residual after controlling for skill")
    axs[0].legend(markerscale=4, fontsize=6.5, frameon=False, loc="lower left")
    sub = prof.set_index("attribute").drop("star_rating").std_diff_under_minus_over.sort_values()
    axs[1].barh(sub.index, sub.values, color=[RED if v > 0 else BLUE for v in sub.values])
    axs[1].axvline(0, color="k", lw=0.6)
    axs[1].set(xlabel="Standardized difference (underrated − overrated)",
               title="What separates under- from overrated maps")
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig_rq2_rq3_residuals.png"))
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(3.6, 2.8))
    ax.hexbin(mr.star_rating, mr.adj_difficulty * 100, gridsize=40, cmap="Blues", mincnt=1, bins="log")
    ax.set(xlabel="Star rating", ylabel="Skill-adjusted difficulty (acc. pts)",
           title=f"RQ1: Spearman ρ = {rho:.2f}")
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig_rq1_agreement.png"))
    plt.close(fig)

    json.dump(out, open(os.path.join(tab_dir, "map_analysis_summary.json"), "w"), indent=1, default=float)
    print(json.dumps(out, indent=1, default=float))
    print(prof.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
