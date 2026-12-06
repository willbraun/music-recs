import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
from inference import gguf_backend

QWEN_ID = "Qwen/Qwen3-8B-GGUF"


class FakeLlama:
    instances: list["FakeLlama"] = []
    # The most GPU layers the fake "GPU" can hold; None holds them all. -1 means every layer.
    max_gpu_layers: int | None = None
    attempted_layers: list[int] = []

    def __init__(self, **kwargs) -> None:
        layers = kwargs["n_gpu_layers"]
        FakeLlama.attempted_layers.append(layers)
        if FakeLlama.max_gpu_layers is not None and (layers == -1 or layers > FakeLlama.max_gpu_layers):
            raise ValueError("Failed to load model from file")
        self.kwargs = kwargs
        self.completions: list[dict] = []
        self.is_closed = False
        FakeLlama.instances.append(self)

    def create_completion(self, prompt: str, **kwargs) -> dict:
        self.completions.append({"prompt": prompt, **kwargs})
        return {"choices": [{"text": '["Flume"]'}]}

    def close(self) -> None:
        self.is_closed = True


@pytest.fixture(autouse=True)
def fake_llama_cpp(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeLlama.instances = []
    FakeLlama.attempted_layers = []
    FakeLlama.max_gpu_layers = None
    module = ModuleType("llama_cpp")
    module.Llama = FakeLlama
    module.llama_supports_gpu_offload = lambda: True
    monkeypatch.setitem(sys.modules, "llama_cpp", module)
    monkeypatch.setenv("MUSIC_RECS_BACKEND", "gguf")
    monkeypatch.delenv(gguf_backend.ALLOW_CPU_ENV, raising=False)
    monkeypatch.setattr(
        gguf_backend, "get_model_file_paths", lambda model_id: {"Qwen3-8B-Q4_K_M.gguf": f"/cache/{model_id}/Qwen3-8B-Q4_K_M.gguf"}
    )
    monkeypatch.setattr(gguf_backend, "_resident", None)


def test_query_model_offloads_every_layer_when_they_fit() -> None:
    gguf_backend.GgufQueryModel(QWEN_ID).generate("one", max_tokens=8, temperature=0.5)

    assert FakeLlama.attempted_layers == [-1]


def test_query_model_offloads_fewer_layers_when_gpu_memory_is_short() -> None:
    FakeLlama.max_gpu_layers = 16

    gguf_backend.GgufQueryModel(QWEN_ID).generate("one", max_tokens=8, temperature=0.5)

    assert FakeLlama.attempted_layers == [-1, 24, 16]
    assert FakeLlama.instances[0].kwargs["n_gpu_layers"] == 16


def test_query_model_falls_back_to_the_cpu_and_reports_when_nothing_loads() -> None:
    FakeLlama.max_gpu_layers = 0
    gguf_backend.GgufQueryModel(QWEN_ID).generate("one", max_tokens=8, temperature=0.5)
    assert FakeLlama.attempted_layers == [-1, 24, 16, 8, 0]

    FakeLlama.max_gpu_layers = -5
    with pytest.raises(RuntimeError, match="Could not load the query model"):
        gguf_backend.GgufQueryModel(QWEN_ID).generate("one", max_tokens=8, temperature=0.5)


class FakeProbeLibrary:
    def __init__(self, path, has_gpu: bool = True) -> None:
        self.has_gpu = has_gpu

    def is_gpu_available(self) -> bool:
        return self.has_gpu


def test_check_gpu_passes_when_a_gpu_can_start(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gguf_backend, "MossLibrary", FakeProbeLibrary)
    monkeypatch.setattr(gguf_backend, "get_moss_library_path", lambda: "/bundle/moss_scorer.dll")

    gguf_backend.check_gpu()


def test_check_gpu_rejects_a_computer_without_a_gpu_unless_the_cpu_is_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gguf_backend, "MossLibrary", lambda path: FakeProbeLibrary(path, has_gpu=False))
    monkeypatch.setattr(gguf_backend, "get_moss_library_path", lambda: "/bundle/moss_scorer.dll")

    with pytest.raises(gguf_backend.GpuNotAvailableError, match="Vulkan"):
        gguf_backend.check_gpu()

    monkeypatch.setenv(gguf_backend.ALLOW_CPU_ENV, "1")
    gguf_backend.check_gpu()


def test_check_gpu_rejects_a_query_model_library_built_without_gpu_support(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gguf_backend, "MossLibrary", FakeProbeLibrary)
    monkeypatch.setattr(gguf_backend, "get_moss_library_path", lambda: "/bundle/moss_scorer.dll")
    monkeypatch.setattr(sys.modules["llama_cpp"], "llama_supports_gpu_offload", lambda: False)

    with pytest.raises(RuntimeError, match="no GPU support"):
        gguf_backend.check_gpu()


def test_query_model_loads_the_listed_file_on_the_first_prompt_only() -> None:
    model = gguf_backend.GgufQueryModel(QWEN_ID)
    assert FakeLlama.instances == []

    model.generate("one", max_tokens=8, temperature=0.5)
    model.generate("two", max_tokens=8, temperature=0.5)

    assert len(FakeLlama.instances) == 1
    assert FakeLlama.instances[0].kwargs["model_path"] == f"/cache/{QWEN_ID}/Qwen3-8B-Q4_K_M.gguf"


