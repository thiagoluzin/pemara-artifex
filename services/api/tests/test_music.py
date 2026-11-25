from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.assistant.contracts import TurnRequest
from app.generation.contracts import MusicRequest
from app.generation.music import ACE_PROFILE, GENRES, PROFILE, workflow
from .test_sonus import _validate_contract


def music_turn(profile, genre, **changes):
    consent = {
        "projectId": str(uuid4()),
        "profileId": profile["id"],
        "genre": genre,
        "durationSeconds": 12,
        "title": "Uma faixa",
        "instrumental": True,
        "style": "",
        "reviewApproval": True,
        "userApproval": True,
    } | changes
    return TurnRequest.model_validate(
        {
            "module": "music",
            "requestId": str(uuid4()),
            "conversationId": str(uuid4()),
            "prompt": "Componha a faixa autorizada.",
            "audioGeneration": consent,
        }
    )


@pytest.mark.parametrize("profile", [PROFILE, ACE_PROFILE])
@pytest.mark.parametrize("genre", [key for key in GENRES if key != "from_prompt"])
def test_profile_does_not_require_typing(profile, genre):
    request = music_turn(profile, genre).generation_request()
    assert isinstance(request, MusicRequest)
    assert (request.profileId, request.genre, request.style) == (
        profile["id"],
        genre,
        "",
    )
    _validate_contract(
        "generation-request.schema.json", request.model_dump(mode="json")
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"reviewApproval": False},
        {"reviewApproval": 1},
        {"userApproval": False},
        {"instrumental": True, "lyrics": "Uma letra"},
        {"durationSeconds": 121},
    ],
)
def test_unauthorized_or_conflicting_request(changes):
    with pytest.raises(ValidationError):
        music_turn(PROFILE, "heavy_metal", **changes)


def test_lyrics_and_audio_are_bound_to_the_selected_profile():
    turn = music_turn(
        ACE_PROFILE, "punk_rock", instrumental=False, lyrics="Refrão original"
    )
    assert turn.generation_request().lyrics == "Refrão original"
    with pytest.raises(ValidationError):
        TurnRequest.model_validate(turn.model_dump() | {"module": "sonus"})
    with pytest.raises(ValidationError):
        music_turn(ACE_PROFILE, "punk_rock", durationSeconds=6)
    with pytest.raises(ValidationError):
        music_turn(PROFILE, "from_prompt")
    assert (
        music_turn(PROFILE, "death_metal", instrumental=False)
        .generation_request()
        .lyrics
        == ""
    )


def test_yue_uses_the_composed_plan_for_score_and_audio():
    graph = workflow("Guitarras e bateria", "Uma letra", 12, 123, str(uuid4()))
    score, render = graph["8"]["inputs"], graph["2"]["inputs"]
    assert render["abc"] == ["8", 0]
    assert (
        (score["style"], score["lyrics"])
        == (render["style"], render["lyrics"])
        == ("Guitarras e bateria", "Uma letra")
    )
    assert render["max_duration"] == 12
