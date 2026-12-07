"""Explicit owner retirement, 2026-12-04. Historical records remain readable."""
from ..workspace.errors import WorkspaceError

RETIRED_PROFILES = frozenset({
    "fasth3_text_video_v1", "h3_omni_native_v1", "h3_omni_willian_v1",
    "h3_singularity_v2", "h3_singularity_abiray_int8", "h3_singularity_abiray_turbo4",
})
RETIRED_ENGINES = frozenset({
    "hidream_o1", "fasth3_text_video", "fasth3_omni", "fasth3_omni_willian",
    "h3_singularity_v2", "h3_singularity_abiray_int8", "h3_singularity_abiray_turbo4",
})

def require_allowed(*, profile="", engine=""):
    if profile in RETIRED_PROFILES or engine in RETIRED_ENGINES or str(profile).startswith("hidream_o1_"):
        raise WorkspaceError(410, "MODEL_REMOVED_BY_OWNER", "Modelo removido pelo proprietario. Escolha explicitamente outro motor disponivel.")
