ALTER TABLE assets ADD COLUMN archived_at TEXT;
CREATE INDEX IF NOT EXISTS idx_assets_project_status ON assets(project_id, archived_at, created_at DESC, id DESC);
