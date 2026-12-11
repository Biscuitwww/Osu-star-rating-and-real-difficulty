-- =====================================================================
-- queries.sql : representative analytical queries (run by src/run_queries.py)
-- Each block starts with "-- name:" and is saved to results/tables/q_<name>.csv
-- =====================================================================

-- name: accuracy_by_star_bucket
-- Naive view (aggregation + GROUP BY): mean accuracy and mean player pp per star bucket.
SELECT CAST(star_rating AS INTEGER)           AS star_bucket,
       COUNT(*)                               AS n_scores,
       COUNT(DISTINCT beatmap_id)             AS n_maps,
       ROUND(AVG(accuracy) * 100, 2)          AS mean_accuracy_pct,
       ROUND(AVG(player_pp), 0)               AS mean_player_pp
FROM analysis_filtered
GROUP BY star_bucket
ORDER BY star_bucket;

-- name: player_relative_performance
-- Window functions: each score compared with the same player's own average,
-- then averaged per star bucket (controls for player skill inside SQL).
WITH rel AS (
  SELECT beatmap_id, star_rating, accuracy,
         accuracy - AVG(accuracy) OVER (PARTITION BY user_id) AS acc_vs_own_mean,
         COUNT(*)  OVER (PARTITION BY user_id)                AS player_n
  FROM analysis_filtered
)
SELECT CAST(star_rating AS INTEGER)            AS star_bucket,
       COUNT(*)                                AS n_scores,
       ROUND(AVG(acc_vs_own_mean) * 100, 2)    AS mean_acc_vs_own_mean_pts
FROM rel
WHERE player_n >= 20
GROUP BY star_bucket
ORDER BY star_bucket;

-- name: most_played_maps
-- Multi-table join + HAVING: most-played maps in the sample with song metadata.
SELECT a.beatmap_id, s.artist, s.title, b.version,
       ROUND(MIN(a.star_rating), 2)            AS star_rating,
       COUNT(*)                                AS n_players,
       ROUND(AVG(a.accuracy) * 100, 2)         AS mean_accuracy_pct
FROM analysis_filtered a
JOIN beatmaps b    ON b.beatmap_id    = a.beatmap_id
JOIN beatmapsets s ON s.beatmapset_id = b.beatmapset_id
GROUP BY a.beatmap_id
HAVING COUNT(*) >= 100
ORDER BY n_players DESC
LIMIT 10;

-- name: player_skill_quintiles
-- NTILE window function: players split into 5 skill groups by pp.
WITH p AS (
  SELECT user_id, pp, NTILE(5) OVER (ORDER BY pp) AS skill_quintile FROM users WHERE pp > 0
)
SELECT p.skill_quintile,
       ROUND(MIN(p.pp), 0) AS min_pp, ROUND(MAX(p.pp), 0) AS max_pp,
       COUNT(a.score_id)   AS n_scores,
       ROUND(AVG(a.star_rating), 2)    AS mean_star_played,
       ROUND(AVG(a.accuracy) * 100, 2) AS mean_accuracy_pct
FROM p LEFT JOIN analysis_filtered a ON a.user_id = p.user_id
GROUP BY p.skill_quintile
ORDER BY p.skill_quintile;

-- name: mod_usage
-- Bit-mask decoding: share of raw scores per common mod combination.
SELECT CASE enabled_mods
         WHEN 0 THEN 'NoMod' WHEN 8 THEN 'HD' WHEN 16 THEN 'HR' WHEN 24 THEN 'HDHR'
         WHEN 64 THEN 'DT' WHEN 72 THEN 'HDDT' WHEN 1 THEN 'NF' WHEN 2 THEN 'EZ'
         ELSE 'other' END                                       AS mods,
       COUNT(*)                                                 AS n_scores,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM scores), 1) AS pct
FROM scores
GROUP BY mods
ORDER BY n_scores DESC;

-- name: residual_labels_by_star_bucket
-- Reads the model output written back into the database by src/analyze_maps.py.
SELECT CAST(star_rating AS INTEGER) AS star_bucket,
       COUNT(*)                     AS n_maps,
       SUM(label = 'underrated')    AS underrated,
       SUM(label = 'overrated')     AS overrated,
       ROUND(AVG(mean_resid) * 100, 2) AS mean_resid_pts
FROM map_residuals
GROUP BY star_bucket
ORDER BY star_bucket;
