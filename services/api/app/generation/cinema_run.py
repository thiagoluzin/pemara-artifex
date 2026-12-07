"""Worker adapter from a durable Cinema job to compositing and take verification."""

from collections.abc import Callable
from dataclasses import asdict
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import NAMESPACE_URL, uuid5
import json
import os
import shutil

from app.persistence.assets import Assets
from app.persistence.database import Database, utc_now
from app.timeline.media import verified_source
from app.timeline.store import apply_automatic_background, project_asset
from app.workspace.errors import WorkspaceError
from app.workspace.files import DataFiles
from app.workspace.media import MP4
from services.worker.cinema_continuity import _probe, compose_locked_take, file_sha256
from services.worker.cinema_review import (
    ColorProbe,
    RetakeRequest,
    ReviewPolicy,
    finish_h3_take,
    inspect_fixed_take,
    request_retake,
)

from . import cinema_profile as profile
from .cinema_inputs import prepare_background_repair, prepare_shot, resolve_assets
from .comfy import ComfyClient, Runtime
from . import lighting_project
from .contracts import BACKGROUND_ENGINE_ID, AutomaticBackgroundRequest, CinemaRequest
from .jobs import Jobs, prompt_identity
from .registry import graph_hash


def initial_candidate(row) -> bool:
    detail = json.loads(row["request_json"])
    request = detail["request"]
    return bool(
        not detail.get("attempt")
        and request.get("candidateAssetId")
        and not request.get("retakeRequested")
    )


def automatic_background(row) -> bool:
    scope = json.loads(row["request_json"])["request"].get("backgroundRepair")
    return bool(scope and scope.get("automatic"))


def guided(row) -> bool:
    return (
        json.loads(row["request_json"])["selection"]["profileId"]
        == profile.GUIDED_PROFILE_ID
    )


def _recipe(row) -> tuple[CinemaRequest, dict]:
    detail = json.loads(row["request_json"])
    return CinemaRequest.model_validate(detail["request"]), detail


def graph(row) -> dict:
    request, detail = _recipe(row)
    return profile.workflow(
        lighting_project.direction(request.prompt, detail["selection"]),
        detail.get("correctionPrompt", ""),
        detail["seed"] + detail.get("attempt", 0),
        row["id"],
        prompt_identity(row),
        preserve_holds=request.pacing == "preserve_holds",
        guide_frame=request.guide.frame if request.guide else None,
    )


