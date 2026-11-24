CREATE TABLE sonus_voice_profiles (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id),
  source_asset_id TEXT REFERENCES assets(id),
  source_sha256 TEXT,
  owner_reference TEXT NOT NULL CHECK(owner_reference = 'self'),
  scope TEXT NOT NULL CHECK(scope IN ('clone', 'convert')),
  created_at TEXT NOT NULL,
  revoked_at TEXT,
  CHECK(
    (revoked_at IS NULL AND source_asset_id IS NOT NULL AND source_sha256 IS NOT NULL) OR
    (revoked_at IS NOT NULL AND source_asset_id IS NULL AND source_sha256 IS NULL)
  )
);

CREATE UNIQUE INDEX idx_sonus_voice_active
  ON sonus_voice_profiles(project_id, source_asset_id, scope) WHERE revoked_at IS NULL;
