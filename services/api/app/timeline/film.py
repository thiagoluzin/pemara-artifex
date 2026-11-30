"""Versioned film assembly. Each sequence pins an immutable editor revision."""

import json
from typing import Annotated

from pydantic import Field, StringConstraints, TypeAdapter, UUID4, ValidationError

from app.persistence.database import utc_now
from app.persistence.workspace_queries import (
    fingerprint,
    replay,
    require_active,
    require_project,
    revise_project,
    save_receipt,
)
from app.workspace.errors import WorkspaceError

from .contracts import (
    MAX_CLIPS,
    MAX_FRAMES,
    Command,
    ExportTimeline,
    Revision,
    StrictModel,
)
from .exports import Exports
from .store import keep_revision, read_revision, require_timeline


class Sequence(StrictModel):
    id: UUID4
    name: Annotated[str, StringConstraints(min_length=1, max_length=100)]
    revision: Revision


class EditFilm(Command):
    expectedRevision: Annotated[int, Field(strict=True, ge=0)]
    sequences: Annotated[list[Sequence], Field(max_length=180)]


class StoredSequence(Sequence):
    clips: Annotated[int, Field(strict=True, ge=1, le=MAX_CLIPS)]
    frames: Annotated[int, Field(strict=True, ge=1, le=MAX_FRAMES)]


STORED_SEQUENCES = TypeAdapter(Annotated[list[StoredSequence], Field(max_length=180)])


def plan(conn, project_id, revision=None):
    if revision is None:
        row = conn.execute(
            "SELECT * FROM film_plans WHERE project_id=? ORDER BY revision DESC LIMIT 1",
            (project_id,),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM film_plans WHERE project_id=? AND revision=?",
            (project_id, revision),
        ).fetchone()
        if not row:
            raise WorkspaceError(
                404, "FILM_REVISION_MISSING", "Revisão do filme não encontrada."
            )
    try:
        sequences = STORED_SEQUENCES.validate_json(row["sequences_json"]) if row else []
    except ValidationError as exc:
        raise WorkspaceError(
            422,
            "FILM_PLAN_INVALID",
            "A montagem do filme contém uma sequência inválida.",
        ) from exc
    return {
        "projectId": project_id,
        "revision": row["revision"] if row else 0,
        "sequences": [item.model_dump(mode="json") for item in sequences],
    }


def export_row(conn, project_id, identifier):
    row = conn.execute(
        "SELECT * FROM film_exports WHERE id=? AND project_id=?",
        (identifier, project_id),
    ).fetchone()
    if not row:
        raise WorkspaceError(
            404, "FILM_EXPORT_MISSING", "Exportação do filme não encontrada."
        )
    return row


def export_view(row):
    receipt = json.loads(row["receipt_json"]) if row["receipt_json"] else None
    return {
        "id": row["id"],
        "revision": row["revision"],
        "status": row["status"],
        "done": row["done"],
        "reused": row["reused"],
        "attempt": row["attempt"],
        "error": row["error_code"],
        "receipt": receipt,
        "media": f"/v1/projects/{row['project_id']}/film/exports/{row['id']}/media"
        if receipt
        else None,
    }


