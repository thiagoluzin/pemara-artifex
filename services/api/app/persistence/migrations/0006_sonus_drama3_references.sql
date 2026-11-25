ALTER TABLE sonus_voice_profiles ADD COLUMN label TEXT;
ALTER TABLE sonus_voice_profiles ADD COLUMN transcript TEXT;
ALTER TABLE sonus_voice_profiles ADD COLUMN allow_conversion INTEGER NOT NULL DEFAULT 0 CHECK(allow_conversion IN (0, 1));
