-- indexes.sql : created AFTER bulk loading (faster load), see src/build_db.py
CREATE INDEX IF NOT EXISTS idx_scores_beatmap   ON scores(beatmap_id);
CREATE INDEX IF NOT EXISTS idx_scores_user_map  ON scores(user_id, beatmap_id);
CREATE INDEX IF NOT EXISTS idx_scores_mods      ON scores(enabled_mods);
CREATE INDEX IF NOT EXISTS idx_beatmaps_set     ON beatmaps(beatmapset_id);
CREATE INDEX IF NOT EXISTS idx_beatmaps_mode    ON beatmaps(playmode, approved);
