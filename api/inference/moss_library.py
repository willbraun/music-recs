import ctypes
import os
from pathlib import Path

# Return codes of native/moss/moss_scorer.h.
MOSS_ERROR_NO_GPU = 2
MOSS_ERROR_GPU_MEMORY = 3
MOSS_ERROR_MEMORY = 4

NO_GPU_MESSAGE = (
    "No usable Vulkan GPU was found. Update your graphics driver, or use a computer with a Vulkan-capable GPU."
)
GPU_MEMORY_MESSAGE = (
    "Your GPU does not have enough free memory to analyze songs. "
    "Close other programs that use the GPU, or use a GPU with more memory."
)
MEMORY_MESSAGE = (
    "Your computer does not have enough free memory to analyze songs. "
    "Close other programs, or use a computer with 16 GB or more of RAM."
)


class MossError(RuntimeError):
    pass


class GpuNotAvailableError(MossError):
    pass


class GpuMemoryError(MossError):
    pass


class MossMemoryError(MossError):
    pass


class MossLibrary:
    """The native MOSS scoring library (native/moss), loaded through ctypes. One model is loaded at a time."""

    def __init__(self, path: Path) -> None:
        if not path.is_file():
            raise MossError(f"The MOSS library was not found at {path}")
        if os.name == "nt":
            # Dependent DLLs next to the library are not found by default since Python 3.8.
            os.add_dll_directory(str(path.parent.resolve()))
        self._library = ctypes.CDLL(str(path.resolve()))
        self._library.moss_load.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
        self._library.moss_yes_probability.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_double)]
        self._library.moss_last_error.restype = ctypes.c_char_p
        self._library.moss_backend_name.restype = ctypes.c_char_p
        self._library.moss_encoder_backend_name.restype = ctypes.c_char_p

    def _get_last_error(self) -> str:
        return self._library.moss_last_error().decode("utf-8", errors="replace")

    def is_gpu_available(self) -> bool:
        """Whether a GPU can be started; needs no model loaded."""
        return self._library.moss_gpu_available() == 1

    def load(self, language_model_path: str, audio_encoder_path: str, require_gpu: bool) -> None:
        code = self._library.moss_load(language_model_path.encode(), audio_encoder_path.encode(), int(require_gpu))
        if code == MOSS_ERROR_NO_GPU:
            raise GpuNotAvailableError(NO_GPU_MESSAGE)
        if code == MOSS_ERROR_GPU_MEMORY:
            raise GpuMemoryError(f"{GPU_MEMORY_MESSAGE} ({self._get_last_error()})")
        if code == MOSS_ERROR_MEMORY:
            raise MossMemoryError(f"{MEMORY_MESSAGE} ({self._get_last_error()})")
        if code != 0:
            raise MossError(f"Could not load the MOSS model: {self._get_last_error()}")

    def is_language_model_on_gpu(self) -> bool:
        """Whether the loaded language model runs on a GPU; False when nothing is loaded."""
        return self._library.moss_backend_is_gpu() == 1

    def describe_placement(self) -> str:
        """Which device runs each part of the loaded model, for the log."""
        language_model = self._library.moss_backend_name().decode()
        encoder = self._library.moss_encoder_backend_name().decode()
        return f"language model on {language_model}, audio encoder on {encoder}"

    def yes_probability(self, audio_path: Path, question: str) -> float:
        probability = ctypes.c_double()
        code = self._library.moss_yes_probability(str(audio_path).encode(), question.encode(), ctypes.byref(probability))
        if code != 0:
            raise MossError(f"Could not analyze {audio_path.name}: {self._get_last_error()}")
        return probability.value

    def unload(self) -> None:
        self._library.moss_unload()
