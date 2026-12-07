from __future__ import annotations

import json
import secrets
import sqlite3
from collections.abc import Callable
from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid4, uuid5

from app.persistence.database import Database, utc_now
from app.persistence.workspace_queries import (
    audit,
    fingerprint,
    require_active,
    require_project,
)
from app.workspace.errors import WorkspaceError

from .contracts import (
    AUTOMATIC_BACKGROUND_PROFILE_ID,
    BACKGROUND_ENGINE_ID,
    LocalGeneration,
    TextVideoRequest,
    generation_payload,
)

TERMINAL = {"COMPLETED", "FAILED", "CANCELED", "INTERRUPTED"}
QUEUED = {"QUEUED", "WAITING_FOR_RESOURCES"}
ACTIVE = {"RUNNING", "VERIFYING"}


def require_camera_plan_source(conn: sqlite3.Connection, request: LocalGeneration) -> None:
    if not isinstance(request, TextVideoRequest) or not request.cameraPlanSource:
        return
    source = request.cameraPlanSource
    scene = conn.execute(
        """SELECT s.camera_plan_json FROM scenes s LEFT JOIN episodes e ON e.id=s.episode_id
           WHERE s.id=? AND s.project_id=? AND s.archived_at IS NULL AND e.archived_at IS NULL""",
        (str(source.sceneId), str(request.projectId)),
    ).fetchone()
    if scene is None:
        raise WorkspaceError(404, "SCENE_NOT_FOUND", "Escolha uma cena ativa deste projeto.")
    stored = scene["camera_plan_json"]
    if not stored or json.loads(stored) != source.plan.model_dump(mode="json"):
        raise WorkspaceError(409, "CAMERA_PLAN_CHANGED", "O plano de câmera mudou. Reabra a cena no Cinema.")


ERROR_MESSAGES = {
    "MODEL_REMOVED_BY_OWNER": "Modelo removido pelo proprietario. Escolha explicitamente outro motor disponivel.",
    "EXPANSION_TOO_LARGE": "A tela expandida ultrapassa 40 megapixels.",
    "MASK_NO_CHANGE": "O motor não produziu alteração visível na área selecionada.",
    "MASK_COLOR_DEPTH": "Use um original RGB de até oito bits por canal para editar por máscara.",
    "MASK_SOURCE_MISMATCH": "Escolha uma máscara salva para este original.",
    "COMFY_PROMPT_REJECTED": "O ComfyUI recusou o workflow do ARTIFEX.",
    "COMFY_EXECUTION_FAILED": "O ComfyUI registrou falha durante a geração.",
    "COMFY_SUBMISSION_UNCONFIRMED": "O estado da execução ficou incerto. O ARTIFEX preservou o pedido para consulta.",
    "COMFY_JOB_OWNERSHIP_UNVERIFIED": "O ARTIFEX não conseguiu confirmar a propriedade desse prompt.",
    "COMFY_OUTPUT_INVALID": "O arquivo entregue pelo ComfyUI não passou na validação do perfil.",
    "ASSET_REGISTER_FAILED": "O arquivo verificado não pôde ser registrado na biblioteca.",
    "CINEMA_QUALITY_REJECTED": "O Cinema reteve o take por divergências de referência, movimento, luz ou cor após as tentativas autorizadas.",
    "CINEMA_RETAKE_UNCHANGED": "O resultado corresponde ao arquivo original. O Cinema não registrou uma nova versão.",
    "CINEMA_RETAKE_SOURCE_AUDIO": "O take original tem áudio incorporado. Separe o áudio antes de refazer a imagem.",
    "CINEMA_INPUT_INVALID": "Confira se as referências são dois quadros alinhados da mesma cena de câmera fixa.",
    "CINEMA_CANDIDATE_INVALID": "O perfil automático de Cinema usa take mudo de até 124 quadros a 24 fps.",
    "BACKGROUND_AREA_UNVERIFIED": "Na área marcada, o Cinema não conseguiu confirmar o fundo nos quadros de referência.",
    "BACKGROUND_REPAIR_NO_CHANGE": "O Cinema não encontrou diferença de brilho corrigível na área marcada.",
    "BACKGROUND_SOURCE_INVALID": "A correção local exige um take de câmera fixa em 1088 × 608 e 24 fps, com até 124 quadros.",
    "BACKGROUND_COMPOSITION_FAILED": "A correção de fundo falhou na composição ou na verificação do vídeo original.",
    "BACKGROUND_FORMAT_UNSUPPORTED": "O compositor ainda não consegue preservar a geometria ou o timecode deste vídeo.",
    "BACKGROUND_TOOLS_UNAVAILABLE": "A correção automática precisa do OpenCV, FFmpeg e ffprobe locais.",
    "SONUS_SYNTHESIS_FAILED": "O Drama 3 não concluiu a leitura com o orçamento do pedido.",
    "SONUS_CONVERSION_FAILED": "O Seed-VC não concluiu a troca de voz e a checagem de sincronia.",
    "MUSIC_COMPOSITION_FAILED": "O Qwen ou a verificação textual não concluiu o plano musical.",
    "MUSIC_INTERRUPTED": "A produção musical foi interrompida antes da entrega.",
    "MUSIC_ACE_FAILED": "O ACE-Step não entregou um áudio válido.",
    "SONUS_ENGINE_RETIRED": "O motor deste pedido foi retirado do Sonus.",
    "VOICE_CONSENT_REQUIRED": "A referência deixou de ter autorização ativa para este pedido.",
    "VOICE_SOURCE_INVALID": "O vídeo ou a faixa de áudio do pedido ficou indisponível.",
    "SONUS_OUTPUT_INVALID": "A narração não contém áudio WAV válido para a biblioteca.",
    "SONUS_INTERRUPTED": "O worker foi reiniciado antes de registrar a narração. Envie um novo pedido para gerar novamente.",
}


