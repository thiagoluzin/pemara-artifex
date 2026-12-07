"""Resolve the project's chosen photographic reference through ARTIFEX asset ownership."""
from pathlib import Path
from uuid import UUID

from app.workspace.errors import WorkspaceError
from . import scene_lighting as light


def folder(assets, project):
    return assets.files.path(f"projects/{UUID(str(project))}")


def save(assets,project,payload):
    identifier=str(UUID(payload["assetId"]))
    meta=assets.get(identifier)
    if meta["projectId"]!=str(project) or meta["kind"]!="image":
        raise WorkspaceError(422,"LIGHTING_MASTER_INVALID","Escolha uma imagem deste projeto.")
    path,_=assets.preview(identifier)
    target=folder(assets,project)
    target.mkdir(parents=True,exist_ok=True)
    try:
        return light.save_profile(target,path,identifier,payload)
    except light.LightingError as exc:
        raise WorkspaceError(422,"LIGHTING_MASTER_INVALID",str(exc)) from exc


def snapshot(assets,project,recipe):
    profile=light.read_profile(folder(assets,project))
    if profile:
        verify(assets,project,recipe,profile)
        return {"sceneLighting":profile}
    return {}


def verify(assets,project,recipe,profile):
    if not profile:
        return
    if recipe.get("firstFrameAssetId"):
        ids=[recipe["firstFrameAssetId"],recipe["lastFrameAssetId"]]
        if recipe.get("guide"):
            ids.append(recipe["guide"]["assetId"])
    elif recipe.get("clipMode") in ("first","pair"):
        ids=recipe["referenceAssetIds"]
    elif recipe.get("clipMode")=="reference":
        # Identity sheets are not frames of this set. The chosen view must actually reach the model.
        ids = recipe.get("lightingAnchorAssetIds") or [profile["view"]["source"]]
        if not set(ids) <= set(recipe["referenceAssetIds"]):
            ids = []
    else:
        ids=[]
    paths=[]
    for identifier in ids:
        key=str(identifier)
        if assets.get(key)["projectId"]!=str(project):
            raise WorkspaceError(422,"LIGHTING_SOURCE_INVALID","Referência de outro projeto.")
        paths.append(assets.preview(key)[0])
    try:
        light.check_anchors(profile,paths)
    except light.LightingError as exc:
        raise WorkspaceError(422,"LIGHTING_ANCHOR_MISMATCH",str(exc)) from exc


def direction(prompt,selection):
    profile=selection.get("sceneLighting")
    return prompt+"\nLighting continuity: "+profile["direction"] if profile else prompt


def review(selection,path):
    profile=selection.get("sceneLighting")
    return {"sceneLightingReview":light.inspect_video(profile,Path(path))} if profile else {}
