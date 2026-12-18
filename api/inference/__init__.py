"""The inference seam: prompts, tiering, parsing and fallbacks stay in queries.py and analyze.py; these models run them.

Each backend lives in its own module and is imported only when used, so the machine never loads the other
backend's libraries (mlx on macOS, llama.cpp and the MOSS library elsewhere).
"""

from functools import lru_cache
from pathlib import Path
from typing import Protocol

from model_registry import get_backend, get_model_spec


class QueryModel(Protocol):
    def generate(self, prompt: str, max_tokens: int, temperature: float) -> str:
        """Answer `prompt` as a user message with thinking off, loading the weights on first use."""
        ...

    def unload(self) -> None:
        """Release the weights so their memory is free for the audio model."""
        ...


class AudioModel(Protocol):
    def yes_probability(self, audio_path: Path, question: str) -> float:
        """Return P(YES) against P(NO) for the next token after `question` about the clip, loading the weights on first use."""
        ...

    def unload(self) -> None:
        """Release the weights."""
        ...


@lru_cache(maxsize=1)
def get_query_model() -> QueryModel:
    model_id = get_model_spec("query").id
    if get_backend() == "mlx":
        from inference.mlx_backend import MlxQueryModel

        return MlxQueryModel(model_id)
    from inference.gguf_backend import GgufQueryModel

    return GgufQueryModel(model_id)


@lru_cache(maxsize=1)
def get_audio_model() -> AudioModel:
    model_id = get_model_spec("analysis").id
    if get_backend() == "mlx":
        from inference.mlx_backend import MlxAudioModel

        return MlxAudioModel(model_id)
    from inference.gguf_backend import MossAudioModel

    return MossAudioModel(model_id)


def get_hardware_warning() -> str | None:
    """Return a warning when this computer will run the models slowly, else None."""
    if get_backend() == "gguf":
        from inference.gguf_backend import get_cpu_only_notice

        return get_cpu_only_notice()
    return None


def get_audio_placement_warning() -> str | None:
    """Load the audio model and return a warning when it runs on the CPU, else None."""
    if get_backend() == "gguf":
        from inference.gguf_backend import MossAudioModel

        model = get_audio_model()
        if isinstance(model, MossAudioModel):
            return model.get_placement_warning()
    return None
