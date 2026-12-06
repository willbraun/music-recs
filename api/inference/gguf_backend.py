import gc
import logging
import os
import threading
from pathlib import Path
from typing import Protocol

from inference.moss_library import (NO_GPU_MESSAGE, GpuNotAvailableError,
                                    MossLibrary)
from model_download import get_model_file_paths
from model_registry import MOSS_AUDIO_FILE, MOSS_LM_FILE, get_model_spec
from paths import get_moss_library_path

logger = logging.getLogger(__name__)

# Without a GPU the MOSS model takes minutes per clip, so it only runs on the CPU when this is set to 1 (dev and CI).
ALLOW_CPU_ENV = "MUSIC_RECS_ALLOW_CPU"

QUERY_CONTEXT_TOKENS = 4096
# GPU layers to try for the query model, most first. Layers that do not fit in GPU memory stay on the CPU, and 0 is all CPU.
QUERY_GPU_LAYER_STEPS = (-1, 24, 16, 8, 0)
END_OF_TURN = "<|im_end|>"
# Qwen3's chat template with thinking off ends the prompt with an empty think block, so the answer starts right away.
EMPTY_THINK_BLOCK = "<think>\n\n</think>\n\n"


def check_gpu() -> None:
    """Raise before any model is downloaded when this computer cannot run the models on a GPU."""
    if os.environ.get(ALLOW_CPU_ENV) == "1":
        return
    if not MossLibrary(get_moss_library_path()).is_gpu_available():
        raise GpuNotAvailableError(NO_GPU_MESSAGE)
    from llama_cpp import llama_supports_gpu_offload

    if not llama_supports_gpu_offload():
        raise RuntimeError("This build of Music Recs has no GPU support for the query model.")


def check_native_libraries() -> str:
    """Load both native libraries the way a run does, so a packaging mistake fails at once; returns a summary."""
    from llama_cpp import llama_supports_gpu_offload

    moss_path = get_moss_library_path()
    moss_gpu = MossLibrary(moss_path).is_gpu_available()
    return f"MOSS library {moss_path} loaded (GPU available: {moss_gpu}); llama.cpp GPU offload: {llama_supports_gpu_offload()}"


class _Unloadable(Protocol):
    def unload(self) -> None: ...


# The models are too large to share memory, so loading one releases the other first (as the pipeline already does in turn).
_resident_lock = threading.RLock()
_resident: _Unloadable | None = None


def _take_residency(model: _Unloadable) -> None:
    global _resident
    with _resident_lock:
        if _resident is not None and _resident is not model:
            _resident.unload()
        _resident = model


def _release_residency(model: _Unloadable) -> None:
    global _resident
    with _resident_lock:
        if _resident is model:
            _resident = None


class GgufQueryModel:
    def __init__(self, model_id: str) -> None:
        self._model_id = model_id
        self._llm = None

    def _load(self):
        if self._llm is None:
            from llama_cpp import Llama

            _take_residency(self)
            file_name = get_model_spec("query").files[0]
            path = get_model_file_paths(self._model_id)[file_name]
            self._llm = self._load_with_offload(Llama, path)
        return self._llm

    @staticmethod
    def _load_with_offload(llama_class, path: str):
        last_error: Exception | None = None
        for layers in QUERY_GPU_LAYER_STEPS:
            try:
                llm = llama_class(model_path=path, n_ctx=QUERY_CONTEXT_TOKENS, n_gpu_layers=layers, verbose=False)
            except (ValueError, RuntimeError) as error:
                # llama.cpp reports a failed GPU allocation as a failed load.
                last_error = error
                logger.warning("The query model did not load with %s GPU layers: %s", layers, error)
                continue
            logger.info("Loaded the query model with %s GPU layers", layers)
            return llm
        raise RuntimeError(f"Could not load the query model: {last_error}")

    def generate(self, prompt: str, max_tokens: int, temperature: float) -> str:
        llm = self._load()
        text = f"<|im_start|>user\n{prompt}{END_OF_TURN}\n<|im_start|>assistant\n{EMPTY_THINK_BLOCK}"
        result = llm.create_completion(text, max_tokens=max_tokens, temperature=temperature, stop=[END_OF_TURN])
        return result["choices"][0]["text"]

    def unload(self) -> None:
        llm, self._llm = self._llm, None
        if llm is not None:
            llm.close()
        del llm
        gc.collect()
        _release_residency(self)


class MossAudioModel:
    def __init__(self, model_id: str) -> None:
        self._model_id = model_id
        self._library: MossLibrary | None = None
        # The native library holds one loaded model and is not re-entrant.
        self._lock = threading.Lock()

    def _load(self) -> MossLibrary:
        if self._library is None:
            _take_residency(self)
            paths = get_model_file_paths(self._model_id)
            library = MossLibrary(get_moss_library_path())
            library.load(paths[MOSS_LM_FILE], paths[MOSS_AUDIO_FILE], require_gpu=os.environ.get(ALLOW_CPU_ENV) != "1")
            logger.info("Loaded the MOSS model: %s", library.describe_placement())
            self._library = library
        return self._library

    def yes_probability(self, audio_path: Path, question: str) -> float:
        with self._lock:
            return self._load().yes_probability(audio_path, question)

    def unload(self) -> None:
        with self._lock:
            library, self._library = self._library, None
            if library is not None:
                library.unload()
            _release_residency(self)