def test_query_model_prompts_as_a_user_turn_with_thinking_off() -> None:
    model = gguf_backend.GgufQueryModel(QWEN_ID)

    text = model.generate("Write queries.", max_tokens=48, temperature=0.9)

    assert text == '["Flume"]'
    assert FakeLlama.instances[0].completions == [
        {
            "prompt": "<|im_start|>user\nWrite queries.<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n",
            "max_tokens": 48,
            "temperature": 0.9,
            "stop": ["<|im_end|>"],
        }
    ]


def test_query_model_closes_its_weights_and_loads_again_after_unloading() -> None:
    model = gguf_backend.GgufQueryModel(QWEN_ID)
    model.generate("one", max_tokens=8, temperature=0.5)

    model.unload()
    model.unload()
    model.generate("two", max_tokens=8, temperature=0.5)

    assert [llama.is_closed for llama in FakeLlama.instances] == [True, False]


def test_loading_a_model_unloads_the_one_resident() -> None:
    other = SimpleNamespace(unloaded=False, unload=lambda: setattr(other, "unloaded", True))
    gguf_backend._take_residency(other)
    model = gguf_backend.GgufQueryModel(QWEN_ID)

    model.generate("one", max_tokens=8, temperature=0.5)

    assert other.unloaded is True
    assert gguf_backend._resident is model
    model.unload()
    assert gguf_backend._resident is None


MOSS_ID = "scragnog/MOSS-Music-8B-Instruct-GGUF"


class FakeMossLibrary:
    instances: list["FakeMossLibrary"] = []

    def __init__(self, path) -> None:
        self.path = path
        self.load_calls: list[tuple] = []
        self.is_unloaded = False
        FakeMossLibrary.instances.append(self)

    def load(self, language_model_path: str, audio_encoder_path: str, require_gpu: bool) -> None:
        self.load_calls.append((language_model_path, audio_encoder_path, require_gpu))

    def yes_probability(self, audio_path, question: str) -> float:
        return 0.75

    def describe_placement(self) -> str:
        return "language model on Vulkan0, audio encoder on CPU"

    def unload(self) -> None:
        self.is_unloaded = True


@pytest.fixture
def fake_moss(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeMossLibrary.instances = []
    monkeypatch.setattr(gguf_backend, "MossLibrary", FakeMossLibrary)
    monkeypatch.setattr(gguf_backend, "get_moss_library_path", lambda: "/bundle/moss_scorer.dll")
    monkeypatch.setattr(
        gguf_backend,
        "get_model_file_paths",
        lambda model_id: {
            "Qwen3-8B-Q4_K_M.gguf": "/cache/qwen.gguf",
            "moss-lm-q8_0.gguf": "/cache/lm.gguf",
            "moss-aud-f16.gguf": "/cache/aud.gguf",
        },
    )
    monkeypatch.delenv(gguf_backend.ALLOW_CPU_ENV, raising=False)


@pytest.mark.usefixtures("fake_moss")
def test_audio_model_loads_both_files_once_and_requires_a_gpu() -> None:
    model = gguf_backend.MossAudioModel(MOSS_ID)

    assert model.yes_probability(Path("a.wav"), "question") == 0.75
    model.yes_probability(Path("b.wav"), "question")

    assert len(FakeMossLibrary.instances) == 1
    assert FakeMossLibrary.instances[0].path == "/bundle/moss_scorer.dll"
    assert FakeMossLibrary.instances[0].load_calls == [("/cache/lm.gguf", "/cache/aud.gguf", True)]


@pytest.mark.usefixtures("fake_moss")
def test_audio_model_runs_on_the_cpu_only_when_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(gguf_backend.ALLOW_CPU_ENV, "1")

    gguf_backend.MossAudioModel(MOSS_ID).yes_probability(Path("a.wav"), "question")

    assert FakeMossLibrary.instances[0].load_calls[0][2] is False


@pytest.mark.usefixtures("fake_moss")
def test_audio_model_unloads_the_library_and_loads_it_again_on_next_use() -> None:
    model = gguf_backend.MossAudioModel(MOSS_ID)
    model.yes_probability(Path("a.wav"), "question")

    model.unload()
    model.unload()
    model.yes_probability(Path("b.wav"), "question")

    assert [library.is_unloaded for library in FakeMossLibrary.instances] == [True, False]


@pytest.mark.usefixtures("fake_moss")
def test_loading_the_audio_model_unloads_the_query_model() -> None:
    query_model = gguf_backend.GgufQueryModel(QWEN_ID)
    query_model.generate("one", max_tokens=8, temperature=0.5)

    gguf_backend.MossAudioModel(MOSS_ID).yes_probability(Path("a.wav"), "question")

    assert FakeLlama.instances[0].is_closed is True


def test_check_native_libraries_reports_both_libraries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gguf_backend, "MossLibrary", FakeProbeLibrary)
    monkeypatch.setattr(gguf_backend, "get_moss_library_path", lambda: "/bundle/moss_scorer.dll")

    summary = gguf_backend.check_native_libraries()

    assert "/bundle/moss_scorer.dll" in summary
    assert "GPU available: True" in summary
    assert "GPU offload: True" in summary
