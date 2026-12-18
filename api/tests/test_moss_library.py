import ctypes
from pathlib import Path

import pytest
from inference import moss_library
from inference.moss_library import GpuNotAvailableError, MossError, MossLibrary


class FakeFunction:
    def __init__(self, behavior) -> None:
        self.behavior = behavior
        self.calls: list[tuple] = []
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        self.calls.append(args)
        return self.behavior(*args)


class FakeCDLL:
    def __init__(
        self, load_code: int = 0, score_code: int = 0, probability: float = 0.25, has_gpu: int = 1, is_on_gpu: int = 1
    ) -> None:
        def score(_audio, _question, out) -> int:
            out._obj.value = probability
            return score_code

        self.moss_load = FakeFunction(lambda *_args: load_code)
        self.moss_yes_probability = FakeFunction(score)
        self.moss_last_error = FakeFunction(lambda: b"native failure")
        self.moss_backend_name = FakeFunction(lambda: b"Vulkan0")
        self.moss_encoder_backend_name = FakeFunction(lambda: b"CPU")
        self.moss_gpu_available = FakeFunction(lambda: has_gpu)
        self.moss_backend_is_gpu = FakeFunction(lambda: is_on_gpu)
        self.moss_unload = FakeFunction(lambda: None)


@pytest.fixture
def library_file(tmp_path: Path) -> Path:
    path = tmp_path / "moss_scorer.dll"
    path.write_bytes(b"")
    return path


def make_library(monkeypatch: pytest.MonkeyPatch, library_file: Path, **kwargs) -> tuple[MossLibrary, FakeCDLL]:
    native = FakeCDLL(**kwargs)
    monkeypatch.setattr(ctypes, "CDLL", lambda _path: native)
    return MossLibrary(library_file), native


def test_a_missing_library_is_reported_with_its_path(tmp_path: Path) -> None:
    with pytest.raises(MossError, match="not found"):
        MossLibrary(tmp_path / "missing.dll")


def test_load_passes_utf8_paths_and_the_gpu_requirement(monkeypatch: pytest.MonkeyPatch, library_file: Path) -> None:
    library, native = make_library(monkeypatch, library_file)

    library.load("C:/Users/José/lm.gguf", "C:/Users/José/aud.gguf", require_gpu=True)

    assert native.moss_load.calls == [("C:/Users/José/lm.gguf".encode(), "C:/Users/José/aud.gguf".encode(), 1)]


def test_load_reports_a_missing_gpu_as_its_own_error(monkeypatch: pytest.MonkeyPatch, library_file: Path) -> None:
    library, _ = make_library(monkeypatch, library_file, load_code=moss_library.MOSS_ERROR_NO_GPU)

    with pytest.raises(GpuNotAvailableError, match="Vulkan"):
        library.load("lm", "aud", require_gpu=True)


def test_load_reports_too_little_gpu_memory_with_the_native_detail(monkeypatch: pytest.MonkeyPatch, library_file: Path) -> None:
    library, _ = make_library(monkeypatch, library_file, load_code=moss_library.MOSS_ERROR_GPU_MEMORY)

    with pytest.raises(moss_library.GpuMemoryError, match=r"free memory.*native failure"):
        library.load("lm", "aud", require_gpu=True)


def test_load_reports_too_little_system_memory_without_blaming_the_gpu(monkeypatch: pytest.MonkeyPatch, library_file: Path) -> None:
    library, _ = make_library(monkeypatch, library_file, load_code=moss_library.MOSS_ERROR_MEMORY)

    with pytest.raises(moss_library.MossMemoryError, match=r"RAM.*native failure"):
        library.load("lm", "aud", require_gpu=False)


def test_gpu_availability_and_placement_come_from_the_library(monkeypatch: pytest.MonkeyPatch, library_file: Path) -> None:
    library, _ = make_library(monkeypatch, library_file, has_gpu=0, is_on_gpu=0)

    assert library.is_gpu_available() is False
    assert library.is_language_model_on_gpu() is False
    assert library.describe_placement() == "language model on Vulkan0, audio encoder on CPU"


def test_load_failure_includes_the_native_message(monkeypatch: pytest.MonkeyPatch, library_file: Path) -> None:
    library, _ = make_library(monkeypatch, library_file, load_code=1)

    with pytest.raises(MossError, match="native failure"):
        library.load("lm", "aud", require_gpu=False)


def test_yes_probability_returns_the_native_value(monkeypatch: pytest.MonkeyPatch, library_file: Path) -> None:
    library, native = make_library(monkeypatch, library_file, probability=0.8125)

    assert library.yes_probability(Path("clips/song.wav"), "question") == 0.8125
    assert native.moss_yes_probability.calls[0][:2] == (str(Path("clips/song.wav")).encode(), b"question")


def test_yes_probability_failure_names_the_clip_and_the_native_message(monkeypatch: pytest.MonkeyPatch, library_file: Path) -> None:
    library, _ = make_library(monkeypatch, library_file, score_code=1)

    with pytest.raises(MossError, match=r"song\.wav.*native failure"):
        library.yes_probability(Path("clips/song.wav"), "question")
