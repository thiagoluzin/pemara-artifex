"""Release evidence for the local model catalog, with exact matching for LoRAs."""

import json
from functools import cache
from pathlib import Path


@cache
def inventory() -> dict:
    source = Path(__file__).resolve().parents[4] / "references" / "model_licenses.json"
    return json.loads(source.read_text(encoding="utf-8"))


def describe_lora(item: dict) -> dict:
    catalog = inventory()
    recorded = catalog["artifacts"].get(item["filename"])
    # The filename and tensor family alone do not identify the licensed bytes.
    if not recorded or recorded.get("sha256") != item["sha256"]:
        return {**item, "licenseEvidence": {"status": "unverified"}}

    evidence = {
        "status": recorded["status"],
        "sourceUrl": recorded.get("sourceUrl"),
        "terms": [catalog["terms"][key] for key in recorded["terms"]],
    }
    if recorded["status"] == "matched" and evidence["terms"]:
        return {**item, "license": evidence["terms"][0]["name"], "licenseEvidence": evidence}
    return {**item, "licenseEvidence": evidence}
