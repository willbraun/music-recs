import gc
from pathlib import Path

import mlx.core as mx
from mlx_audio.stt import load as load_audio_model
from mlx_lm import generate, load
from mlx_lm.sample_utils import make_sampler


class MlxQueryModel:
    def __init__(self, model_id: str) -> None:
        self._model_id = model_id
        self._loaded = None

    def generate(self, prompt: str, max_tokens: int, temperature: float) -> str:
        if self._loaded is None:
            self._loaded = load(self._model_id)
        model, tokenizer = self._loaded
        # Thinking is off so the token budget goes to the answer, not to a reasoning preamble.
        chat_prompt = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}], add_generation_prompt=True, enable_thinking=False
        )
        return generate(model, tokenizer, chat_prompt, max_tokens=max_tokens, sampler=make_sampler(temp=temperature))

    def unload(self) -> None:
        self._loaded = None
        gc.collect()
        mx.clear_cache()


class MlxAudioModel:
    def __init__(self, model_id: str) -> None:
        self._model_id = model_id
        self._model = None
        self._answer_token_ids: tuple[int, int] | None = None

    def _load(self):
        if self._model is None:
            self._model = load_audio_model(self._model_id)
        return self._model

    def _get_answer_token_ids(self) -> tuple[int, int]:
        if self._answer_token_ids is None:
            tokenizer = self._load()._ensure_processor().tokenizer
            yes_id, no_id = (tokenizer.encode(word, add_special_tokens=False)[0] for word in ("YES", "NO"))
            self._answer_token_ids = (yes_id, no_id)
        return self._answer_token_ids

    def yes_probability(self, audio_path: Path, question: str) -> float:
        model = self._load()
        processed = model._ensure_processor()(text=question, audio=str(audio_path))
        # mlx-audio only exposes sampled text, so the prompt is run through the model directly to read the logits.
        prompt_ids, embeddings, deepstack, _ = model._build_prompt_embeddings(processed)
        next_token_logits = model(prompt_ids[None], input_embeddings=embeddings, deepstack_embeddings=deepstack)[0, -1]
        yes_id, no_id = self._get_answer_token_ids()
        return mx.softmax(next_token_logits[mx.array([yes_id, no_id])].astype(mx.float32))[0].item()

    def unload(self) -> None:
        self._model = None
        self._answer_token_ids = None
        gc.collect()
        mx.clear_cache()
