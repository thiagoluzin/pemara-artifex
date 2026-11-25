from uuid import uuid4
import pytest
from pydantic import ValidationError
from app.generation import quick_video as video
from app.generation.contracts import TextVideoRequest
from .test_sonus import _validate_contract

def test_four_keyframes_survive_request_and_conditioning():
    ids=[str(uuid4()) for _ in range(4)]
    req=dict(projectId=str(uuid4()),requestId=str(uuid4()),prompt="Ensaio a dois.",
             contentKind="live_action",intent="reference_to_video",profileId=video.CHOREO,
             videoTier="master",clipMode="reference",referenceAssetIds=ids,
             motion={"contact":32,"release":38,"action":"travel"})
    payload=TextVideoRequest.model_validate(req).model_dump(mode="json")
    _validate_contract("generation-request.schema.json",payload)
    graph=video.native_graph(payload,91,"demo")
    last=["6",0]
    for i,f in enumerate([0,32,38,123]):
        key=f"motion_guide_{i}"
        n=graph[key]["inputs"]
        assert n["positive"]==last and n["image"]==[f"ref_{i}",0] and n["frame_idx"]==f
        last=[key,0]
    assert graph["7"]["inputs"]["conditioning"]==last and graph["8"]["inputs"]["steps"]==20
    for bad in (dict(motion={"contact":32,"release":31}),dict(referenceAssetIds=ids[:3]),dict(profileId=video.BASE),dict(clipMode="pair")):
        with pytest.raises(ValidationError):
            TextVideoRequest.model_validate({**req, **bad})
def test_pose_configuration_survives_session_restart(tmp_path, monkeypatch):
    import json
    from app.generation.motion_review import MODEL_KEYS, _local_models
    from app.workspace.errors import WorkspaceError
    from app.workspace.files import DataFiles

    files = DataFiles(tmp_path)
    saved = {}
    for key in MODEL_KEYS:
        monkeypatch.delenv(key, raising=False)
        model = tmp_path / key
        model.touch()
        saved[key] = str(model)
    with pytest.raises(WorkspaceError) as error:
        _local_models(files)
    assert error.value.code == "MOTION_MODELS_UNAVAILABLE"
    (tmp_path / "motion-models.json").write_text(json.dumps(saved), "utf-8")
    assert {k: str(p) for k, p in _local_models(files).items()} == saved
    monkeypatch.setenv(MODEL_KEYS[0], saved[MODEL_KEYS[1]])
    assert _local_models(files)[MODEL_KEYS[0]] == tmp_path / MODEL_KEYS[1]
