ALTER TABLE projects ADD COLUMN archive_id TEXT;
ALTER TABLE projects ADD COLUMN storage_phase TEXT CHECK(storage_phase IN (
  'archive', 'archive_cleanup', 'restore', 'restore_cleanup', 'delete'
));
