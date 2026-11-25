from io import BytesIO
from uuid import uuid4
import hashlib

import pytest
from PIL import Image, ImageDraw
from pydantic import ValidationError

from app.generation import image_masks
from app.generation.contracts import GenerationRequest, generation_payload
from app.persistence.assets import Assets
from app.workspace.errors import WorkspaceError
from app.workspace.media import PNG
from . import test_generation as generation_fixture
from .test_generation import make_request
from . import test_workspace as workspace_fixture
from .test_workspace import create_project, upload

local_generation = generation_fixture.local_generation
workspace = workspace_fixture.workspace


def png(image):
    stream = BytesIO()
    image.save(stream, "PNG")
    return stream.getvalue()


def test_masks_are_recoverable_scoped_assets(workspace):
    client, _ = workspace
    project = create_project(client)["id"]
    source = upload(
        client, project, "original.png", png(Image.new("RGB", (48, 30))), "image/png"
    ).json()
    url = "/v1/assets/" + source["id"] + "/masks"
    args = {
        "params": {"requestId": str(uuid4())},
        "headers": {"Content-Type": "image/png"},
    }
    selection = Image.new("RGBA", (48, 30))
    assert (
        client.post(url, content=png(selection), **args).json()["error"]["code"]
        == "MASK_EMPTY"
    )
    assert (
        client.post(url, content=png(Image.new("RGBA", (4, 4))), **args).status_code
        == 422
    )
    ImageDraw.Draw(selection).rectangle((8, 6, 20, 17), fill="white")
    result = client.post(url, content=png(selection), **args)
    assert result.status_code == 201, result.text
    mask = result.json()
    assert client.post(url, content=png(selection), **args).json()["id"] == mask["id"]
    assert client.get(url).json() == [mask]
    assert (
        client.get(url + "/" + mask["id"]).content
        == client.get(mask["previewUrl"]).content
    )
    assert client.get("/v1/assets", params={"projectId": project}).json()["items"] == [
        source
    ]
    selection.putpixel((10, 10), (0, 0, 0, 0))
    second = client.post(
        url,
        content=png(selection),
        headers=args["headers"],
        params={"requestId": str(uuid4())},
    ).json()
    assert second["id"] != mask["id"]
    reopened = Image.open(BytesIO(client.get(second["previewUrl"]).content)).getchannel(
        "A"
    )
    assert reopened.getpixel((10, 10)) == 0
    assets = client.app.state.assets
    with pytest.raises(WorkspaceError, match="MASK_SOURCE_MISMATCH"):
        image_masks.resolve(
            assets, create_project(client, "Outro")["id"], source["id"], mask["id"]
        )


def test_worker_registers_only_the_masked_change(local_generation):
    fake, database, service, worker = local_generation
    base = make_request(database)
    project = str(base.projectId)
    assets = Assets(database)
    original = Image.new("RGBA", (73, 111), (140, 25, 16, 170))
    blob = png(original)
    stage = assets.stage(project, "original.png", PNG, len(blob))
    try:
        stage.source.write_bytes(blob)
        source = assets.register(
            project, str(uuid4()), stage, hashlib.sha256(blob).hexdigest(), len(blob)
        )
    finally:
        stage.cleanup()
    selection = Image.new("RGBA", original.size)
    ImageDraw.Draw(selection).rectangle((3, 9, 20, 27), fill="white")
    selection.putpixel((13, 11), (0, 0, 0, 0))
    mask = image_masks.save_mask(assets, source["id"], str(uuid4()), png(selection))
    params = base.model_dump(mode="json") | {
        "intent": "image_edit",
        "imageMode": "mask",
        "referenceAssetIds": [source["id"]],
        "maskAssetId": mask["id"],
    }
    request = GenerationRequest.model_validate(params)
    with pytest.raises(ValidationError):
        GenerationRequest.model_validate(params | {"maskAssetId": None})
    assert "maskAssetId" not in generation_payload(base)
    job = service.jobs.submit(request, service.registry.select(base))
    worker.tick()
    staged = fake.root / "input" / "artifex" / job["jobId"] / "ref_0.png"
    assert staged.is_file()
    fake.succeed(job["jobId"])
    worker.tick()
    done = service.jobs.get(job["jobId"])
    assert done["status"] == "COMPLETED", done
    receipt = done["receipt"]
    assert receipt["maskedEdit"]["changedPixels"] == (20 - 3 + 1) * (27 - 9 + 1) - 1
    assert receipt["maskedEdit"]["outsideChangedPixels"] == 0
    path, _ = assets.preview(receipt["artifactId"])
    with Image.open(path) as output:
        assert output.size == original.size
        assert output.getpixel((13, 11)) == original.getpixel((13, 11))
        assert output.getpixel((3, 9)) == (0, 128, 128, 170)
        assert output.getchannel("A").tobytes() == original.getchannel("A").tobytes()
        for coord in [(0, 0), (21, 18), (72, 110)]:
            assert output.getpixel(coord) == original.getpixel(coord)
