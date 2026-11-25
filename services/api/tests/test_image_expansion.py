import json
from io import BytesIO
from pathlib import Path
from uuid import uuid4

import pytest
from jsonschema import Draft202012Validator
from PIL import Image
from pydantic import ValidationError

from app.generation import image_expansion
from app.generation.contracts import GenerationRequest, generation_payload
from app.generation.registry import PROFILE_ID, workflow
from app.workspace.errors import WorkspaceError

from . import test_workspace as workspace_fixture
from .test_image_masks import png
from .test_workspace import create_project, upload

workspace = workspace_fixture.workspace
PROFILE = "qwen_image_21_720p_landscape_v1"
SIDES = {"left": 5, "top": 4, "right": 20, "bottom": 0}


def test_expansion_masks_only_borders_and_preserves_rgba(workspace):
    client, _ = workspace
    project = create_project(client)["id"]
    assets = client.app.state.assets
    original = Image.new("RGBA", (40, 31), (10, 20, 30, 50))
    original.putpixel((39, 30), (77, 33, 11, 0))
    source = upload(client, project, "original.png", png(original), "image/png").json()
    options = {"referenceAssetIds": [source["id"]], "expansion": SIDES}
    profile = {"nativeWidth": 320, "nativeHeight": 180}
    job = {"project_id": project}
    guide = image_expansion.guide(assets, job, options, profile)
    alpha = guide.getchannel("A")
    assert alpha.getpixel((110, 80)) == 255
    assert alpha.getpixel((285, 80)) == 0
    blob, receipt = image_expansion.compose(
        assets, job, options, png(Image.new("RGB", (160, 90), (1, 2, 3))), profile
    )
    with Image.open(BytesIO(blob)) as result:
        assert result.size == (65, 35)
        assert result.crop((5, 4, 45, 35)).tobytes() == original.tobytes()
        assert result.getpixel((64, 34)) == (1, 2, 3, 255)
        # Immediately outside the source, the reflected edge still contributes.
        edge = result.getpixel((45, 10))
        assert 3 < edge[2] < 127 and edge[3] == 255
    assert receipt["addedPixels"] == 65 * 35 - 40 * 31
    with pytest.raises(WorkspaceError, match="VISUAL_REFERENCE_INVALID"):
        image_expansion.source_for(assets, str(uuid4()), source["id"], SIDES)
    with pytest.raises(WorkspaceError, match="EXPANSION_TOO_LARGE"):
        image_expansion.geometry((8000, 5000), SIDES)


def test_expansion_contract_matches_schema_and_sampler():
    schema = (
        Path(__file__).resolve().parents[3] / "contracts/generation-request.schema.json"
    )
    validator = Draft202012Validator(json.loads(schema.read_text("utf8")))
    params = dict(
        projectId=uuid4(),
        requestId=uuid4(),
        profileId=PROFILE,
        prompt="Continue o céu.",
    )
    base = GenerationRequest(**params)
    assert "expansion" not in generation_payload(base)
    valid = generation_payload(
        GenerationRequest(
            **params,
            intent="image_edit",
            imageMode="expand",
            referenceAssetIds=[uuid4()],
            expansion=SIDES,
        )
    )
    validator.validate(valid)
    for change in (
        {"imageMode": "reference"},
        {"expansion": dict.fromkeys(SIDES, 0)},
        {"expansion": SIDES | {"top": 2049}},
        {"expansion": SIDES | {"top": -1}},
        {"expansion": SIDES | {"top": 1.5}},
        {"referenceAssetIds": []},
        {"expansion": None},
    ):
        bad = valid | change
        assert not validator.is_valid(bad)
        with pytest.raises(ValidationError):
            GenerationRequest.model_validate(bad)
    graph = workflow("Continue.", 1, "job", PROFILE, "expand")
    assert graph["5"]["inputs"]["latent_image"] == ["border_latent", 0]
    assert graph["border_latent"]["inputs"] == {
        "samples": ["source_latent", 0],
        "mask": ["ref", 1],
    }
    with pytest.raises(ValueError):
        workflow("Continue.", 1, "job", PROFILE_ID, "expand")