class Jobs:
    def __init__(self, database: Database):
        self.database = database

    def submit(self, request: LocalGeneration, selection: dict) -> dict:
        with self.database.transaction(write=True) as conn:
            return self.submit_locked(conn, request, selection)

    @staticmethod
    def submit_locked(
        conn: sqlite3.Connection, request: LocalGeneration, selection: dict
    ) -> dict:
        payload = generation_payload(request)
        request_id, project_id = str(request.requestId), str(request.projectId)
        digest = fingerprint("generation", project_id, payload)
        existing = conn.execute(
            "SELECT * FROM jobs WHERE request_id=?", (request_id,)
        ).fetchone()
        if existing:
            if json.loads(existing["request_json"]).get("fingerprint") != digest:
                raise WorkspaceError(
                    409,
                    "REQUEST_ID_CONFLICT",
                    "O identificador já pertence a outro pedido.",
                )
            return job_view(existing)
        require_active(require_project(conn, project_id))
        require_camera_plan_source(conn, request)
        automatic = selection.get("profileId") == AUTOMATIC_BACKGROUND_PROFILE_ID
        if not automatic:
            count = conn.execute(
                """SELECT count(*) FROM jobs
                   WHERE status IN ('QUEUED','WAITING_FOR_RESOURCES','RUNNING','VERIFYING')
                   AND json_extract(request_json,'$.selection.profileId') IS NOT ?""",
                (AUTOMATIC_BACKGROUND_PROFILE_ID,),
            ).fetchone()[0]
            if count >= 12:
                raise WorkspaceError(
                    429,
                    "GENERATION_QUEUE_FULL",
                    "Aguarde outra geração da fila terminar.",
                )
        now = utc_now()
        identifier = str(uuid4())
        saved = {
            "request": payload,
            "fingerprint": digest,
            "selection": selection,
            "seed": payload["seed"] if payload.get("seed") is not None else secrets.randbits(48),
        }
        conn.execute(
            """INSERT INTO jobs (id, request_id, project_id, media_type, engine_id, status,
               request_json, stage, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'QUEUED', ?, 'QUEUED', ?, ?)""",
            (
                identifier,
                request_id,
                project_id,
                request.mediaType,
                selection["engineId"],
                json.dumps(saved),
                now,
                now,
            ),
        )
        _event(conn, identifier, "QUEUED", {"engineId": selection["engineId"]}, now)
        audit(
            conn,
            project_id,
            "generation.authorized",
            None,
            identifier,
            {
                "engineId": selection["engineId"],
                "scope": "automatic_background_repair"
                if automatic
                else "background_repair"
                if selection["engineId"] == BACKGROUND_ENGINE_ID
                else "one_local_image"
                if request.mediaType == "image"
                else "one_local_music"
                if request.intent == "music"
                else "one_local_narration"
                if request.mediaType == "audio"
                else "cinema_local",
                **(
                    {"automaticRetakes": request.automaticRetakes}
                    if request.mediaType == "video"
                    else {}
                ),
            },
            now,
        )
        return job_view(_require_job(conn, identifier))

    def get(self, identifier: str) -> dict:
        with self.database.transaction() as conn:
            return job_view(_require_job(conn, identifier))

    def for_request(self, identifier: str) -> dict | None:
        with self.database.transaction() as conn:
            row = conn.execute(
                "SELECT * FROM jobs WHERE request_id=?", (identifier,)
            ).fetchone()
            return job_view(row) if row else None

    def list(
        self, project_id: str, limit: int, media_type: str | None = None, intent: str | None = None
    ) -> list[dict]:
        with self.database.transaction() as conn:
            from app.persistence.projects import QUICK_COLLECTION
            if project_id != QUICK_COLLECTION:
                require_project(conn, project_id)
            rows = conn.execute(
                """SELECT * FROM jobs WHERE project_id=? AND (? IS NULL OR media_type=?)
                   AND (? IS NULL OR json_extract(request_json, '$.request.intent')=?)
                   ORDER BY created_at DESC, id DESC LIMIT ?""",
                (project_id, media_type, media_type, intent, intent, limit),
            )
            return [job_view(row) for row in rows]

    def background_for_clip(
        self, project_id: str, clip_id: str, asset_id: str
    ) -> dict | None:
        with self.database.transaction() as conn:
            require_project(conn, project_id)
            row = conn.execute(
                """SELECT * FROM jobs WHERE project_id=? AND engine_id=?
                   AND json_extract(request_json,'$.request.backgroundRepair.clipId')=?
                   AND json_extract(request_json,'$.request.candidateAssetId')=?
                   AND json_extract(request_json,'$.request.backgroundRepair.automatic') IS NOT 1
                   ORDER BY created_at DESC,id DESC LIMIT 1""",
                (project_id, BACKGROUND_ENGINE_ID, clip_id, asset_id),
            ).fetchone()
            return job_view(row) if row else None

    def cancel(self, identifier: str) -> dict:
        with self.database.transaction(write=True) as conn:
            job = _require_job(conn, identifier)
            automatic = (
                json.loads(job["request_json"])["selection"].get("profileId")
                == AUTOMATIC_BACKGROUND_PROFILE_ID
            )
            if (
                job["status"] in TERMINAL
                or (job["status"] == "VERIFYING" and not automatic)
                or job["cancel_requested"]
            ):
                return job_view(job)
            now = utc_now()
            if job["status"] in QUEUED:
                conn.execute(
                    "UPDATE jobs SET status='CANCELED', stage='CANCELED', cancel_requested=1, updated_at=?, finished_at=? WHERE id=?",
                    (now, now, identifier),
                )
                _event(conn, identifier, "CANCELED", {}, now)
            else:
                conn.execute(
                    "UPDATE jobs SET cancel_requested=1, updated_at=? WHERE id=?",
                    (now, identifier),
                )
                _event(conn, identifier, "CANCEL_REQUESTED", {}, now)
            return job_view(_require_job(conn, identifier))

    def next(
        self, media_type: str = "image", *, engine_id: str | None = None
    ) -> sqlite3.Row | None:
        with self.database.transaction() as conn:
            return conn.execute(
                """SELECT * FROM jobs WHERE status IN ('RUNNING','VERIFYING','QUEUED','WAITING_FOR_RESOURCES')
                AND media_type=? AND (? IS NULL OR engine_id=?)
                ORDER BY CASE WHEN status IN ('RUNNING','VERIFYING') THEN 0
                    WHEN status='QUEUED' AND json_extract(request_json,'$.selection.profileId') IS NOT ? THEN 1
                    WHEN status='QUEUED' THEN 2 ELSE 3 END,
                created_at, id LIMIT 1""",
                (media_type, engine_id, engine_id, AUTOMATIC_BACKGROUND_PROFILE_ID),
            ).fetchone()

    def raw(self, identifier: str) -> sqlite3.Row:
        with self.database.transaction() as conn:
            return _require_job(conn, identifier)

    def wait(self, identifier: str, reason: str) -> None:
        self.transition(identifier, QUEUED, "WAITING_FOR_RESOURCES", reason)

    def wait_for_memory(
        self, identifier: str, free: int, required: int, ram: int, ram_required: int
    ) -> None:
        mib = 1024**2
        memory = dict(
            vramFreeMiB=free // mib,
            vramRequiredMiB=required // mib,
            ramFreeMiB=ram // mib,
            ramRequiredMiB=ram_required // mib,
        )
        with self.database.transaction(write=True) as conn:
            row = _require_job(conn, identifier)
            if row["status"] not in QUEUED:
                return
            previous = json.loads(row["request_json"]).get("memory", {})
            if not previous or any(
                abs(value - previous.get(key, 0)) >= 64 for key, value in memory.items()
            ):
                conn.execute(
                    "UPDATE jobs SET request_json=json_set(request_json,'$.memory',json(?)) WHERE id=?",
                    (json.dumps(memory), identifier),
                )
            if row["stage"] != "INSUFFICIENT_RESOURCES":
                _transition(
                    conn,
                    row,
                    "WAITING_FOR_RESOURCES",
                    "INSUFFICIENT_RESOURCES",
                    utc_now(),
                )

    def dispatch(self, identifier: str, worker_id: str) -> bool:
        with self.database.transaction(write=True) as conn:
            job = _require_job(conn, identifier)
            if job["status"] not in QUEUED or job["cancel_requested"]:
                return False
            project = require_project(conn, job["project_id"])
            if project["archived_at"] is not None:
                _transition(conn, job, "CANCELED", "PROJECT_ARCHIVED", utc_now())
                return False
            now = utc_now()
            prompt_id = prompt_identity(job)
            # O prompt recebe a mesma identidade antes do I/O. Uma resposta perdida nunca dispara outro POST.
            conn.execute(
                "UPDATE jobs SET prompt_id=?, owner_json=?, started_at=? WHERE id=?",
                (
                    prompt_id,
                    json.dumps({"workerId": worker_id, "promptId": prompt_id}),
                    now,
                    identifier,
                ),
            )
            _transition(conn, job, "RUNNING", "SUBMITTING", now)
            return True

    def reject_cinema(self, identifier: str, review: dict, correction: str) -> None:
        with self.database.transaction(write=True) as conn:
            job = _require_job(conn, identifier)
            if job["status"] != "VERIFYING" or job["media_type"] != "video":
                return
            request = json.loads(job["request_json"])
            attempt = request.get("attempt", 0)
            retry = attempt < request["request"]["automaticRetakes"]
            rejection = {
                "attempt": attempt + 1,
                "review": review,
                "correctionPrompt": correction,
                "retryScheduled": retry,
            }
            request.setdefault("rejected", []).append(rejection)
            now = utc_now()
            _event(
                conn,
                identifier,
                "CINEMA_REJECTED",
                rejection,
                now,
            )
            if retry:
                request.pop("live", None)
                request.update(attempt=attempt + 1, correctionPrompt=correction)
                conn.execute(
                    "UPDATE jobs SET request_json=?, progress=0, prompt_id=NULL, owner_json=NULL WHERE id=?",
                    (json.dumps(request), identifier),
                )
                _transition(conn, job, "QUEUED", "CINEMA_RETAKE_QUEUED", now)
            else:
                conn.execute(
                    "UPDATE jobs SET request_json=? WHERE id=?",
                    (json.dumps(request), identifier),
                )
                _transition(
                    conn,
                    job,
                    "FAILED",
                    "CINEMA_QUALITY_REJECTED",
                    now,
                    error="CINEMA_QUALITY_REJECTED",
                )

    def transition(
        self,
        identifier: str,
        prior: set[str],
        status: str,
        stage: str,
        *,
        error: str | None = None,
    ) -> None:
        with self.database.transaction(write=True) as conn:
            row = _require_job(conn, identifier)
            if row["status"] in prior and (row["status"], row["stage"]) != (
                status,
                stage,
            ):
                _transition(conn, row, status, stage, utc_now(), error=error)

    def verify(self, identifier: str) -> bool:
        with self.database.transaction(write=True) as conn:
            job = _require_job(conn, identifier)
            if job["status"] == "VERIFYING":
                return True
            if job["status"] != "RUNNING":
                return False
            now = utc_now()
            if job["cancel_requested"]:
                _transition(conn, job, "CANCELED", "CANCELED", now)
                return False
            _transition(conn, job, "VERIFYING", "VERIFYING", now)
            return True

    def complete(
        self,
        identifier: str,
        receipt: dict,
        *,
        apply: Callable[[sqlite3.Connection, dict], dict] | None = None,
    ) -> None:
        with self.database.transaction(write=True) as conn:
            row = _require_job(conn, identifier)
            if row["status"] not in ACTIVE:
                return
            now = utc_now()
            if apply:
                if row["cancel_requested"]:
                    _transition(conn, row, "CANCELED", "CANCELED", now)
                    return
                receipt = {**receipt, "application": apply(conn, receipt)}
            self._finish(conn, row, receipt, now)

    def complete_registered(
        self, conn: sqlite3.Connection, identifier: str, receipt: dict
    ) -> bool:
        """Complete a verified job in the same transaction as its asset registration."""
        row = _require_job(conn, identifier)
        if row["status"] != "VERIFYING" or row["cancel_requested"]:
            return False
        require_active(require_project(conn, row["project_id"]))
        self._finish(conn, row, receipt, utc_now())
        return True

    @staticmethod
    def _finish(
        conn: sqlite3.Connection, row: sqlite3.Row, receipt: dict, now: str
    ) -> None:
        identifier = row["id"]
        conn.execute(
            "UPDATE jobs SET receipt_json=?, progress=1 WHERE id=?",
            (json.dumps(receipt), identifier),
        )
        _transition(conn, row, "COMPLETED", "COMPLETED", now)
        audit(
            conn,
            row["project_id"],
            "generation.completed",
            None,
            identifier,
            {"artifactId": receipt["artifactId"], "sha256": receipt["sha256"]},
            now,
        )

    def complete_analysis(self, identifier: str, stage: str, report: dict) -> None:
        with self.database.transaction(write=True) as conn:
            row = _require_job(conn, identifier)
            if row["status"] not in ACTIVE:
                return
            if row["cancel_requested"]:
                _transition(conn, row, "CANCELED", "CANCELED", utc_now())
                return
            payload = json.loads(row["request_json"])
            payload["backgroundAnalysis"] = report
            conn.execute(
                "UPDATE jobs SET request_json=?, progress=1 WHERE id=?",
                (json.dumps(payload), identifier),
            )
            _transition(conn, row, "COMPLETED", stage, utc_now())

    def update_live(self, identifier, prompt_id, steps, image):
        with self.database.transaction(write=True) as conn:
            row = _require_job(conn, identifier)
            if row["status"] != "RUNNING" or row["prompt_id"] != prompt_id:
                return
            payload = json.loads(row["request_json"])
            live = payload.setdefault("live", {})
            progress = row["progress"] or 0
            if steps:
                live.update(step=steps[0], total=steps[1])
                progress = max(progress, min(0.99, steps[0] / steps[1]))
            if image:
                live["preview"] = image
            conn.execute(
                "UPDATE jobs SET progress=?,request_json=? WHERE id=?",
                (progress, json.dumps(payload), identifier),
            )

    def background_progress(
        self, identifier: str, progress: float, worker_id: str, pid: int
    ) -> bool:
        with self.database.transaction(write=True) as conn:
            row = _require_job(conn, identifier)
            if row["status"] not in ACTIVE:
                return False
            now = utc_now()
            if row["cancel_requested"]:
                _transition(conn, row, "CANCELED", "CANCELED", now)
                return False
            conn.execute(
                "UPDATE jobs SET progress=MAX(COALESCE(progress,0),?),updated_at=? WHERE id=?",
                (progress, now, identifier),
            )
            self._heartbeat(conn, worker_id, pid, identifier, now)
            return True

    def heartbeat(self, worker_id: str, pid: int, job_id: str | None) -> None:
        with self.database.transaction(write=True) as conn:
            self._heartbeat(conn, worker_id, pid, job_id, utc_now())

    @staticmethod
    def _heartbeat(
        conn: sqlite3.Connection, worker_id: str, pid: int, job_id: str | None, now: str
    ) -> None:
        conn.execute(
            """INSERT INTO generation_worker VALUES (1,?,?,?,?) ON CONFLICT(singleton) DO UPDATE SET
            worker_id=excluded.worker_id, pid=excluded.pid, heartbeat=excluded.heartbeat, job_id=excluded.job_id""",
            (worker_id, pid, now, job_id),
        )

    def worker_ready(self) -> bool:
        with self.database.transaction() as conn:
            row = conn.execute(
                "SELECT heartbeat FROM generation_worker WHERE singleton=1"
            ).fetchone()
        return bool(
            row
            and (
                datetime.now(timezone.utc) - datetime.fromisoformat(row["heartbeat"])
            ).total_seconds()
            < 45
        )


