"""Step 3: model comparison with 5-fold GroupKFold (grouped by beatmap).

Reads the modeling table from SQLite, trains a baseline and several Model A / Model B
variants, writes metrics to results/ and out-of-fold predictions back into the database
(table `predictions`) for src/analyze_maps.py.

Usage:  python src/models.py --data sample
"""
import json
import os
import sqlite3
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

import config as C
from plot_style import BLUE, ORANGE, setup

setup()

FEATS_SKILL = ["log_pp"]
FEATS_A = ["star_rating", "log_pp"]
FEATS_B = FEATS_A + ["aim", "speed", "slider_factor", "speed_note_count", "ar", "od", "cs", "hp",
                     "bpm", "hit_length", "n_objects", "note_density", "slider_ratio"]


def hgb():
    return HistGradientBoostingRegressor(max_iter=300, learning_rate=0.1, random_state=C.SEED)


def model_specs():
    """name -> (feature list, factory, row-subsample for training or None)."""
    return {
        "Baseline: global mean": (None, None, None),
        "A1 Linear regression (star, log pp, star×log pp)": (FEATS_A + ["star_x_logpp"],
                                                            lambda: LinearRegression(), None),
        "A2 Gradient boosting (star, log pp)": (FEATS_A, hgb, None),
        "B1 Linear regression (+ map attributes)": (FEATS_B + ["star_x_logpp"],
                                                   lambda: make_pipeline(StandardScaler(), LinearRegression()), None),
        "B2 Random forest (+ map attributes)": (FEATS_B, lambda: RandomForestRegressor(
            n_estimators=100, max_depth=14, min_samples_leaf=20, n_jobs=-1, random_state=C.SEED), 250_000),
        "B3 Gradient boosting (+ map attributes)": (FEATS_B, hgb, None),
    }


def oof_predict(df, y, groups, feats, factory, subsample, rng):
    pred = np.zeros(len(df))
    fold_scores = []
    for tr, te in GroupKFold(n_splits=C.N_FOLDS).split(df, y, groups):
        if feats is None:
            pred[te] = y[tr].mean()
        else:
            if subsample and len(tr) > subsample:
                tr = rng.choice(tr, subsample, replace=False)
            m = factory().fit(df.iloc[tr][feats], y[tr])
            pred[te] = m.predict(df.iloc[te][feats])
        fold_scores.append(mean_absolute_error(y[te], pred[te]))
    return pred, fold_scores


