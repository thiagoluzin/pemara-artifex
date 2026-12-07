from urllib.parse import urlsplit

from fastapi.testclient import TestClient

from app.config import settings
from app.generation.cinema_loras import PIKA_HASHES
from app.generation.model_licenses import describe_lora, inventory
from app.generation.owner_retirement import RETIRED_ENGINES
from app.main import create_app


def test_all_catalog_engines_expose_reviewed_or_pending_source_evidence(tmp_path, monkeypatch):
    origin = f"http://127.0.0.1:{settings.web_port}"
    monkeypatch.setattr(settings, "bridge_token", "license-fixture")
    with TestClient(create_app(data_root=tmp_path), base_url=origin,
                    headers={"X-Artifex-Bridge-Token": settings.bridge_token}) as client:
        response = client.get("/v1/engines")
    assert response.status_code == 200, response.text
    payload = response.json()
    catalog = payload["licenseInventory"]
    assert catalog == inventory()
    articles = catalog["artifacts"]
    terms = catalog["terms"]
    assert set(catalog["engines"]) - RETIRED_ENGINES == {item["id"] for item in payload["items"]}
    assert all(files and set(files) <= articles.keys() for files in catalog["engines"].values())
    for record in articles.values():
        assert set(record["terms"]) <= terms.keys()
        if record["status"] == "matched":
            assert record["terms"] and len(record["sha256"]) == 64
            assert urlsplit(record["sourceUrl"]).scheme == "https"
    assert all(urlsplit(entry["url"]).scheme == "https" for entry in terms.values())


def test_lora_license_only_inherits_release_evidence_for_its_recorded_sha():
    for filename, digest in PIKA_HASHES.items():
        item = {"filename": filename, "sha256": digest, "license": None}
        recorded = describe_lora(item)
        assert recorded["license"] == "MiniMax H3 Community License"
        assert recorded["licenseEvidence"]["status"] == "matched"
        unknown = describe_lora(item | {"sha256": "0" * 64})
        assert unknown["license"] is None
        assert unknown["licenseEvidence"] == {"status": "unverified"}

    name = "qwen2.1-detail-fix-2.0.safetensors"
    fix = inventory()["artifacts"][name]
    found = describe_lora({"filename": name, "sha256": fix["sha256"], "license": None})
    assert found["license"] is None
    assert found["licenseEvidence"]["status"] == "unverified"
    assert found["licenseEvidence"]["sourceUrl"] == fix["sourceUrl"]
