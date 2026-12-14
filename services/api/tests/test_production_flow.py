import hashlib
import json

from app.persistence.projects import QUICK_COLLECTION
from app.timeline.store import Timelines
from app.persistence.database import Database
from app.persistence.assets import Assets
from .test_timeline import media as media
from .test_workspace import change, create_project, new_request, upload, workspace as workspace


def test_gallery_copy_is_repeatable_scoped_and_preserves_origin(workspace, media):
    client, root = workspace
    project = create_project(client)["id"]
    original = upload(client, QUICK_COLLECTION, *media[0]).json()
    url = "/v1/assets/" + original["id"] + "/copy-to-project"
    payload = new_request(projectId=project)
    response = client.post(url, json=payload)
    assert response.status_code == 201, response.text
    copy = response.json()
    assert copy["sha256"] == original["sha256"] and copy["id"] != original["id"]
    assert client.post(url, json=payload).json()["id"] == copy["id"]
    assert client.post(url, json=new_request(projectId=project)).json()["id"] == copy["id"]
    assert client.post(url, json=new_request(projectId=QUICK_COLLECTION)).status_code == 422
    assert client.post("/v1/assets/" + copy["id"] + "/copy-to-project", json=new_request(projectId=project)).status_code == 422
    assert client.post(url, json={**payload, "path": "../ignored"}).status_code == 422
    assert client.get(original["previewUrl"]).content == client.get(copy["previewUrl"]).content
    with Database(root).transaction() as conn:
        origin = json.loads(conn.execute("SELECT origin_json FROM assets WHERE id=?", (copy["id"],)).fetchone()[0])
    assert origin["sourceAssetId"] == original["id"] and origin["sourceSha256"] == original["sha256"]


def test_last_decoded_frame_of_imported_video(workspace, media):
    client, root = workspace
    project = create_project(client)["id"]
    video = upload(client, project, *media[1]).json()
    url = f"/v1/assets/{video['id']}/frames"
    for invalid in ("71", "end", True, 1.5, 10_000_001):
        assert client.post(url, json=new_request(frame=invalid)).status_code == 422
    payload = new_request(frame="last")
    result = client.post(url, json=payload)
    assert result.status_code == 201, result.text
    anchor = result.json()
    assert anchor["kind"] == "image" and anchor["projectId"] == project
    assert client.post(url, json=payload).json()["id"] == anchor["id"]
    with Database(root).transaction() as conn:
        origin = json.loads(conn.execute("SELECT origin_json FROM assets WHERE id=?", (anchor["id"],)).fetchone()[0])
    assert origin["frame"] == 71
    assert origin["sourceSha256"] == video["sha256"]
    assert hashlib.sha256(client.get(video["previewUrl"]).content).hexdigest() == video["sha256"]
    image_url = f"/v1/assets/{anchor['id']}/frames"
    assert client.post(image_url, json=new_request(frame="last")).status_code == 422


def test_frame_version_review_and_reopen(workspace, media):
    client, root = workspace
    project = create_project(client)["id"]
    url = "/v1/projects/" + project
    scene = change(client, "POST", url + "/scenes", 1, title="Oficina")["entityId"]
    take = change(client, "POST", f"{url}/scenes/{scene}/takes", 2, title="Plano")["entityId"]
    video = upload(client, project, *media[1]).json()
    frames = "/v1/assets/" + video["id"] + "/frames"
    payload = new_request(frame=71)
    last = client.post(frames, json=payload)
    assert last.status_code == 201, last.text
    anchor = last.json()
    assert client.post(frames, json=payload).json()["id"] == anchor["id"]
    assert client.post(frames, json=new_request(frame=72)).status_code == 422
    assert client.post(frames, json=new_request(frame=-1)).status_code == 422
    assert client.post(frames, json=new_request(frame=0)).json()["sha256"] != anchor["sha256"]
    with Database(root).transaction() as conn:
        origin = json.loads(conn.execute("SELECT origin_json FROM assets WHERE id=?", (anchor["id"],)).fetchone()[0])
    assert (origin["sourceAssetId"], origin["frame"]) == (video["id"], 71)
    assert hashlib.sha256(client.get(anchor["previewUrl"]).content).hexdigest() == anchor["sha256"]
    versions = url + "/cinema/takes/" + take + "/versions"
    version = client.post(versions, json=new_request(assetId=video["id"])).json()
    timeline = client.post(url + "/timeline", json=new_request(width=320,height=180)).json()
    op = {"op":"add", "assetId":video["id"], "takeVersionId":version["id"], "startFrame":0, "sourceOutFrame":72,
          "trackId": next(t["id"] for t in timeline["tracks"] if t["kind"]=="video")}
    patch = new_request(expectedRevision=timeline["revision"], operations=[op])
    assert client.patch(url + "/timeline", json=patch).status_code == 409
    assert client.post(versions + "/" + version["id"] + "/review", json=new_request(
        sha256=video["sha256"], status="APPROVED", note="Aceite técnico em base isolada")).is_success
    assert client.patch(url + "/timeline", json=patch).is_success
    db = Database(root)
    assert Assets(db).get(anchor["id"])["projectId"] == project
    assert Timelines(db).get(project, None)["timeline"]["clips"][0]["takeVersionId"] == version["id"]