def _require_job(conn: sqlite3.Connection, identifier: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM jobs WHERE id=? AND media_type IN ('image','video','audio')",
        (identifier,),
    ).fetchone()
    if row is None:
        raise WorkspaceError(404, "JOB_NOT_FOUND", "Geração não encontrada.")
    return row


def prompt_identity(row: sqlite3.Row) -> str:
    attempt = json.loads(row["request_json"]).get("attempt", 0)
    return (
        str(uuid5(NAMESPACE_URL, f"artifex:attempt:{row['id']}:{attempt}"))
        if attempt
        else row["id"]
    )


def _event(
    conn: sqlite3.Connection, identifier: str, name: str, details: dict, now: str
) -> None:
    conn.execute(
        "INSERT INTO job_events SELECT ?, COALESCE(max(seq),0)+1, ?, ?, ? FROM job_events WHERE job_id=?",
        (identifier, name, json.dumps(details), now, identifier),
    )


def _transition(
    conn: sqlite3.Connection,
    row: sqlite3.Row,
    status: str,
    stage: str,
    now: str,
    *,
    error: str | None = None,
) -> None:
    message = (
        {
            "code": error,
            "message": ERROR_MESSAGES.get(error, "Falha durante a geração."),
            "retryable": False,
        }
        if error
        else None
    )
    if status in {"COMPLETED", "FAILED", "CANCELED", "INTERRUPTED"}:
        conn.execute(
            "UPDATE jobs SET request_json=json_remove(request_json,'$.live') WHERE id=?",
            (row["id"],),
        )
    conn.execute(
        "UPDATE jobs SET status=?, stage=?, error_json=?, updated_at=?, finished_at=? WHERE id=?",
        (
            status,
            stage,
            json.dumps(message) if message else None,
            now,
            now if status in TERMINAL else None,
            row["id"],
        ),
    )
    _event(
        conn,
        row["id"],
        status,
        {"stage": stage, **({"error": error} if error else {})},
        now,
    )


