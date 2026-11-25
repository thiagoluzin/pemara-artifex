"""Invoke the installed Maestro composition adapter in its own Python process."""

import json
import sys
from pathlib import Path


def main():
    studio, folder = map(Path, sys.argv[1:])
    spec = json.loads((folder / "request.json").read_text("utf-8"))
    if spec.get("reviewApproval") is not True:
        raise ValueError("A avaliação textual exige autorização.")
    sys.path.insert(0, str(studio))
    import music_writer
    from music_style_agents import style_contract

    music_writer.STYLE_AUDIT_ROOT = folder / "direction"
    review = music_writer.review_style
    reviewed = False

    def review_once(*args, **kwargs):
        nonlocal reviewed
        if reviewed:
            raise RuntimeError("A autorização cobre uma consulta de estilo por pedido.")
        reviewed = True
        (folder / "review_requested.json").write_text(json.dumps({"style": spec["genre"]}), "utf-8")
        result = review(*args, **kwargs)
        (folder / "review_result.json").write_text(json.dumps(result), "utf-8")
        if not result["passed"]:
            raise RuntimeError("O Decision não confirmou o gênero do plano.")
        return result

    music_writer.review_style = review_once
    genre = style_contract(spec["genre"])
    idea = spec["style"] or f"Componha uma faixa original de {genre['label']}."
    if spec["durationSeconds"] <= 15:
        idea += " Miniatura com uma frase principal, uma cadência final e um arranjo conciso dentro do tempo."
    song = music_writer.write_song(
        idea,
        spec["durationSeconds"],
        instrumental=spec["instrumental"],
        provided_lyrics=spec["lyrics"] or None,
        music_style_id=spec["genre"],
        min_duration=6,
        max_duration=120,
    )
    fields = (
        "caption",
        "lyrics",
        "production_plan",
        "writer_model",
        "music_style_review",
        "instrumental",
    )
    (folder / "composition.json").write_text(
        json.dumps({k: song[k] for k in fields}), "utf-8"
    )


if __name__ == "__main__":
    main()
