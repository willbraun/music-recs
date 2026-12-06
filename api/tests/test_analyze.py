from pathlib import Path

import analyze
import pytest


@pytest.mark.parametrize(
    ("exploration", "expected"),
    [
        (0, analyze.STRICT_GUIDANCE),
        (33, analyze.STRICT_GUIDANCE),
        (34, analyze.BALANCED_GUIDANCE),
        (66, analyze.BALANCED_GUIDANCE),
        (67, analyze.OPEN_GUIDANCE),
        (100, analyze.OPEN_GUIDANCE),
    ],
)
def test_pick_guidance_by_exploration_level(exploration: int, expected: str) -> None:
    assert analyze._pick_guidance(exploration) == expected


class _FakeAudioModel:
    def __init__(self, yes_probability: float) -> None:
        self._yes_probability = yes_probability
        self.call = None

    def yes_probability(self, audio_path: Path, question: str) -> float:
        self.call = {"audio_path": audio_path, "question": question}
        return self._yes_probability


def _stub_model(monkeypatch: pytest.MonkeyPatch, yes_probability: float) -> _FakeAudioModel:
    model = _FakeAudioModel(yes_probability)
    monkeypatch.setattr(analyze, "get_audio_model", lambda: model)
    return model


def test_analyze_reports_yes_with_confidence(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_model(monkeypatch, yes_probability=0.8808)

    verdict = analyze.analyze(Path("clip.wav"), "taste", 50)

    assert verdict.recommended is True
    assert verdict.confidence == pytest.approx(0.8808)


def test_analyze_reports_no_with_confidence(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_model(monkeypatch, yes_probability=0.1192)

    verdict = analyze.analyze(Path("clip.wav"), "taste", 50)

    assert verdict.recommended is False
    assert verdict.confidence == pytest.approx(0.8808)


def test_analyze_treats_an_even_probability_as_yes(monkeypatch: pytest.MonkeyPatch) -> None:
    _stub_model(monkeypatch, yes_probability=0.5)

    assert analyze.analyze(Path("clip.wav"), "taste", 50) == (True, 0.5)


def test_analyze_question_includes_taste_guidance_and_format_and_the_clip_is_passed(monkeypatch: pytest.MonkeyPatch) -> None:
    model = _stub_model(monkeypatch, yes_probability=0.7)

    analyze.analyze(Path("clip.wav"), "my taste", 0)

    assert model.call["question"] == f"{analyze.PROMPT} my taste\n\n{analyze.STRICT_GUIDANCE}\n\n{analyze.OUTPUT_FORMAT}"
    assert model.call["audio_path"] == Path("clip.wav")
