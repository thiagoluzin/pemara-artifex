ALTER TABLE clips ADD COLUMN take_version_id TEXT REFERENCES take_versions(id);

CREATE TABLE timeline_revisions (
    timeline_id TEXT NOT NULL REFERENCES timelines(id) ON DELETE RESTRICT,
    revision INTEGER NOT NULL CHECK(revision >= 1),
    source TEXT NOT NULL CHECK(source IN ('manual', 'codex', 'restore')),
    snapshot_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY(timeline_id, revision)
);

CREATE TABLE take_markers (
    id TEXT PRIMARY KEY,
    version_id TEXT NOT NULL REFERENCES take_versions(id) ON DELETE RESTRICT,
    frame INTEGER NOT NULL CHECK(frame >= 0),
    note TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE INDEX idx_take_markers_version ON take_markers(version_id, frame);

CREATE TABLE timeline_exports (
    id TEXT PRIMARY KEY,
    timeline_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    content_kind TEXT NOT NULL CHECK(content_kind IN ('live_action','animation','mixed')),
    status TEXT NOT NULL CHECK(status IN ('QUEUED','RUNNING','COMPLETED','FAILED','CANCELED','INTERRUPTED')),
    cancel_requested INTEGER NOT NULL DEFAULT 0 CHECK(cancel_requested IN (0,1)),
    receipt_json TEXT,
    error_code TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY(timeline_id, revision) REFERENCES timeline_revisions(timeline_id, revision) ON DELETE RESTRICT
);
CREATE INDEX idx_timeline_exports_queue ON timeline_exports(status, created_at, id);