def main():
    args = C.get_args(__doc__)
    fig_dir, tab_dir = C.out_dirs(args.data)
    con = sqlite3.connect(C.db_path(args.data))
    df = pd.read_sql("SELECT * FROM analysis_filtered", con)
    df["log_pp"] = np.log(df.player_pp)
    df["star_x_logpp"] = df.star_rating * df.log_pp
    y, groups = df.accuracy.values, df.beatmap_id.values
    rng = np.random.default_rng(C.SEED)

    rows, preds = [], {}
    for name, (feats, factory, sub) in model_specs().items():
        t = time.time()
        p, folds = oof_predict(df, y, groups, feats, factory, sub, rng)
        preds[name] = p
        rows.append({"model": name, "MAE_pts": mean_absolute_error(y, p) * 100,
                     "MAE_fold_sd_pts": np.std(folds) * 100,
                     "RMSE_pts": np.sqrt(mean_squared_error(y, p)) * 100,
                     "R2": r2_score(y, p), "train_rows": sub or "all", "seconds": round(time.time() - t, 1)})
        print(f"{name:<55} MAE {rows[-1]['MAE_pts']:.3f}  R2 {rows[-1]['R2']:.3f}  ({rows[-1]['seconds']} s)")
    res = pd.DataFrame(rows)
    res.round(4).to_csv(os.path.join(tab_dir, "model_results.csv"), index=False)

    # Skill-only model (for RQ1) and a miss-rate version of Model A (robustness check)
    p_skill, _ = oof_predict(df, y, groups, FEATS_SKILL, hgb, None, rng)
    p_miss, _ = oof_predict(df, df.miss_rate.values, groups, FEATS_A, hgb, None, rng)

    # Out-of-fold predictions -> database (Python -> SQL integration)
    out = pd.DataFrame({"score_id": df.score_id, "beatmap_id": df.beatmap_id, "user_id": df.user_id,
                        "pred_A": preds["A2 Gradient boosting (star, log pp)"],
                        "pred_B": preds["B3 Gradient boosting (+ map attributes)"],
                        "pred_skill": p_skill, "pred_miss_A": p_miss})
    out.to_sql("predictions", con, if_exists="replace", index=False, chunksize=100_000)
    con.execute("CREATE INDEX idx_pred_map ON predictions(beatmap_id)")
    con.commit()

    # Error analysis: MAE by star bucket and by player-skill quintile (Model A vs Model B)
    ea = pd.DataFrame({"star_bucket": df.star_rating.clip(upper=8).astype(int),
                       "skill_quintile": pd.qcut(df.player_pp, 5, labels=[1, 2, 3, 4, 5]).astype(int),
                       "err_A": np.abs(y - out.pred_A), "err_B": np.abs(y - out.pred_B)})
    by_star = ea.groupby("star_bucket")[["err_A", "err_B"]].mean().mul(100).assign(n=ea.groupby("star_bucket").size())
    by_skill = ea.groupby("skill_quintile")[["err_A", "err_B"]].mean().mul(100).assign(n=ea.groupby("skill_quintile").size())
    by_star.round(3).to_csv(os.path.join(tab_dir, "error_by_star_bucket.csv"))
    by_skill.round(3).to_csv(os.path.join(tab_dir, "error_by_skill_quintile.csv"))

    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.5), sharey=True)
    for ax, tab, lab in [(axs[0], by_star, "Star rating (bucket)"), (axs[1], by_skill, "Player skill quintile (1 = lowest pp)")]:
        x = np.arange(len(tab))
        ax.bar(x - 0.2, tab.err_A, 0.4, color=BLUE, label="Model A (star, log pp)")
        ax.bar(x + 0.2, tab.err_B, 0.4, color=ORANGE, label="Model B (+ map attributes)")
        ax.set_xticks(x, tab.index)
        ax.set_xlabel(lab)
    axs[0].set_ylabel("MAE (accuracy points)")
    axs[0].legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig_model_error_analysis.png"))
    plt.close(fig)

    # Permutation importance of Model B on one held-out fold (100k-row sample)
    tr, te = next(GroupKFold(n_splits=C.N_FOLDS).split(df, y, groups))
    mB = hgb().fit(df.iloc[tr][FEATS_B], y[tr])
    te_s = rng.choice(te, min(100_000, len(te)), replace=False)
    pi = permutation_importance(mB, df.iloc[te_s][FEATS_B], y[te_s], n_repeats=5,
                                random_state=C.SEED, scoring="neg_mean_absolute_error")
    imp = pd.DataFrame({"feature": FEATS_B, "mae_increase_pts": pi.importances_mean * 100,
                        "sd_pts": pi.importances_std * 100}).sort_values("mae_increase_pts")
    imp.round(4).to_csv(os.path.join(tab_dir, "permutation_importance_modelB.csv"), index=False)
    fig, ax = plt.subplots(figsize=(4.2, 3.2))
    ax.barh(imp.feature, imp.mae_increase_pts, xerr=imp.sd_pts, color=BLUE)
    ax.set_xlabel("MAE increase when shuffled (accuracy points)")
    ax.set_title("Model B permutation importance (held-out fold)")
    fig.tight_layout()
    fig.savefig(os.path.join(fig_dir, "fig_model_permutation_importance.png"))
    plt.close(fig)

    json.dump({"models": res.to_dict("records")}, open(os.path.join(tab_dir, "model_summary.json"), "w"),
              indent=1, default=float)
    print(res.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
