from pathlib import Path

import pytest

mx = pytest.importorskip("mlx.core")
mlx_backend = pytest.importorskip("inference.mlx_backend")


class _FakeProcessor:
    def __init__(self) -> None:
        self.call = None

    def __call__(self, *, text, audio):
        self.call = {"text": text, "audio": audio}
        return "processed"


class _FakeModel:
    def __init__(self, yes_logit: float, no_logit: float) -> None:
        logits = [0.0] * 10
        logits[1], logits[2] = yes_logit, no_logit
        self._logits = mx.array([[logits]])
        self.processor = _FakeProcessor()

    def _ensure_processor(self) -> _FakeProcessor:
        return self.processor

    def _build_prompt_embeddings(self, processed):
        assert processed == "processed"
        return mx.zeros(1, dtype=mx.int32), mx.zeros((1, 1, 1)), None, 1

    def __call__(self, _ids, **_kwargs):
        return self._logits


def _make_audio_model(yes_logit: float, no_logit: float) -> tuple[object, _FakeProcessor]:
    fake = _FakeModel(yes_logit, no_logit)
    model = mlx_backend.MlxAudioModel("org/model")
    model._model = fake
    model._answer_token_ids = (1, 2)
    return model, fake.processor


def test_audio_model_returns_the_softmax_of_the_yes_and_no_logits() -> None:
    model, _ = _make_audio_model(yes_logit=2.0, no_logit=0.0)

    assert model.yes_probability(Path("clip.wav"), "question") == pytest.approx(0.8808, abs=1e-4)


def test_audio_model_passes_the_question_and_clip_to_the_processor() -> None:
    model, processor = _make_audio_model(yes_logit=1.0, no_logit=0.0)

    model.yes_probability(Path("clip.wav"), "my question")

    assert processor.call == {"text": "my question", "audio": "clip.wav"}


def test_audio_model_loads_the_weights_again_after_unloading(monkeypatch: pytest.MonkeyPatch) -> None:
    loaded: list[str] = []
    monkeypatch.setattr(mlx_backend, "load_audio_model", lambda model_id: loaded.append(model_id) or object())
    model = mlx_backend.MlxAudioModel("org/model")

    model._load()
    model._load()
    model.unload()
    model._load()

    assert loaded == ["org/model", "org/model"]
