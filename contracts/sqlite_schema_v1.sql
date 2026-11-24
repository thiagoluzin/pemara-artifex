-- ARTIFEX initial SQLite model (blueprint; Inkling should implement real migrations).
-- Sem dados pessoais, sem paths absolutos. IDs são gerados na camada de aplicação.
PRAGMA foreign_keys=ON;
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS schema_migrations (
  version INTEGER PRIMARY KEY,
  applied_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS projects (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  kind TEXT NOT NULL CHECK(kind IN ('film','series','commercial','audio','photo','mixed')),
  aspect_ratio TEXT NOT NULL DEFAULT '16:9',
  summary TEXT NOT NULL DEFAULT '',
  default_style_profile_id TEXT,
  revision INTEGER NOT NULL DEFAULT 1 CHECK(revision >= 1),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  archived_at TEXT
);

CREATE TABLE IF NOT EXISTS episodes (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
  number INTEGER NOT NULL CHECK(number >= 1),
  title TEXT NOT NULL,
  created_at TEXT NOT NULL,
  UNIQUE(project_id, number)
);

CREATE TABLE IF NOT EXISTS scenes (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
  episode_id TEXT REFERENCES episodes(id) ON DELETE RESTRICT,
  position INTEGER NOT NULL CHECK(position >= 0),
  title TEXT NOT NULL,
  direction TEXT NOT NULL DEFAULT '',
  duration_seconds REAL NOT NULL DEFAULT 0 CHECK(duration_seconds >= 0),
  continuity_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_scenes_project ON scenes(project_id,episode_id,position);

CREATE TABLE IF NOT EXISTS takes (
  id TEXT PRIMARY KEY,
  scene_id TEXT NOT NULL REFERENCES scenes(id) ON DELETE RESTRICT,
  position INTEGER NOT NULL CHECK(position >= 0),
  title TEXT NOT NULL,
  direction TEXT NOT NULL DEFAULT '',
  style_profile_id TEXT,
  revision INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_takes_scene ON takes(scene_id,position);

CREATE TABLE IF NOT EXISTS assets (
  id TEXT PRIMARY KEY,
  project_id TEXT REFERENCES projects(id) ON DELETE RESTRICT,
  kind TEXT NOT NULL CHECK(kind IN ('image','video','audio','reference','document')),
  sha256 TEXT NOT NULL CHECK(length(sha256)=64),
  size_bytes INTEGER NOT NULL CHECK(size_bytes >= 0),
  mime TEXT NOT NULL,
  relative_path TEXT NOT NULL,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  origin_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  UNIQUE(relative_path)
);
CREATE INDEX IF NOT EXISTS idx_assets_project ON assets(project_id,created_at);

CREATE TABLE IF NOT EXISTS take_versions (
  id TEXT PRIMARY KEY,
  take_id TEXT NOT NULL REFERENCES takes(id) ON DELETE RESTRICT,
  parent_version_id TEXT REFERENCES take_versions(id) ON DELETE RESTRICT,
  asset_id TEXT REFERENCES assets(id) ON DELETE RESTRICT,
  parameters_json TEXT NOT NULL DEFAULT '{}',
  human_review_status TEXT NOT NULL DEFAULT 'PENDING'
    CHECK(human_review_status IN ('PENDING','APPROVED','REJECTED')),
  review_note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_versions_take ON take_versions(take_id,created_at);

CREATE TABLE IF NOT EXISTS characters (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
  name TEXT NOT NULL,
  contract_json TEXT NOT NULL DEFAULT '{}',
  references_json TEXT NOT NULL DEFAULT '[]',
  voice_profile_id TEXT,
  revision INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY,
  request_id TEXT NOT NULL UNIQUE,
  project_id TEXT REFERENCES projects(id) ON DELETE RESTRICT,
  media_type TEXT NOT NULL CHECK(media_type IN ('video','image','audio','export')),
  engine_id TEXT,
  status TEXT NOT NULL CHECK(status IN ('DRAFT','VALIDATING','QUEUED','WAITING_FOR_RESOURCES','RUNNING','VERIFYING','COMPLETED','FAILED','CANCELED','INTERRUPTED')),
  progress REAL NOT NULL DEFAULT 0 CHECK(progress BETWEEN 0 AND 1),
  request_json TEXT NOT NULL,
  receipt_json TEXT,
  error_json TEXT,
  owner_json TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_jobs_project_status ON jobs(project_id,status,created_at);

CREATE TABLE IF NOT EXISTS job_events (
  job_id TEXT NOT NULL REFERENCES jobs(id) ON DELETE RESTRICT,
  seq INTEGER NOT NULL CHECK(seq >= 1),
  type TEXT NOT NULL,
  data_json TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY(job_id, seq)
);

CREATE TABLE IF NOT EXISTS timelines (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
  name TEXT NOT NULL,
  width INTEGER NOT NULL CHECK(width >= 1),
  height INTEGER NOT NULL CHECK(height >= 1),
  fps_numerator INTEGER NOT NULL CHECK(fps_numerator >= 1),
  fps_denominator INTEGER NOT NULL DEFAULT 1 CHECK(fps_denominator >= 1),
  revision INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tracks (
  id TEXT PRIMARY KEY,
  timeline_id TEXT NOT NULL REFERENCES timelines(id) ON DELETE RESTRICT,
  kind TEXT NOT NULL CHECK(kind IN ('video','voice','music','sfx','text')),
  position INTEGER NOT NULL CHECK(position >= 0),
  name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS clips (
  id TEXT PRIMARY KEY,
  track_id TEXT NOT NULL REFERENCES tracks(id) ON DELETE RESTRICT,
  asset_id TEXT NOT NULL REFERENCES assets(id) ON DELETE RESTRICT,
  source_start_frames INTEGER NOT NULL DEFAULT 0,
  source_end_frames INTEGER NOT NULL CHECK(source_end_frames > source_start_frames),
  timeline_start_frames INTEGER NOT NULL CHECK(timeline_start_frames >= 0),
  volume REAL NOT NULL DEFAULT 1 CHECK(volume >= 0 AND volume <= 4),
  revision INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS voice_consents (
  id TEXT PRIMARY KEY,
  project_id TEXT REFERENCES projects(id) ON DELETE RESTRICT,
  asset_id TEXT REFERENCES assets(id) ON DELETE RESTRICT,
  subject_label TEXT NOT NULL,
  authorized_by TEXT NOT NULL,
  scope TEXT NOT NULL,
  consent_at TEXT NOT NULL,
  revoked_at TEXT
);

CREATE TABLE IF NOT EXISTS agent_proposals (
  id TEXT PRIMARY KEY,
  project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE RESTRICT,
  source TEXT NOT NULL,
  action TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('PENDING','APPROVED','REJECTED','EXECUTED','FAILED')),
  changes_json TEXT NOT NULL,
  description TEXT NOT NULL,
  created_at TEXT NOT NULL,
  reviewed_at TEXT,
  reviewed_by TEXT
);

CREATE TABLE IF NOT EXISTS audit_events (
  id TEXT PRIMARY KEY,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  project_id TEXT,
  metadata_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL
);
