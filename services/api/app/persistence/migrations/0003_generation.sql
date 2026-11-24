ALTER TABLE jobs ADD COLUMN prompt_id TEXT;
ALTER TABLE jobs ADD COLUMN stage TEXT;
ALTER TABLE jobs ADD COLUMN cancel_requested INTEGER NOT NULL DEFAULT 0 CHECK(cancel_requested IN (0, 1));
ALTER TABLE jobs ADD COLUMN started_at TEXT;
ALTER TABLE jobs ADD COLUMN finished_at TEXT;

CREATE UNIQUE INDEX idx_generation_prompt ON jobs(prompt_id) WHERE prompt_id IS NOT NULL;
CREATE INDEX idx_generation_queue ON jobs(status, created_at, id);

CREATE TABLE generation_worker (
  singleton INTEGER PRIMARY KEY CHECK(singleton = 1),
  worker_id TEXT NOT NULL,
  pid INTEGER NOT NULL,
  heartbeat TEXT NOT NULL,
  job_id TEXT REFERENCES jobs(id)
);
