CREATE TABLE film_plans (
    project_id TEXT NOT NULL REFERENCES projects(id),
    revision INTEGER NOT NULL CHECK(revision >= 1),
    sequences_json TEXT NOT NULL,
    PRIMARY KEY(project_id, revision)
);
CREATE TABLE film_parts (
    project_id TEXT NOT NULL REFERENCES projects(id),
    cache_key TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    PRIMARY KEY(project_id, cache_key)
);
CREATE TABLE film_exports (
    id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    content_kind TEXT NOT NULL CHECK(content_kind IN ('animation','live_action','mixed')),
    status TEXT NOT NULL CHECK(status IN ('QUEUED','RUNNING','PAUSING','PAUSED','FAILED','COMPLETED')),
    done INTEGER NOT NULL DEFAULT 0,
    reused INTEGER NOT NULL DEFAULT 0,
    attempt INTEGER NOT NULL DEFAULT 0,
    receipt_json TEXT,
    error_code TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY(project_id, revision) REFERENCES film_plans(project_id, revision)
);
CREATE INDEX film_exports_queue ON film_exports(status, created_at, id);
