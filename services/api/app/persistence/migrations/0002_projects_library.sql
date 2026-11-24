ALTER TABLE episodes ADD COLUMN position INTEGER NOT NULL DEFAULT 0 CHECK(position >= 0);
ALTER TABLE episodes ADD COLUMN archived_at TEXT;
ALTER TABLE scenes ADD COLUMN archived_at TEXT;
ALTER TABLE takes ADD COLUMN archived_at TEXT;

WITH ordering AS (
  SELECT id, row_number() OVER (PARTITION BY project_id ORDER BY number, id) - 1 AS ordinal
  FROM episodes
)
UPDATE episodes SET position = (SELECT ordinal FROM ordering WHERE ordering.id = episodes.id);

WITH ordering AS (
  SELECT id, row_number() OVER (PARTITION BY project_id, episode_id ORDER BY position, id) - 1 AS ordinal
  FROM scenes
)
UPDATE scenes SET position = (SELECT ordinal FROM ordering WHERE ordering.id = scenes.id);

WITH ordering AS (
  SELECT id, row_number() OVER (PARTITION BY scene_id ORDER BY position, id) - 1 AS ordinal
  FROM takes
)
UPDATE takes SET position = (SELECT ordinal FROM ordering WHERE ordering.id = takes.id);

ALTER TABLE audit_events ADD COLUMN revision INTEGER;
CREATE UNIQUE INDEX idx_project_revision_audit
  ON audit_events(project_id, revision) WHERE revision IS NOT NULL;
CREATE INDEX idx_projects_recency ON projects(archived_at, updated_at DESC, id DESC);
CREATE INDEX idx_episodes_project_position ON episodes(project_id, position, id);
CREATE UNIQUE INDEX idx_assets_hash_per_project ON assets(project_id, sha256) WHERE project_id IS NOT NULL;

CREATE TABLE mutation_receipts (
  request_id TEXT PRIMARY KEY,
  fingerprint TEXT NOT NULL,
  result_json TEXT NOT NULL,
  created_at TEXT NOT NULL
);
