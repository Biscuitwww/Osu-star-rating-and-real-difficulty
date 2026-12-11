-- quality_checks.sql : each statement is one named check (name = first comment line)
-- run by src/build_db.py, results saved to results/tables/quality_checks.csv

-- raw_score_rows
SELECT COUNT(*) AS value FROM scores;
-- raw_distinct_players
SELECT COUNT(DISTINCT user_id) AS value FROM scores;
-- raw_distinct_maps
SELECT COUNT(DISTINCT beatmap_id) AS value FROM scores;
-- scores_without_pp (Loved / unranked maps)
SELECT SUM(pp IS NULL) AS value FROM scores;
-- duplicate_player_map_pairs (one best score per mod combination)
SELECT COUNT(*) AS value FROM (SELECT user_id, beatmap_id FROM scores GROUP BY 1, 2 HAVING COUNT(*) > 1);
-- pct_nomod_scores
SELECT ROUND(100.0 * SUM(enabled_mods = 0) / COUNT(*), 1) AS value FROM scores;
-- scores_referencing_missing_beatmap (orphans)
SELECT COUNT(*) AS value FROM scores s LEFT JOIN beatmaps b USING (beatmap_id) WHERE b.beatmap_id IS NULL;
-- scores_referencing_missing_user (orphans)
SELECT COUNT(*) AS value FROM scores s LEFT JOIN users u USING (user_id) WHERE u.user_id IS NULL;
-- played_maps_without_nomod_star_rating
SELECT COUNT(*) AS value FROM (SELECT DISTINCT beatmap_id FROM scores) s LEFT JOIN difficulty_nomod d USING (beatmap_id) WHERE d.beatmap_id IS NULL;
-- star_rating_mismatches_between_tables (|diff| > 0.01)
SELECT COUNT(*) AS value FROM beatmaps b JOIN difficulty_nomod d USING (beatmap_id) WHERE b.playmode = 0 AND ABS(b.difficultyrating - d.star_rating) > 0.01;
-- users_with_zero_pp
SELECT SUM(pp <= 0) AS value FROM users;
-- analysis_rows_before_map_filters
SELECT COUNT(*) AS value FROM analysis_scores;
-- maps_with_fewer_than_30_scores
SELECT COUNT(*) AS value FROM map_counts WHERE n_scores < 30;
-- legacy_maps_removed (>= 30 scores, file version < 9)
SELECT COUNT(*) AS value FROM map_counts WHERE n_scores >= 30 AND osu_file_version < 9;
-- final_rows
SELECT COUNT(*) AS value FROM analysis_filtered;
-- final_maps
SELECT COUNT(DISTINCT beatmap_id) AS value FROM analysis_filtered;
-- final_players
SELECT COUNT(DISTINCT user_id) AS value FROM analysis_filtered;
