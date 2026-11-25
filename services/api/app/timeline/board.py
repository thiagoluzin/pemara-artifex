from __future__ import annotations

import json
import sqlite3
from fractions import Fraction
from uuid import uuid4

from app.persistence.assets import Assets, asset_view
from app.persistence.database import Database, utc_now
from app.persistence.workspace_queries import (
    fingerprint,
    replay,
    require_active,
    require_project,
    revise_project,
    save_receipt,
)
from app.workspace.errors import WorkspaceError

from .contracts import CreateTakeVersion, PutCharacter, ReviewTakeVersion, TakeMarker
from .media import probe, verified_source
from .store import insert_take_version, project_asset


def require_take(
    conn: sqlite3.Connection, project_id: str, take_id: str, *, active: bool = False
) -> sqlite3.Row:
    row = conn.execute(
        """SELECT t.*,s.archived_at AS scene_archived,e.archived_at AS episode_archived
           FROM takes t JOIN scenes s ON s.id=t.scene_id
           LEFT JOIN episodes e ON e.id=s.episode_id WHERE t.id=? AND s.project_id=?""",
        (take_id, project_id),
    ).fetchone()
    if not row:
        raise WorkspaceError(
            404, "TAKE_NOT_FOUND", "Take não encontrado neste projeto."
        )
    if active and (
        row["archived_at"] or row["scene_archived"] or row["episode_archived"]
    ):
        raise WorkspaceError(
            409, "ITEM_ARCHIVED", "Restaure o take e sua cena antes de alterar versões."
        )
    return row


def _version(conn: sqlite3.Connection, take_id: str, version_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM take_versions WHERE id=? AND take_id=?", (version_id, take_id)
    ).fetchone()
    if not row:
        raise WorkspaceError(
            404, "TAKE_VERSION_NOT_FOUND", "Versão não encontrada neste take."
        )
    return row


def _version_view(conn: sqlite3.Connection, project_id: str, row: sqlite3.Row) -> dict:
    data = json.loads(row["parameters_json"])
    return {
        "id": row["id"],
        "takeId": row["take_id"],
        "parentVersionId": row["parent_version_id"],
        "asset": asset_view(project_asset(conn, project_id, row["asset_id"]))
        if row["asset_id"]
        else None,
        "parameters": data,
        "status": row["human_review_status"],
        "reviewNote": row["review_note"],
        "createdAt": row["created_at"],
        "markers": [
            {
                "id": item["id"],
                "frame": item["frame"],
                "note": item["note"],
                "createdAt": item["created_at"],
            }
            for item in conn.execute(
                "SELECT * FROM take_markers WHERE version_id=? ORDER BY frame,id",
                (row["id"],),
            )
        ],
    }


def _scene(conn, project_id, scene_id):
    scene = conn.execute(
        """SELECT s.*, e.archived_at AS episode_archived FROM scenes s LEFT JOIN episodes e ON s.episode_id=e.id
           WHERE s.id=? AND s.project_id=?""", (scene_id, project_id)
    ).fetchone()
    if not scene or scene["archived_at"] or scene["episode_archived"]:
        raise WorkspaceError(404, "SCENE_NOT_FOUND", "Escolha uma cena ativa deste projeto.")
    return scene


def _character(row: sqlite3.Row) -> dict:
    contract = json.loads(row["contract_json"])
    return {
        "id": row["id"],
        "name": row["name"],
        "appearance": contract.get("appearance", ""),
        "sceneLooks": contract.get("sceneLooks", {}),
        "referenceAssetIds": json.loads(row["references_json"]),
        "revision": row["revision"],
    }