class Films:
    def __init__(self, exports: Exports):
        self.exports = exports
        self.database = exports.database

    def get(self, project_id):
        with self.database.transaction() as conn:
            require_project(conn, project_id)
            jobs = conn.execute(
                "SELECT * FROM film_exports WHERE project_id=? ORDER BY created_at DESC LIMIT 40",
                (project_id,),
            )
            return {
                **plan(conn, project_id),
                "exports": [export_view(row) for row in jobs],
            }

    def edit(self, project_id, payload: EditFilm):
        digest = fingerprint("film.edit", project_id, payload.model_dump(mode="json"))
        with self.database.transaction(write=True) as conn:
            request_id = str(payload.requestId)
            if saved := replay(conn, request_id, digest):
                return saved
            project = require_project(conn, project_id)
            require_active(project)
            current = plan(conn, project_id)
            if current["revision"] != payload.expectedRevision:
                raise WorkspaceError(
                    409,
                    "FILM_REVISION_CONFLICT",
                    "O filme mudou. Recarregue a ordem das sequências.",
                )
            if len({s.id for s in payload.sequences}) != len(payload.sequences):
                raise WorkspaceError(
                    422,
                    "FILM_DUPLICATE_SEQUENCE",
                    "A sequência aparece duas vezes com o mesmo identificador.",
                )
            timeline = require_timeline(conn, project_id)
            entries = []
            now = utc_now()
            for item in payload.sequences:
                state = read_revision(conn, timeline, item.revision)
                video = {t["id"] for t in state["tracks"] if t["kind"] == "video"}
                if not any(c["trackId"] in video for c in state["clips"]):
                    raise WorkspaceError(
                        422,
                        "FILM_SEQUENCE_EMPTY",
                        "Cada sequência precisa de imagem ou vídeo.",
                    )
                keep_revision(conn, state, "manual", now)
                entries.append(
                    {
                        **item.model_dump(mode="json"),
                        "frames": state["durationFrames"],
                        "clips": len(state["clips"]),
                    }
                )
            revision = current["revision"] + 1
            conn.execute(
                "INSERT INTO film_plans VALUES (?,?,?)",
                (project_id, revision, json.dumps(entries)),
            )
            revise_project(
                conn,
                project,
                "film.revised",
                timeline["id"],
                {"revision": revision},
                now,
            )
            return save_receipt(conn, request_id, digest, plan(conn, project_id), now)

    def queue(self, project_id, payload: ExportTimeline):
        identifier = str(payload.requestId)
        with self.database.transaction(write=True) as conn:
            require_active(require_project(conn, project_id))
            if existing := conn.execute(
                "SELECT * FROM film_exports WHERE id=?", (identifier,)
            ).fetchone():
                if (
                    existing["project_id"],
                    existing["revision"],
                    existing["content_kind"],
                ) != (project_id, payload.revision, payload.contentKind):
                    raise WorkspaceError(
                        409,
                        "REQUEST_ID_CONFLICT",
                        "O pedido já identifica outra exportação.",
                    )
                return export_view(existing)
            if not plan(conn, project_id, payload.revision)["sequences"]:
                raise WorkspaceError(
                    422, "FILM_EMPTY", "Adicione uma sequência ao filme."
                )
            if (
                conn.execute(
                    "SELECT COUNT(*) FROM film_exports WHERE status IN ('QUEUED','RUNNING','PAUSING')"
                ).fetchone()[0]
                >= 8
            ):
                raise WorkspaceError(
                    429, "EXPORT_QUEUE_FULL", "Aguarde uma exportação da fila."
                )
            conn.execute(
                """INSERT INTO film_exports(id,project_id,revision,content_kind,status,created_at)
                            VALUES (?,?,?,?,'QUEUED',?)""",
                (
                    identifier,
                    project_id,
                    payload.revision,
                    payload.contentKind,
                    utc_now(),
                ),
            )
            return export_view(export_row(conn, project_id, identifier))

    def control(self, project_id, identifier, action, command):
        digest = fingerprint(f"film.{action}", project_id, {"id": identifier})
        with self.database.transaction(write=True) as conn:
            request_id = str(command.requestId)
            if saved := replay(conn, request_id, digest):
                return saved
            require_active(require_project(conn, project_id))
            row = export_row(conn, project_id, identifier)
            transitions = {
                "pause": {"RUNNING": "PAUSING", "QUEUED": "PAUSED"},
                "resume": {"PAUSED": "QUEUED", "FAILED": "QUEUED"},
            }
            new = transitions[action].get(row["status"])
            if new:
                conn.execute(
                    "UPDATE film_exports SET status=?, error_code=NULL WHERE id=?",
                    (new, identifier),
                )
            return save_receipt(
                conn,
                request_id,
                digest,
                export_view(export_row(conn, project_id, identifier)),
                utc_now(),
            )

    def path(self, project_id, identifier):
        with self.database.transaction() as conn:
            require_active(require_project(conn, project_id))
            if export_row(conn, project_id, identifier)["status"] != "COMPLETED":
                raise WorkspaceError(
                    409, "FILM_NOT_READY", "O filme ainda não terminou."
                )
        path = self.database.files.path(f"projects/{project_id}/films/{identifier}.mp4")
        if not path.is_file():
            raise WorkspaceError(404, "FILM_FILE_MISSING", "Arquivo do filme ausente.")
        return path