def job_view(row: sqlite3.Row) -> dict:
    receipt = json.loads(row["receipt_json"]) if row["receipt_json"] else None
    request = json.loads(row["request_json"])
    selection = request.get("selection", {})
    repair = request["request"].get("backgroundRepair")
    return {
        "schemaVersion": "1.0",
        "jobId": row["id"],
        "requestId": row["request_id"],
        "projectId": row["project_id"],
        "mediaType": row["media_type"],
        "status": row["status"],
        "stage": row["stage"],
        "progress": row["progress"],
        **(
            {"memory": request["memory"]}
            if row["stage"] == "INSUFFICIENT_RESOURCES" and "memory" in request
            else {}
        ),
        **(
            {"live": request["live"]}
            if row["status"] in ACTIVE and "live" in request
            else {}
        ),
        "engineId": row["engine_id"],
        "selectionReason": selection.get("selectionReason"),
        "profileId": selection.get("profileId"),
        "createdAt": row["created_at"],
        "startedAt": row["started_at"],
        "finishedAt": row["finished_at"],
        "cancellationRequested": bool(row["cancel_requested"]),
        "artifactIds": [receipt["artifactId"]] if receipt else [],
        "receipt": receipt,
        **({"backgroundRepair": repair} if repair else {}),
        **(
            {"backgroundAnalysis": request["backgroundAnalysis"]}
            if "backgroundAnalysis" in request
            else {}
        ),
        **(
            {
                "attempt": request.get("attempt", 0) + 1,
                "maxAttempts": request["request"]["automaticRetakes"] + 1,
                "rejectedAttempts": request.get("rejected", []),
            }
            if row["media_type"] == "video"
            else {}
        ),
        "error": json.loads(row["error_json"]) if row["error_json"] else None,
        **({"title": request["request"]["title"], "intent": request["request"]["intent"]}
           if row["media_type"] == "audio" and "title" in request["request"] else {}),
    }