class CinemaBoard:
    def __init__(self, database: Database, assets: Assets):
        self.database = database
        self.assets = assets

    def scene_brief(self, project_id, scene_id, character_id):
        with self.database.transaction() as conn:
            require_active(require_project(conn, project_id))
            scene = _scene(conn, project_id, scene_id)
            row = conn.execute("SELECT * FROM characters WHERE id=? AND project_id=?", (character_id, project_id)).fetchone()
            if not row:
                raise WorkspaceError(404, "CHARACTER_NOT_FOUND", "Personagem não encontrado.")
            character = _character(row)
            look = character["sceneLooks"].get(scene_id)
            if look is None:
                raise WorkspaceError(404, "LOOK_NOT_FOUND", "Salve a ficha desta cena primeiro.")
            for identifier in look["referenceAssetIds"]:
                project_asset(conn, project_id, identifier)
            return {"name": character["name"], "appearance": character["appearance"], "scene": scene["title"],
                    "direction": scene["direction"], **look}

    def get(self, project_id: str) -> dict:
        with self.database.transaction() as conn:
            require_project(conn, project_id)
            return self.snapshot(conn, project_id)

    @staticmethod
    def snapshot(conn: sqlite3.Connection, project_id: str) -> dict:
        return {
            "characters": [
                _character(row)
                for row in conn.execute(
                    "SELECT * FROM characters WHERE project_id=? ORDER BY name,id",
                    (project_id,),
                )
            ],
            "versions": [
                _version_view(conn, project_id, row)
                for row in conn.execute(
                    """SELECT v.* FROM take_versions v JOIN takes t ON t.id=v.take_id
                       JOIN scenes s ON s.id=t.scene_id WHERE s.project_id=?
                       ORDER BY v.created_at DESC,v.id""",
                    (project_id,),
                )
            ],
        }

    def character(
        self, project_id: str, payload: PutCharacter, identifier: str | None = None
    ) -> dict:
        key = str(payload.requestId)
        digest = fingerprint(
            "cinema.character",
            identifier or project_id,
            payload.model_dump(mode="json", exclude={"sceneLook"} if payload.sceneLook is None else set()),
        )
        with self.database.transaction(write=True) as conn:
            if saved := replay(conn, key, digest):
                return saved
            project = require_project(conn, project_id)
            require_active(project)
            references = [str(value) for value in payload.referenceAssetIds]
            look = payload.sceneLook
            if look:
                _scene(conn, project_id, str(look.sceneId))
            for reference in references + ([str(a) for a in look.referenceAssetIds] if look else []):
                if project_asset(conn, project_id, reference)["kind"] != "image":
                    raise WorkspaceError(
                        422,
                        "CHARACTER_REFERENCE_INVALID",
                        "Use imagens do projeto como referências.",
                    )
            contract_data = {}
            now = utc_now()
            if identifier:
                current = conn.execute(
                    "SELECT * FROM characters WHERE id=? AND project_id=?",
                    (identifier, project_id),
                ).fetchone()
                if not current:
                    raise WorkspaceError(
                        404, "CHARACTER_NOT_FOUND", "Personagem não encontrado."
                    )
                if current["revision"] != payload.expectedRevision:
                    raise WorkspaceError(
                        409,
                        "CHARACTER_REVISION_CONFLICT",
                        "O personagem mudou. Recarregue os dados.",
                    )
                contract_data = json.loads(current["contract_json"])
            contract_data["appearance"] = payload.appearance
            if look:
                contract_data.setdefault("sceneLooks", {})[str(look.sceneId)] = look.model_dump(mode="json", exclude={"sceneId"})
            contract = json.dumps(contract_data, ensure_ascii=False)
            if identifier:
                conn.execute(
                    """UPDATE characters SET name=?,contract_json=?,references_json=?,revision=revision+1
                       WHERE id=?""",
                    (payload.name, contract, json.dumps(references), identifier),
                )
            else:
                identifier = str(uuid4())
                conn.execute(
                    """INSERT INTO characters(id,project_id,name,contract_json,references_json,created_at)
                       VALUES (?,?,?,?,?,?)""",
                    (
                        identifier,
                        project_id,
                        payload.name,
                        contract,
                        json.dumps(references),
                        now,
                    ),
                )
            result = _character(
                conn.execute(
                    "SELECT * FROM characters WHERE id=?", (identifier,)
                ).fetchone()
            )
            revise_project(
                conn,
                project,
                "cinema.character_saved",
                identifier,
                {"after": result},
                now,
            )
            return save_receipt(conn, key, digest, result, now)

    def add_version(
        self, project_id: str, take_id: str, payload: CreateTakeVersion
    ) -> dict:
        key = str(payload.requestId)
        digest = fingerprint("cinema.version", take_id, payload.model_dump(mode="json"))
        with self.database.transaction(write=True) as conn:
            if saved := replay(conn, key, digest):
                return saved
            project = require_project(conn, project_id)
            require_active(project)
            take = require_take(conn, project_id, take_id, active=True)
            asset = project_asset(conn, project_id, str(payload.assetId))
            if asset["kind"] != "video":
                raise WorkspaceError(
                    422,
                    "TAKE_MEDIA_INVALID",
                    "Uma versão de take precisa de um vídeo do projeto.",
                )
            origin = json.loads(asset["origin_json"])
            job_id = str(payload.jobId) if payload.jobId else origin.get("jobId")
            receipt = None
            request = {}
            if job_id:
                job = conn.execute(
                    """SELECT receipt_json,request_json FROM jobs WHERE id=? AND project_id=?
                       AND media_type='video' AND status='COMPLETED'""",
                    (job_id, project_id),
                ).fetchone()
                receipt = (
                    json.loads(job["receipt_json"])
                    if job and job["receipt_json"]
                    else {}
                )
                if (
                    receipt.get("artifactId") != asset["id"]
                    or receipt.get("sha256") != asset["sha256"]
                ):
                    raise WorkspaceError(
                        409,
                        "TAKE_RECEIPT_MISMATCH",
                        "O recibo não corresponde ao vídeo selecionado.",
                    )
                request = json.loads(job["request_json"]).get("request", {})
                receipt.pop("localRelativePath", None)
            parent = str(payload.parentVersionId) if payload.parentVersionId else None
            if parent:
                _version(conn, take_id, parent)
            else:
                latest = conn.execute(
                    "SELECT id FROM take_versions WHERE take_id=? ORDER BY created_at DESC,id DESC LIMIT 1",
                    (take_id,),
                ).fetchone()
                parent = latest["id"] if latest else None
            now = utc_now()
            data = {
                "sha256": asset["sha256"],
                "model": (receipt or {}).get("engineId"),
                "seed": (receipt or {}).get("seed"),
                "style": payload.style or take["style_profile_id"],
                "referenceAssetIds": (receipt or {}).get("sourceAssetIds", []),
                "loras": (receipt or {}).get("loraVersions", []),
                "prompt": request.get("prompt"),
                "receipt": receipt
                or {
                    "kind": "import",
                    "sha256": asset["sha256"],
                    "assetId": asset["id"],
                },
            }
            identifier = insert_take_version(
                conn, take_id, parent, asset["id"], data, now
            )
            result = _version_view(
                conn, project_id, _version(conn, take_id, identifier)
            )
            revise_project(
                conn,
                project,
                "cinema.version_added",
                identifier,
                {"takeId": take_id, "sha256": asset["sha256"]},
                now,
            )
            return save_receipt(conn, key, digest, result, now)

    def review(
        self,
        project_id: str,
        take_id: str,
        version_id: str,
        payload: ReviewTakeVersion | TakeMarker,
    ) -> dict:
        action = (
            "cinema.frame_marked"
            if isinstance(payload, TakeMarker)
            else "cinema.version_reviewed"
        )
        key = str(payload.requestId)
        digest = fingerprint(action, version_id, payload.model_dump(mode="json"))
        with self.database.transaction() as conn:
            if saved := replay(conn, key, digest):
                return saved
            require_take(conn, project_id, take_id, active=True)
            version = _version(conn, take_id, version_id)
            asset = project_asset(conn, project_id, version["asset_id"])
        if asset["sha256"] != payload.sha256:
            raise WorkspaceError(
                409,
                "TAKE_DIGEST_MISMATCH",
                "A revisão precisa do SHA-256 exato desta versão.",
            )
        source = verified_source(self.assets, asset)
        frame_count = None
        if isinstance(payload, TakeMarker):
            video = next(
                (v for v in probe(source)["streams"] if v["codec_type"] == "video"), {}
            )
            try:
                frame_count = int(video["nb_frames"])
            except (KeyError, ValueError):
                frame_count = int(
                    float(Fraction(video.get("avg_frame_rate", "0/1")))
                    * float(video.get("duration", 0))
                )
            if payload.frame >= frame_count:
                raise WorkspaceError(
                    422, "TAKE_FRAME_INVALID", "O quadro indicado está fora do vídeo."
                )

        with self.database.transaction(write=True) as conn:
            if saved := replay(conn, key, digest):
                return saved
            project = require_project(conn, project_id)
            require_active(project)
            require_take(conn, project_id, take_id, active=True)
            before = _version(conn, take_id, version_id)
            now = utc_now()
            if isinstance(payload, TakeMarker):
                changes = {
                    "frame": payload.frame,
                    "note": payload.note,
                    "sha256": payload.sha256,
                }
                conn.execute(
                    "INSERT INTO take_markers VALUES (?,?,?,?,?)",
                    (key, version_id, payload.frame, payload.note, now),
                )
            else:
                changes = {
                    "before": before["human_review_status"],
                    "after": payload.status,
                    "note": payload.note,
                    "sha256": payload.sha256,
                }
                conn.execute(
                    "UPDATE take_versions SET human_review_status=?,review_note=? WHERE id=?",
                    (payload.status, payload.note, version_id),
                )
            revise_project(conn, project, action, version_id, changes, now)
            result = _version_view(
                conn, project_id, _version(conn, take_id, version_id)
            )
            return save_receipt(conn, key, digest, result, now)
