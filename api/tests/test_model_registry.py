import model_registry
import pytest


def test_backend_follows_the_platform(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(model_registry.BACKEND_ENV, raising=False)

    monkeypatch.setattr(model_registry.sys, "platform", "darwin")
    assert model_registry.get_backend() == "mlx"

    monkeypatch.setattr(model_registry.sys, "platform", "win32")
    assert model_registry.get_backend() == "gguf"


def test_backend_can_be_overridden_by_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(model_registry.sys, "platform", "darwin")
    monkeypatch.setenv(model_registry.BACKEND_ENV, "gguf")
    assert model_registry.get_backend() == "gguf"

    monkeypatch.setenv(model_registry.BACKEND_ENV, "")
    assert model_registry.get_backend() == "mlx"


def test_an_unknown_backend_override_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(model_registry.BACKEND_ENV, "cuda")

    with pytest.raises(ValueError, match=model_registry.BACKEND_ENV):
        model_registry.get_backend()


@pytest.mark.parametrize("backend", model_registry.BACKENDS)
def test_each_backend_has_one_query_and_one_analysis_model(monkeypatch: pytest.MonkeyPatch, backend: str) -> None:
    monkeypatch.setenv(model_registry.BACKEND_ENV, backend)

    specs = model_registry.get_model_specs()

    assert [spec.role for spec in specs] == ["query", "analysis"]
    assert model_registry.get_model_spec("query") is specs[0]
    assert model_registry.get_model_spec("analysis") is specs[1]
    for spec in specs:
        assert spec.url == f"https://huggingface.co/{spec.repo_id}"
        assert spec.name and spec.purpose and spec.quantization


def test_mlx_specs_keep_the_ids_of_existing_caches(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(model_registry.BACKEND_ENV, "mlx")

    assert [spec.id for spec in model_registry.get_model_specs()] == [
        "Qwen/Qwen3-8B-MLX-4bit",
        "FractalSurfer/MOSS-Music-8B-Instruct-mlx-5bit",
    ]
    assert all(spec.files is None for spec in model_registry.get_model_specs())


def test_gguf_specs_list_their_files_so_other_quantizations_are_not_downloaded(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(model_registry.BACKEND_ENV, "gguf")

    files_by_id = {spec.id: spec.files for spec in model_registry.get_model_specs()}

    assert files_by_id == {
        "Qwen/Qwen3-8B-GGUF": ("Qwen3-8B-Q4_K_M.gguf",),
        "scragnog/MOSS-Music-8B-Instruct-GGUF": ("moss-lm-q8_0.gguf", "moss-aud-f16.gguf"),
    }


def test_find_model_spec_only_knows_the_current_backends_models(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(model_registry.BACKEND_ENV, "gguf")

    assert model_registry.find_model_spec("Qwen/Qwen3-8B-GGUF") is model_registry.get_model_spec("query")
    assert model_registry.find_model_spec("Qwen/Qwen3-8B-MLX-4bit") is None
