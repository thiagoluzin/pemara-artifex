CREATE TABLE codex_turn_receipts (
  request_id TEXT PRIMARY KEY,
  conversation_id TEXT NOT NULL,
  module TEXT NOT NULL,
  project_id TEXT REFERENCES projects(id) ON DELETE SET NULL,
  fingerprint TEXT NOT NULL,
  action TEXT NOT NULL CHECK(action IN ('chat','generation','timeline','draft')),
  effect_fingerprint TEXT,
  status TEXT,
  error TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX idx_codex_conversation ON codex_turn_receipts(conversation_id);
