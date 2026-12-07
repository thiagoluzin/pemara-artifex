from uuid import uuid4
from PIL import Image
import pytest
from app.generation import lighting_project, quick_video, scene_lighting
from app.generation.contracts import TextVideoRequest, generation_payload
from app.workspace.errors import WorkspaceError


@pytest.fixture
def historical_graph(monkeypatch):
    # Retirement is tested separately. These fixtures inspect graph wiring without a runtime.
    monkeypatch.setattr(quick_video, "require_allowed", lambda **_: None)
    return quick_video.native_graph


def test_blocking_guide_conditions_the_whole_sample_without_replacing_the_output(historical_graph):
    refs = [uuid4() for _ in range(3)]
    req = TextVideoRequest(requestId=uuid4(), projectId=uuid4(), profileId=quick_video.ABIRAY_TURBO,
        clipMode="reference", intent="reference_to_video", prompt="Oficina", contentKind="live_action",
        referenceAssetIds=refs, lightingAnchorAssetIds=refs[:2], videoTier="draft",
        spectrum=False, fifteenSeconds=True, blockingGuideAssetId=uuid4())
    graph = historical_graph(generation_payload(req), 1, "test")
    assert graph["7"]["inputs"]["conditioning"] == ["blocking_guide", 0]
    assert graph["blocking_guide"]["inputs"]["positive"] == ["timed_anchor_1", 0]
    assert graph["blocking_guide"]["inputs"]["image"] == ["blocking_frames", 0]
    assert graph["11"]["inputs"]["latent_image"] == ["6", 1]
    assert graph["first_360"]["inputs"]["image"] == ["13", 0]


@pytest.mark.parametrize("timed_only", [False, True])
def test_abiray_separates_timed_guides_per_take(timed_only, historical_graph):
    refs = [uuid4() for _ in range(4)]
    req = TextVideoRequest(requestId=uuid4(), projectId=uuid4(), profileId=quick_video.ABIRAY_TURBO,
        clipMode="reference", intent="reference_to_video", prompt="Oficina", contentKind="live_action",
        referenceAssetIds=refs, lightingAnchorAssetIds=refs[:2], spectrum=False, fifteenSeconds=True,
        realismStrength=0.75, timedAnchorsOnly=timed_only)
    graph = historical_graph(generation_payload(req), 1, "test")
    assert graph["realism"]["inputs"]["strength_model"] == 0.75
    assert graph["turbo_ref2v"]["inputs"]["strength_model"] == 1
    inputs = graph["6"]["inputs"]
    ports = [value[0] for key, value in inputs.items() if key.startswith("ref_images.")]
    assert ports == (["ref_2", "ref_3"] if timed_only else ["ref_0", "ref_1", "ref_2", "ref_3"])
    assert inputs["ref_images.ref_image_0"][0] == ports[0]
    assert [graph[f"timed_anchor_{i}"]["inputs"]["frame_idx"] for i in range(2)] == [0, 359]


def test_measured_profile_preserves_seed_and_binds_all_inputs(historical_graph):
    refs=[uuid4() for _ in range(9)]
    request=TextVideoRequest(requestId=uuid4(),projectId=uuid4(),profileId=quick_video.ABIRAY,
        clipMode="reference",intent="reference_to_video",prompt="Oficina",contentKind="live_action",
        referenceAssetIds=refs,lightingAnchorAssetIds=refs[:2],seed=1130202615,fifteenSeconds=True)
    payload=generation_payload(request)
    graph=historical_graph(payload,request.seed,"test")
    model=graph["7"]["inputs"]["model"][0]
    chain=[]
    while model:
        node=graph[model]
        chain.append(node["class_type"])
        model=node["inputs"].get("model",[None])[0]
    assert chain == ["SpectrumApplyMiniMaxH3","PemaraH3SageLongSequencePatch",
        "MiniMaxH3MemoryEfficientSageAttentionPatch","MiniMaxH3SigmaShift","LoraLoaderModelOnly","UNETLoader"]
    assert graph["1"]["inputs"]["unet_name"]==quick_video.ABIRAY_MODEL
    assert graph["realism"]["inputs"]["strength_model"]==1.5
    assert graph["first_360"]["inputs"]["length"]==360
    for i in range(9):
        assert graph["6"]["inputs"][f"ref_images.ref_image_{i}"]==[f"ref_{i}",0]
    assert graph["9"]["inputs"]["noise_seed"]==1130202615


def test_ref2va_checks_both_storyboards_without_metering_portrait(tmp_path):
    project=uuid4()
    files=[]
    for i,color in enumerate((100,155,210)):
        path=tmp_path/f"{i}.png"
        Image.new("RGB",(160,90),(color,)*3).save(path)
        files.append(path)
    class Assets:
        def get(self,key):
            return {"projectId":str(project),"kind":"image"}
        def preview(self,key):
            return files[int(key)],"image/png"
    assets=Assets()
    profile=scene_lighting.save_profile(tmp_path,files[0],"0",dict(
        points=[dict(name=str(i),x=.2+i*.2,y=.5) for i in range(3)],direction="Luz fixa."))
    recipe=dict(clipMode="reference",referenceAssetIds=["0","1","2"],lightingAnchorAssetIds=["0","1"])
    with pytest.raises(WorkspaceError) as error:
        lighting_project.verify(assets,project,recipe,profile)
    assert error.value.code=="LIGHTING_ANCHOR_MISMATCH"
    lighting_project.verify(assets,project,{**recipe,"lightingAnchorAssetIds":["0"]},profile)
