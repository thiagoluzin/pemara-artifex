"""Runs under the timeline worker's exclusive lease."""

import hashlib
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from app.workspace.errors import WorkspaceError

from .contracts import FPS
from .film import plan
from .render import ExportCanceled, _command, inspect_output, run_encoder


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class FilmWorker:
    def __init__(self, exports):
        self.exports = exports
        self.db = exports.database

    def recover(self):
        with self.db.transaction(write=True) as conn:
            conn.execute(
                "UPDATE film_exports SET status='PAUSED' WHERE status='PAUSING'"
            )
            conn.execute(
                "UPDATE film_exports SET status='QUEUED' WHERE status='RUNNING'"
            )

    def tick(self):
        with self.db.transaction(write=True) as conn:
            job = conn.execute(
                "SELECT * FROM film_exports WHERE status='QUEUED' ORDER BY created_at,id LIMIT 1"
            ).fetchone()
            if not job:
                return False
            conn.execute(
                "UPDATE film_exports SET status='RUNNING', attempt=attempt+1, reused=0 WHERE id=?",
                (job["id"],),
            )
        try:
            with self.db.transaction() as conn:
                sequences = plan(conn, job["project_id"], job["revision"])["sequences"]
            if not sequences:
                raise WorkspaceError(
                    422, "FILM_EMPTY", "O filme precisa de uma sequência."
                )
            self.run(job, sequences)
        except (ExportCanceled, WorkspaceError, OSError) as exc:
            code = (
                exc.code if isinstance(exc, WorkspaceError) else "FILM_STORAGE_FAILED"
            )
            with self.db.transaction(write=True) as conn:
                conn.execute(
                    """UPDATE film_exports SET
                    status=CASE WHEN status='PAUSING' THEN 'PAUSED' ELSE 'FAILED' END,
                    error_code=CASE WHEN status='PAUSING' THEN NULL ELSE ? END WHERE id=?""",
                    (code, job["id"]),
                )
        return True

    def part(self, project, revision, encoder, scratch, paused):
        state, assets = self.exports.revision_inputs(project, revision)
        signature = [
            1,
            encoder,
            state,
            {key: value.sha256 for key, value in assets.items()},
        ]
        key = hashlib.sha256(json.dumps(signature, sort_keys=True).encode()).hexdigest()
        target = self.db.files.path(f"projects/{project}/films/parts/{key}.mov")
        with self.db.transaction() as conn:
            known = conn.execute(
                "SELECT sha256 FROM film_parts WHERE project_id=? AND cache_key=?",
                (project, key),
            ).fetchone()
        if known and target.is_file() and file_hash(target) == known["sha256"]:
            return target, state, known["sha256"], True
        temporary = scratch / "part.mov"
        args, _ = _command(state, assets, temporary, encoder=encoder, film_part=True)
        run_encoder(args, paused, max(300, 60 + 8 * state["durationFrames"] / FPS))
        receipt = inspect_output(temporary, state, True, film_part=True)
        with temporary.open("rb+") as stream:
            os.fsync(stream.fileno())
        temporary.replace(target)
        with self.db.transaction(write=True) as conn:
            conn.execute(
                "INSERT OR REPLACE INTO film_parts VALUES (?,?,?)",
                (project, key, receipt["sha256"]),
            )
        return target, state, receipt["sha256"], False

    def run(self, job, sequences):
        identifier, project = job["id"], job["project_id"]

        def paused():
            with self.db.transaction() as conn:
                return (
                    conn.execute(
                        "SELECT status FROM film_exports WHERE id=?", (identifier,)
                    ).fetchone()[0]
                    == "PAUSING"
                )

        destination = self.db.files.path(f"projects/{project}/films/{identifier}.mp4")
        parts = self.db.files.path(f"projects/{project}/films/parts")
        parts.mkdir(parents=True, exist_ok=True)
        staging = self.db.files.path("staging/films")
        staging.mkdir(parents=True, exist_ok=True)
        encoder = "libx264" if job["content_kind"] == "animation" else "h264_nvenc"
        receipts, entries = [], []
        frames = reused = 0
        with TemporaryDirectory(dir=staging) as tmp:
            scratch = Path(tmp)
            for idx, seq in enumerate(sequences, 1):
                if paused():
                    raise ExportCanceled
                path, state, digest, hit = self.part(
                    project, seq["revision"], encoder, scratch, paused
                )
                count = state["durationFrames"]
                frames += count
                reused += int(hit)
                entries.extend([f"file {path.name}", f"duration {count / FPS:.9f}"])
                receipts.append(
                    {
                        "id": seq["id"],
                        "name": seq["name"],
                        "revision": seq["revision"],
                        "frames": count,
                        "clips": len(state["clips"]),
                        "sha256": digest,
                        "reused": hit,
                    }
                )
                with self.db.transaction(write=True) as conn:
                    conn.execute(
                        "UPDATE film_exports SET done=?, reused=? WHERE id=?",
                        (idx, reused, identifier),
                    )
            if paused():
                raise ExportCanceled
            list_path = self.db.files.path(
                f"projects/{project}/films/parts/{identifier}.ffconcat"
            )
            temporary = scratch / "film.mp4"
            try:
                list_path.write_text(
                    "ffconcat version 1.0\n" + "\n".join(entries) + "\n",
                    encoding="ascii",
                )
                ffmpeg = shutil.which("ffmpeg")
                if not ffmpeg:
                    raise WorkspaceError(
                        503, "MEDIA_TOOLS_UNAVAILABLE", "FFmpeg indisponível."
                    )
                args = [
                    ffmpeg,
                    "-v",
                    "error",
                    "-nostdin",
                    "-xerror",
                    "-protocol_whitelist",
                    "file",
                    "-f",
                    "concat",
                    "-safe",
                    "1",
                    "-i",
                    str(list_path),
                    "-map",
                    "0:v:0",
                    "-map",
                    "0:a:0",
                    "-c:v",
                    "copy",
                    "-c:a",
                    "aac",
                    "-b:a",
                    "192k",
                    "-movflags",
                    "+faststart",
                    "-n",
                    str(temporary),
                ]
                run_encoder(args, paused, max(300, 60 + frames / FPS * 2))
            finally:
                list_path.unlink(missing_ok=True)
            receipt = inspect_output(
                temporary, {**state, "durationFrames": frames}, True
            )
            receipt.update(
                sequences=receipts,
                clips=sum(s["clips"] for s in receipts),
                videoEncoder=encoder,
                contentKind=job["content_kind"],
                revision=job["revision"],
            )
            with temporary.open("rb+") as stream:
                os.fsync(stream.fileno())
            with self.db.transaction(write=True) as conn:
                if (
                    conn.execute(
                        "SELECT status FROM film_exports WHERE id=?", (identifier,)
                    ).fetchone()[0]
                    == "PAUSING"
                ):
                    raise ExportCanceled
                temporary.replace(destination)
                conn.execute(
                    "UPDATE film_exports SET status='COMPLETED', receipt_json=? WHERE id=?",
                    (json.dumps(receipt), identifier),
                )
