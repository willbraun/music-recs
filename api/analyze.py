from pathlib import Path
from typing import NamedTuple

from inference import get_audio_model

PROMPT = "You are an expert music recommender. Evaluate whether you would recommend the given song to me based on my musical taste. My taste is:"
OUTPUT_FORMAT = "Respond with exactly one word: YES or NO (YES only if I would like this song)."

# Explicit exclusions in the taste stay hard NOs at every level.
STRICT_GUIDANCE = "Say YES only if the song closely fits my taste."
BALANCED_GUIDANCE = "Say YES if the song fits my taste or is a clear neighbor of it."
OPEN_GUIDANCE = (
    "Say YES if the song shares qualities I like (mood, energy, production, vocal style), "
    "even if its genre or artist is not listed. Explicit exclusions and language requirements still mean NO."
)


class Verdict(NamedTuple):
    recommended: bool
    confidence: float  # Probability of the chosen answer, 0.5 to 1.


def _pick_guidance(exploration: int) -> str:
    if exploration < 34:
        return STRICT_GUIDANCE
    if exploration < 67:
        return BALANCED_GUIDANCE
    return OPEN_GUIDANCE


def analyze(audio_path: Path, taste: str, exploration: int) -> Verdict:
    question = f"{PROMPT} {taste}\n\n{_pick_guidance(exploration)}\n\n{OUTPUT_FORMAT}"
    yes_probability = get_audio_model().yes_probability(audio_path, question)
    is_yes = yes_probability >= 0.5
    confidence = yes_probability if is_yes else 1 - yes_probability
    return Verdict(is_yes, confidence)
