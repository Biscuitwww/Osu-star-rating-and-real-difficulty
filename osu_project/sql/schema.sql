-- =====================================================================
-- schema.sql : relational schema for the osu! star-rating project
-- Database engine: SQLite 3 (bundled with Python, no server needed)
-- Source: ppy's official monthly dump (data.ppy.sh), osu! standard,
--         random_10000 player sample. Loaded by src/build_db.py.
-- =====================================================================
PRAGMA foreign_keys = OFF;   -- turned on only for the integrity check

DROP TABLE IF EXISTS scores;
DROP TABLE IF EXISTS difficulty_attribs;
DROP TABLE IF EXISTS difficulty_nomod;
DROP TABLE IF EXISTS beatmaps;
DROP TABLE IF EXISTS beatmapsets;
DROP TABLE IF EXISTS users;

-- One row per sampled player (dump table osu_user_stats)
CREATE TABLE users (
    user_id         INTEGER PRIMARY KEY,
    pp              REAL    NOT NULL,      -- performance points = skill measure
    global_rank     INTEGER,
    playcount       INTEGER,
    user_acc        REAL,                  -- lifetime accuracy (%)
    country         TEXT,
    seconds_played  INTEGER
);

-- One row per beatmap set = one song upload (dump table osu_beatmapsets)
CREATE TABLE beatmapsets (
    beatmapset_id   INTEGER PRIMARY KEY,
    artist          TEXT,
    title           TEXT,
    creator         TEXT,
    approved_date   TEXT                   -- date the set was ranked
);

-- One row per difficulty (= beatmap) inside a set (dump table osu_beatmaps)
CREATE TABLE beatmaps (
    beatmap_id      INTEGER PRIMARY KEY,
    beatmapset_id   INTEGER REFERENCES beatmapsets(beatmapset_id),
    version         TEXT,                  -- difficulty name, e.g. "Insane"
    total_length    INTEGER,
    hit_length      INTEGER,               -- seconds of active play
    countTotal      INTEGER,               -- number of hit objects
    countNormal     INTEGER,
    countSlider     INTEGER,
    countSpinner    INTEGER,
    diff_drain      REAL,                  -- HP
    diff_size       REAL,                  -- CS
    diff_overall    REAL,                  -- OD (hit-window size)
    diff_approach   REAL,                  -- AR
    playmode        INTEGER,               -- 0 = osu! standard
    approved        INTEGER,               -- 1 ranked, 2 approved, 4 loved, ...
    difficultyrating REAL,
    max_combo       INTEGER,
    playcount       INTEGER,
    passcount       INTEGER,
    bpm             REAL,
    osu_file_version INTEGER               -- .osu format version (legacy < 9)
);

-- Official NoMod star rating (dump table osu_beatmap_difficulty, mods = 0)
CREATE TABLE difficulty_nomod (
    beatmap_id      INTEGER PRIMARY KEY REFERENCES beatmaps(beatmap_id),
    star_rating     REAL NOT NULL
);

-- Official NoMod difficulty attributes, pivoted from the long table
-- osu_beatmap_difficulty_attribs (attrib_id -> column)
CREATE TABLE difficulty_attribs (
    beatmap_id                   INTEGER PRIMARY KEY REFERENCES beatmaps(beatmap_id),
    aim                          REAL,
    speed                        REAL,
    max_combo_attr               REAL,
    star_attr                    REAL,
    slider_factor                REAL,
    speed_note_count             REAL,
    speed_difficult_strain_count REAL,
    aim_difficult_strain_count   REAL,
    aim_difficult_slider_count   REAL
);

-- Each player's best score per map per mod combination (dump table osu_scores_high)
CREATE TABLE scores (
    score_id        INTEGER PRIMARY KEY,
    beatmap_id      INTEGER NOT NULL REFERENCES beatmaps(beatmap_id),
    user_id         INTEGER NOT NULL REFERENCES users(user_id),
    score           INTEGER,
    maxcombo        INTEGER,
    rank            TEXT,                  -- letter grade
    count50         INTEGER,
    count100        INTEGER,
    count300        INTEGER,
    countmiss       INTEGER,
    enabled_mods    INTEGER,               -- bit mask, 0 = NoMod
    date            TEXT,
    pp              REAL
);
