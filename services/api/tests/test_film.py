import hashlib
from uuid import uuid4

from app.persistence.assets import Assets
from app.persistence.database import Database
from app.timeline.exports import Exports
from app.timeline.film_worker import FilmWorker

from .test_timeline import media as media, timeline_fixture
from .test_workspace import new_request, workspace as workspace


def test_film_pin_pause_resume_and_verify_checkpoint(workspace, media, monkeypatch):
    client, root = workspace
    pid, path, _, state = timeline_fixture(client, media, opening_frames=25)
    url = f"/v1/projects/{pid}/film"
    edit = client.patch(
        path,
        json=new_request(
            expectedRevision=2,
            operations=[
                dict(
                    op="trim",
                    clipId=state["clips"][0]["id"],
                    sourceInFrame=0,
                    sourceOutFrame=17,
                )
            ],
        ),
    )
    assert edit.status_code == 200, edit.text
    items = [
        dict(id=str(uuid4()), name=name, revision=r)
        for name, r in [("Primeira", 2), ("Segunda", 3)]
    ]
    save = new_request(expectedRevision=0, sequences=items)
    assert client.patch(url, json=save).json()["revision"] == 1
    assert client.patch(url, json=save).json()["revision"] == 1
    assert (
        client.patch(
            url, json=new_request(expectedRevision=0, sequences=items)
        ).status_code
        == 409
    )
    request = new_request(contentKind="animation", revision=1)
    job = client.post(url + "/exports", json=request).json()
    assert client.post(url + "/exports", json=request).json()["id"] == job["id"]
    # A subsequent assembly reorders the same named sequences. The queued job stays pinned.
    assert (
        client.patch(
            url, json=new_request(expectedRevision=1, sequences=items[::-1])
        ).json()["revision"]
        == 2
    )
    db = Database(root)
    worker = FilmWorker(Exports(db, Assets(db)))
    control = url + "/exports/" + job["id"]
    original = worker.part

    def pause_after_first(*args):
        result = original(*args)
        assert (
            client.post(control + "/pause", json=new_request()).json()["status"]
            == "PAUSING"
        )
        return result

    monkeypatch.setattr(worker, "part", pause_after_first)
    assert worker.tick()
    paused = client.get(url).json()["exports"][0]
    assert (paused["status"], paused["done"]) == ("PAUSED", 1), paused
    assert client.get(control + "/media").status_code == 409
    assert (
        client.post(control + "/resume", json=new_request()).json()["id"] == job["id"]
    )
    monkeypatch.setattr(worker, "part", original)
    assert worker.tick()
    final = client.get(url).json()["exports"][0]
    assert (final["status"], final["attempt"], final["reused"]) == (
        "COMPLETED",
        2,
        1,
    ), final
    assert [s["name"] for s in final["receipt"]["sequences"]] == ["Primeira", "Segunda"]
    assert (
        hashlib.sha256(client.get(final["media"]).content).hexdigest()
        == final["receipt"]["sha256"]
    )
    # Rebuild a corrupt cache entry while preserving the other verified sequence.
    parts = root / "projects" / pid / "films" / "parts"
    next(parts.glob("*.mov")).write_bytes(b"damaged")
    second = client.post(
        url + "/exports", json=new_request(revision=2, contentKind="animation")
    ).json()
    with db.transaction(write=True) as conn:
        conn.execute(
            "UPDATE film_exports SET status='RUNNING' WHERE id=?", (second["id"],)
        )
    worker.recover()
    assert worker.tick()
    other = client.get(url).json()["exports"][0]
    assert other["status"] == "COMPLETED" and other["reused"] == 1, other
    assert other["receipt"]["sequences"][0]["name"] == "Segunda"
