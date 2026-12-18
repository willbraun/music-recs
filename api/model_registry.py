import os
import sys
from dataclasses import dataclass
from typing import Literal

# Pure data with no heavy imports, so listing models does not load mlx, llama.cpp or huggingface_hub.
BACKEND_ENV = "MUSIC_RECS_BACKEND"

Backend = Literal["mlx", "gguf"]
Role = Literal["query", "analysis"]
BACKENDS: tuple[Backend, ...] = ("mlx", "gguf")


@dataclass(frozen=True)
class ModelSpec:
    id: str
    repo_id: str
    # Hub files to download; None means the whole repo. GGUF repos hold several quantizations, so they must list theirs.
    files: tuple[str, ...] | None
    name: str
    url: str
    purpose: str
    role: Role
    quantization: str


QUERY_PURPOSE = "Translates your taste into search queries for artists to look up."
ANALYSIS_PURPOSE = "Listens to a clip of each song and decides whether you would like it, with a confidence score."
# The MOSS GGUF model is two files: the language model and the audio encoder.
MOSS_LM_FILE = "moss-lm-q8_0.gguf"
MOSS_AUDIO_FILE = "moss-aud-f16.gguf"


def _hub_url(repo_id: str) -> str:
    return f"https://huggingface.co/{repo_id}"


# Mac ids are the Hub repo ids already cached by existing installs.
_MLX_SPECS = (
    ModelSpec(
        id="Qwen/Qwen3-8B-MLX-4bit",
        repo_id="Qwen/Qwen3-8B-MLX-4bit",
        files=None,
        name="Qwen3 8B (MLX 4-bit)",
        url=_hub_url("Qwen/Qwen3-8B-MLX-4bit"),
        purpose=QUERY_PURPOSE,
        role="query",
        quantization="MLX 4-bit",
    ),
    ModelSpec(
        id="FractalSurfer/MOSS-Music-8B-Instruct-mlx-5bit",
        repo_id="FractalSurfer/MOSS-Music-8B-Instruct-mlx-5bit",
        files=None,
        name="MOSS Music 8B Instruct (MLX 5-bit)",
        url=_hub_url("FractalSurfer/MOSS-Music-8B-Instruct-mlx-5bit"),
        purpose=ANALYSIS_PURPOSE,
        role="analysis",
        quantization="MLX 5-bit",
    ),
)

_GGUF_SPECS = (
    ModelSpec(
        id="Qwen/Qwen3-8B-GGUF",
        repo_id="Qwen/Qwen3-8B-GGUF",
        files=("Qwen3-8B-Q4_K_M.gguf",),
        name="Qwen3 8B (GGUF Q4_K_M)",
        url=_hub_url("Qwen/Qwen3-8B-GGUF"),
        purpose=QUERY_PURPOSE,
        role="query",
        quantization="Q4_K_M",
    ),
    ModelSpec(
        id="scragnog/MOSS-Music-8B-Instruct-GGUF",
        repo_id="scragnog/MOSS-Music-8B-Instruct-GGUF",
        files=(MOSS_LM_FILE, MOSS_AUDIO_FILE),
        name="MOSS Music 8B Instruct (GGUF q8_0)",
        url=_hub_url("scragnog/MOSS-Music-8B-Instruct-GGUF"),
        purpose=ANALYSIS_PURPOSE,
        role="analysis",
        quantization="q8_0, f16 audio encoder",
    ),
)

# Display text for the About page, which only renders what the API reports. Estimates from the model sizes, not measured minimums.
_INTERNET_REQUIREMENT = {
    "name": "Internet",
    "detail": "Needed to download the models from Hugging Face, search and fetch audio from YouTube Music, look up artwork from MusicBrainz and the Cover Art Archive, and check GitHub for new releases.",
}
_REQUIREMENTS: dict[Backend, tuple[dict[str, str], ...]] = {
    "mlx": (
        {"name": "Disk space", "detail": "At least 12 GB free for the two models, which are stored in the Hugging Face cache."},
        {
            "name": "Memory",
            "detail": "16 GB or more of unified memory. The models load one at a time, so peak usage is around 9 GB while MOSS Music analyzes a clip, which covers its weights (about 8 GB) plus working memory for the audio. The rest is left for macOS and your other apps.",
        },
        {"name": "Processor", "detail": "Apple Silicon"},
        {"name": "Operating system", "detail": "macOS"},
        _INTERNET_REQUIREMENT,
    ),
    "gguf": (
        {"name": "Disk space", "detail": "At least 16 GB free for the two models, which are stored in the Hugging Face cache."},
        {
            "name": "Memory",
            "detail": "16 GB or more of RAM. The models load one at a time, so peak usage is around 11 GB while MOSS Music analyzes a clip. Layers that fit in graphics memory run on the GPU and the rest run on the processor.",
        },
        {"name": "Graphics", "detail": "A Vulkan-capable GPU from NVIDIA, AMD or Intel is recommended. Without one, analysis runs on the CPU and is slow."},
        {"name": "Operating system", "detail": "Windows 10 or 11 (64-bit)"},
        _INTERNET_REQUIREMENT,
    ),
}

_SPECS_BY_BACKEND: dict[Backend, tuple[ModelSpec, ...]] = {"mlx": _MLX_SPECS, "gguf": _GGUF_SPECS}


def get_backend() -> Backend:
    """Return the inference backend: MLX on macOS, GGUF elsewhere, unless MUSIC_RECS_BACKEND overrides it."""
    configured = os.environ.get(BACKEND_ENV)
    if configured is None or configured == "":
        return "mlx" if sys.platform == "darwin" else "gguf"
    if configured not in BACKENDS:
        raise ValueError(f"{BACKEND_ENV} must be one of {', '.join(BACKENDS)}, got {configured!r}")
    return configured  # type: ignore[return-value]


def get_model_specs() -> list[ModelSpec]:
    """Return the query model, then the analysis model, for the current backend."""
    return list(_SPECS_BY_BACKEND[get_backend()])


def get_model_spec(role: Role) -> ModelSpec:
    for spec in get_model_specs():
        if spec.role == role:
            return spec
    raise ValueError(f"No model with role {role!r}")


def find_model_spec(model_id: str) -> ModelSpec | None:
    """Return the current backend's spec with this id, or None when it is not one of its models."""
    return next((spec for spec in get_model_specs() if spec.id == model_id), None)


def get_requirements() -> list[dict[str, str]]:
    """Return the current backend's {name, detail} hardware and software requirements for display."""
    return [dict(requirement) for requirement in _REQUIREMENTS[get_backend()]]
