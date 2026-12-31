-- SQLite schema for FreelancerJobItem records and their required skills.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS freelancer_jobs (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    date_scraped  TEXT NOT NULL,
    url           TEXT NOT NULL UNIQUE,
    title         TEXT NOT NULL,
    description   TEXT NOT NULL,
    is_open       INTEGER NOT NULL CHECK (is_open IN (0, 1)),
    average_price REAL,
    min_price     REAL,
    max_price     REAL,
    currency      TEXT,
    is_fixed      INTEGER CHECK (is_fixed IN (0, 1)),
    bids          INTEGER CHECK (bids IS NULL OR bids >= 0),
    is_private    INTEGER NOT NULL CHECK (is_private IN (0, 1)),

    UNIQUE(title, description)
);

CREATE TABLE IF NOT EXISTS skills (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS job_skills (
    job_id   INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    PRIMARY KEY (job_id, skill_id),
    FOREIGN KEY (job_id) REFERENCES freelancer_jobs (id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES skills (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_job_skills_skill_id
    ON job_skills (skill_id);