class CinemaRun:
    def __init__(
        self,
        database: Database,
        client: ComfyClient | None,
        *,
        encoder: str = "h264_nvenc",
    ):
        self.database = database
        self.client = client
        self.encoder = encoder
        self.assets = Assets(database)
        self.jobs = Jobs(database)

    def prepare(self, row) -> None:
        if self.client is None:
            raise ValueError("O runtime local de geração de vídeo está indisponível.")
        request, detail = _recipe(row)
        inputs = resolve_assets(self.assets, request)
        lighting_project.verify(self.assets, request.projectId, request.model_dump(mode="json"), detail["selection"].get("sceneLighting"))
        with TemporaryDirectory(
            prefix="artifex-cinema-prep-", dir=self.database.files.root
        ) as work:
            plan = prepare_shot(inputs, Path(work))
            files = DataFiles(self.client.root)
            folder = files.path(f"input/artifex/{row['id']}")
            folder.mkdir(parents=True, exist_ok=True)
            for prepared in filter(None, (plan.first, plan.last, plan.guide)):
                destination = files.path(f"input/artifex/{row['id']}/{prepared.name}")
                if destination.exists():
                    if file_sha256(destination) != file_sha256(prepared):
                        raise ValueError(
                            "A referência existente no runtime diverge do plano."
                        )
                    continue
                staging = files.path(
                    f"input/artifex/{row['id']}/.{prepared.name}.staging"
                )
                with staging.open("wb") as target, prepared.open("rb") as source:
                    shutil.copyfileobj(source, target)
                os.replace(staging, destination)

    def finish(self, row, runtime: Runtime | None, history: dict | None) -> None:
        identifier = row["id"]
        request, detail = _recipe(row)
        inputs = resolve_assets(self.assets, request)
        lighting_project.verify(self.assets, request.projectId, request.model_dump(mode="json"), detail["selection"].get("sceneLighting"))
        candidate = inputs.candidate if initial_candidate(row) else None
        with TemporaryDirectory(
            prefix="artifex-cinema-", dir=self.database.files.root
        ) as work:
            folder = Path(work)
            if request.backgroundRepair and candidate:
                self._repair_background(row, request, inputs, folder, detail)
                return
            plan = prepare_shot(inputs, folder)
            policy = ReviewPolicy(
                plan.motion_box,
                tuple(ColorProbe(name, box) for name, box in plan.background),
                preserve_holds=request.pacing == "preserve_holds",
                verify_opening=request.guide is not None and candidate is None,
            )
            destination = folder / "verified.mp4"
            protection = None
            if candidate is None:
                if self.client is None or runtime is None or history is None:
                    raise ValueError("O take gerado precisa do recibo do runtime.")
                candidate = folder / "h3.mp4"
                candidate.write_bytes(self.client.video(row["prompt_id"], history))
                clock, audio = _probe(candidate, "ffprobe", 60)
                if (clock.width, clock.height, clock.fps, clock.frames) != (
                    profile.SIZE,
                    profile.SIZE,
                    profile.FPS,
                    profile.FRAMES,
                ) or audio:
                    raise ValueError(
                        "A mídia H3 diverge da geometria, cadência ou áudio do perfil."
                    )
                finished = finish_h3_take(
                    candidate,
                    plan.plate,
                    plan.mask,
                    destination,
                    policy,
                    content_kind=request.contentKind,
                    region=plan.region,
                    background_guard=plan.background_guard,
                    encoder=self.encoder,
                )
                attempt = finished.attempts[0]
                protection = attempt.background_protection
                if finished.status != "review_ready":
                    assert attempt.correction is not None
                    self._reject(identifier, attempt.correction, protection)
                    return
                original, final = attempt.review, attempt.after_trim or attempt.review
            else:
                clock, audio = _probe(candidate, "ffprobe", 60)
                if (
                    (clock.width, clock.height, clock.fps)
                    != (profile.WIDTH, profile.HEIGHT, profile.FPS)
                    or clock.frames > profile.FRAMES
                    or audio
                ):
                    raise WorkspaceError(
                        422,
                        "CINEMA_CANDIDATE_INVALID",
                        "O perfil de revisão automática exige um take mudo de até 124 quadros a 24 fps.",
                    )
                original = final = inspect_fixed_take(candidate, plan.plate, policy)
                if not original.reject and original.keep_frames:
                    compose_locked_take(
                        candidate,
                        plan.plate,
                        plan.mask,
                        destination,
                        camera="fixed",
                        content_kind=request.contentKind,
                        keep_frames=original.keep_frames,
                        encoder=self.encoder,
                    )
                    final = inspect_fixed_take(destination, plan.plate, policy)
                if final.reject or final.long_holds:
                    self._reject(
                        identifier,
                        request_retake(
                            final,
                            2,
                            source_frames=original.keep_frames
                            if final is not original
                            else None,
                        ),
                    )
                    return
                if not destination.exists():
                    shutil.copyfile(candidate, destination)

            if request.retakeRequested and final.sha256 == inputs.hashes[-1]:
                raise WorkspaceError(
                    409,
                    "CINEMA_RETAKE_UNCHANGED",
                    "O resultado repete o arquivo original.",
                )
            receipt = self._register(
                row,
                request,
                destination,
                runtime,
                final.sha256,
                {
                    "review": asdict(final),
                    "sourceReview": asdict(original),
                    "probes": plan.background,
                    "pacing": request.pacing,
                    **(
                        {"guide": request.guide.model_dump(mode="json")}
                        if request.guide and runtime
                        else {}
                    ),
                    **({"backgroundProtection": protection} if protection else {}),
                },
                detail,
            )
            self.jobs.complete(identifier, receipt)

    def _repair_background(
        self, row, request, inputs, folder: Path, detail: dict
    ) -> None:
        repair, candidate = request.backgroundRepair, inputs.candidate
        clock, _ = _probe(candidate, "ffprobe", 60)
        if (clock.width, clock.height, clock.fps) != (
            profile.WIDTH,
            profile.HEIGHT,
            profile.FPS,
        ) or clock.frames > profile.FRAMES:
            raise WorkspaceError(
                422,
                "BACKGROUND_SOURCE_INVALID",
                "Use um clipe curto de câmera fixa em 1088 × 608 e 24 fps.",
            )
        plan = prepare_background_repair(inputs, repair.area, folder)
        output = folder / "background.mp4"
        result = compose_locked_take(
            candidate,
            plan.plate,
            plan.mask,
            output,
            camera="fixed",
            content_kind=request.contentKind,
            background_guard=plan.guard,
            encoder=self.encoder,
        )
        protection = result["background_protection"]
        if not protection["changedLumaPixelFrames"]:
            raise WorkspaceError(
                422,
                "BACKGROUND_REPAIR_NO_CHANGE",
                "O fundo verificável na área marcada não apresentou uma diferença de luz corrigível.",
            )
        verification = {
            "review": {"fps": result["fps"], "frames": result["frames"]},
            "backgroundRepair": {
                **repair.model_dump(mode="json"),
                "box": plan.box,
                "sourceSha256": result["source_sha256"],
                "frames": result["frames"],
                "audioTracks": result["audio_tracks"],
                **protection,
            },
        }
        receipt = self._register(
            row, request, output, None, result["output_sha256"], verification, detail
        )
        self.jobs.complete(row["id"], receipt)

    def _reject(
        self,
        identifier: str,
        correction: RetakeRequest,
        protection: dict | None = None,
    ) -> None:
        review = asdict(correction.review)
        if correction.source_frames:
            review["source_frames"] = correction.source_frames
        if protection:
            review["background_protection"] = protection
        self.jobs.reject_cinema(identifier, review, correction.additional_prompt)

    def _background_sources(
        self, request: AutomaticBackgroundRequest
    ) -> list[tuple[str, Path, str]]:
        project, candidate = str(request.projectId), str(request.candidateAssetId)
        with self.database.transaction() as conn:
            source = project_asset(conn, project, candidate)
            origin = json.loads(source["origin_json"])
            job = conn.execute(
                """SELECT request_json FROM jobs WHERE project_id=? AND status='COMPLETED' AND
                   (id=? OR (engine_id=? AND json_extract(request_json,'$.request.candidateAssetId')=?))
                   AND json_extract(request_json,'$.request.firstFrameAssetId') IS NOT NULL
                   ORDER BY CASE WHEN id=? THEN 0 ELSE 1 END, created_at DESC LIMIT 1""",
                (
                    project,
                    origin.get("jobId"),
                    BACKGROUND_ENGINE_ID,
                    candidate,
                    origin.get("jobId"),
                ),
            ).fetchone()
            rows = [source]
            if job:
                payload = json.loads(job["request_json"])["request"]
                rows.extend(
                    project_asset(conn, project, payload[field])
                    for field in ("firstFrameAssetId", "lastFrameAssetId")
                )
        return [
            (row["id"], verified_source(self.assets, row), row["sha256"])
            for row in rows
        ]

    def repair_automatically(self, row, progress: Callable[[float], bool]) -> None:
        try:
            from services.worker.automatic_background import (
                BackgroundCanceled,
                UnsupportedBackgroundFormat,
                repair_background,
            )
            from cv2 import error as OpenCVError
        except ImportError as error:
            raise WorkspaceError(
                503, "BACKGROUND_TOOLS_UNAVAILABLE", "OpenCV local indisponível."
            ) from error
        if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
            raise WorkspaceError(
                503, "BACKGROUND_TOOLS_UNAVAILABLE", "FFmpeg local indisponível."
            )
        detail = json.loads(row["request_json"])
        request = AutomaticBackgroundRequest.model_validate(detail["request"])
        identifier, project = row["id"], str(request.projectId)
        sources = self._background_sources(request)
        _, source, source_sha = sources[0]
        with TemporaryDirectory(
            prefix="artifex-background-", dir=self.database.files.root
        ) as work:
            destination = Path(work) / "background.mp4"
            try:
                report = repair_background(
                    source,
                    destination,
                    [item[1] for item in sources[1:]],
                    encoder=self.encoder,
                    progress=progress,
                )
            except BackgroundCanceled:
                return
            except OpenCVError as error:
                raise ValueError(
                    "A geometria do cenário não pôde ser processada."
                ) from error
            except UnsupportedBackgroundFormat as error:
                raise WorkspaceError(
                    422, "BACKGROUND_FORMAT_UNSUPPORTED", str(error)
                ) from error
            if not report["correctedFrames"]:
                self.jobs.complete_analysis(
                    identifier, "BACKGROUND_NO_VERIFIED_CHANGE", report
                )
                return
            if any(file_sha256(path) != sha for _, path, sha in sources):
                raise WorkspaceError(
                    409,
                    "ASSET_INTEGRITY_MISMATCH",
                    "As fontes mudaram durante a análise.",
                )
            sha = file_sha256(destination)
            media = self._store_video(
                project, identifier, destination, sha, "Fundo corrigido"
            )
            fps = Fraction(report["fps"])
            receipt = {
                "artifactId": media["id"],
                "jobId": identifier,
                "kind": "video",
                "sha256": sha,
                "bytes": media["sizeBytes"],
                "mime": MP4.mime,
                "width": report["width"],
                "height": report["height"],
                "durationSeconds": float(report["frames"] / fps),
                "fps": float(fps),
                "engineId": BACKGROUND_ENGINE_ID,
                "engineVersion": None,
                "workflowId": detail["selection"]["profileId"],
                "workflowHash": None,
                "modelIdentifiers": [],
                "loraVersions": [],
                "seed": None,
                "createdAt": utc_now(),
                "sourceAssetIds": [item[0] for item in sources],
                "sourceHashes": {key: digest for key, _, digest in sources},
                "replacesAssetId": str(request.candidateAssetId),
                "humanReviewStatus": "PENDING",
                "previewUrl": media["previewUrl"],
                "thumbnailUrl": media["thumbnailUrl"],
                "backgroundRepair": {
                    **request.backgroundRepair.model_dump(mode="json"),
                    "sourceSha256": source_sha,
                    **report,
                },
            }
            self.jobs.complete(identifier, receipt, apply=apply_automatic_background)

    def _store_video(
        self, project: str, identifier: str, video: Path, sha: str, label: str
    ) -> dict:
        if file_sha256(video) != sha:
            raise ValueError("O take mudou após a verificação.")
        size = video.stat().st_size
        stage = self.assets.stage(project, f"{label} {identifier[:8]}.mp4", MP4, size)
        try:
            with stage.source.open("xb") as target, video.open("rb") as source:
                shutil.copyfileobj(source, target)
                target.flush()
                os.fsync(target.fileno())
            request_id = str(uuid5(NAMESPACE_URL, f"artifex:artifact:{identifier}"))
            try:
                return self.assets.register(
                    project, request_id, stage, sha, size, job_id=identifier
                )
            except WorkspaceError as exc:
                if exc.code != "ASSET_DUPLICATE":
                    raise
                asset = self.assets.get(exc.details["assetId"])
                path, _ = self.assets.preview(asset["id"])
                if asset["projectId"] != project or file_sha256(path) != sha:
                    raise ValueError(
                        "O original da biblioteca diverge do take verificado."
                    ) from exc
                return asset
        finally:
            stage.cleanup()

    def _register(
        self,
        row,
        request: CinemaRequest,
        video: Path,
        runtime: Runtime | None,
        sha: str,
        review: dict,
        detail: dict,
    ) -> dict:
        identifier, project = row["id"], str(request.projectId)
        label = "Fundo corrigido" if request.backgroundRepair else "Cinema"
        lighting_review = lighting_project.review(detail["selection"], video)
        asset = self._store_video(project, identifier, video, sha, label)
        actual = review["review"]
        fps = Fraction(actual["fps"])
        source_ids = [
            str(value)
            for value in (request.firstFrameAssetId, request.lastFrameAssetId)
        ]
        if request.candidateAssetId:
            source_ids.append(str(request.candidateAssetId))
        if request.guide and runtime:
            source_ids.append(str(request.guide.assetId))
        model_files = (
            profile.GUIDED_MODEL_FILES if request.guide else profile.MODEL_FILES
        )
        return {
            **lighting_review,
            "artifactId": asset["id"],
            "jobId": identifier,
            "kind": "video",
            "sha256": sha,
            "bytes": asset["sizeBytes"],
            "mime": MP4.mime,
            "width": profile.WIDTH,
            "height": profile.HEIGHT,
            "durationSeconds": float(actual["frames"] / fps),
            "fps": float(fps),
            "engineId": detail["selection"]["engineId"],
            "engineVersion": runtime.version if runtime else None,
            "workflowId": detail["selection"]["profileId"],
            "workflowHash": graph_hash(graph(row)) if runtime else None,
            "modelIdentifiers": [entry[1] for entry in model_files] if runtime else [],
            "loraVersions": [],
            "seed": detail["seed"] + detail.get("attempt", 0) if runtime else None,
            "createdAt": utc_now(),
            "sourceAssetIds": source_ids,
            **(
                {"replacesAssetId": str(request.candidateAssetId)}
                if request.retakeRequested or request.backgroundRepair
                else {}
            ),
            "localRelativePath": f"projects/{project}/assets/{asset['id']}/source.mp4",
            "humanReviewStatus": "PENDING",
            "previewUrl": asset["previewUrl"],
            "thumbnailUrl": asset["thumbnailUrl"],
            **(
                {"backgroundRepair": review["backgroundRepair"]}
                if request.backgroundRepair
                else {"quality": review}
            ),
        }
