-- =====================================================================
-- build_analysis.sql : builds the modeling table inside the database
-- One row = one player's best NoMod score on one ranked osu! standard map
-- =====================================================================
DROP TABLE IF EXISTS analysis_scores;
CREATE TABLE analysis_scores AS
WITH nomod AS (                       -- 1) keep NoMod scores, deduplicate
  SELECT s.*,
         ROW_NUMBER() OVER (PARTITION BY s.user_id, s.beatmap_id
                            ORDER BY s.score DESC) AS rn
  FROM scores s
  WHERE s.enabled_mods = 0
)
SELECT n.score_id, n.user_id, n.beatmap_id, n.date,
       n.count300, n.count100, n.count50, n.countmiss, n.maxcombo,
       -- 2) osu! standard accuracy formula
       (300.0*n.count300 + 100.0*n.count100 + 50.0*n.count50)
         / (300.0*(n.count300 + n.count100 + n.count50 + n.countmiss)) AS accuracy,
       1.0*n.countmiss / (n.count300 + n.count100 + n.count50 + n.countmiss) AS miss_rate,
       d.star_rating,
       a.aim, a.speed, a.slider_factor, a.speed_note_count,
       a.aim_difficult_strain_count, a.speed_difficult_strain_count,
       b.diff_approach AS ar, b.diff_overall AS od, b.diff_size AS cs, b.diff_drain AS hp,
       b.bpm, b.hit_length, b.countTotal AS n_objects,
       1.0*b.countSlider / b.countTotal AS slider_ratio,
       1.0*b.countTotal / MAX(b.hit_length, 1) AS note_density,
       b.osu_file_version, b.beatmapset_id,
       u.pp AS player_pp
FROM nomod n
JOIN beatmaps b           ON b.beatmap_id = n.beatmap_id      -- 3) integrate 5 tables
JOIN difficulty_nomod d   ON d.beatmap_id = n.beatmap_id
JOIN difficulty_attribs a ON a.beatmap_id = n.beatmap_id
JOIN users u              ON u.user_id    = n.user_id
WHERE n.rn = 1
  AND b.playmode = 0
  AND b.approved IN (1, 2)        -- ranked / approved: official star rating and pp
  AND u.pp > 0
  AND (n.count300 + n.count100 + n.count50 + n.countmiss) > 0;

CREATE INDEX idx_an_map  ON analysis_scores(beatmap_id);
CREATE INDEX idx_an_user ON analysis_scores(user_id);

-- 4) per-map counts and the two filters (>= 30 scores, non-legacy file format)
DROP TABLE IF EXISTS map_counts;
CREATE TABLE map_counts AS
SELECT beatmap_id, COUNT(*) AS n_scores, MIN(osu_file_version) AS osu_file_version
FROM analysis_scores GROUP BY beatmap_id;
CREATE UNIQUE INDEX idx_mc_map ON map_counts(beatmap_id);

DROP VIEW IF EXISTS analysis_filtered;
CREATE VIEW analysis_filtered AS
SELECT a.*
FROM analysis_scores a
JOIN map_counts c USING (beatmap_id)
WHERE c.n_scores >= 30
  AND c.osu_file_version >= 9;    -- legacy formats (2007-2010) excluded, see report Sec. 3
