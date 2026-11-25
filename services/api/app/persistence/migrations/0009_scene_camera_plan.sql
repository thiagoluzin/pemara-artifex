ALTER TABLE scenes ADD COLUMN camera_plan_json TEXT
    CHECK(camera_plan_json IS NULL OR json_valid(camera_plan_json));
