"""Drive the MOSS scorer library through ctypes: load once, score several clips, compare with a reference.

Uses generated synthetic clips by default, so it needs no copyrighted audio (CI has none). Pass --clips-dir
to score real WAV files instead.
"""

import argparse
import ctypes
import json
import math
import os
import random
import struct
import sys
import time
import wave
from pathlib import Path

QUESTION = (
    "You are an expert music recommender. Evaluate whether you would recommend the given song to me based on my "
    'musical taste. My taste is: {"liked_genres":["Indie Rock","Psychedelic","Synthpop"],"liked_artists":[],'
    '"disliked_genres":["Country","Children\'s"],"disliked_artists":[],"notes":""}\n\n'
    "Say YES if the song fits my taste or is a clear neighbor of it.\n\n"
    "Respond with exactly one word: YES or NO (YES only if I would like this song)."
)

SYNTHETIC_CLIPS = {
    "synthetic-a": {"seed": 1, "tempo": 120, "chords": [(220.0, 277.2, 329.6), (174.6, 220.0, 261.6), (196.0, 246.9, 293.7), (220.0, 277.2, 329.6)]},
    "synthetic-b": {"seed": 2, "tempo": 90, "chords": [(130.8, 164.8, 196.0), (146.8, 185.0, 220.0), (110.0, 138.6, 164.8), (123.5, 155.6, 185.0)]},
    "synthetic-c": {"seed": 3, "tempo": 150, "chords": [(261.6, 329.6, 392.0), (233.1, 293.7, 349.2), (220.0, 261.6, 329.6), (196.0, 246.9, 293.7)]},
}
SAMPLE_RATE = 44100
CLIP_SECONDS = 45


def make_synthetic_clip(path: Path, seed: int, tempo: int, chords: list[tuple[float, float, float]]) -> None:
    """A chord progression with a kick-like pulse and light noise; deterministic for a given seed."""
    generator = random.Random(seed)
    beat_seconds = 60.0 / tempo
    frames = bytearray()
    for index in range(SAMPLE_RATE * CLIP_SECONDS):
        seconds = index / SAMPLE_RATE
        chord = chords[int(seconds / (beat_seconds * 4)) % len(chords)]
        beat_phase = (seconds % beat_seconds) / beat_seconds
        envelope = math.exp(-4.0 * beat_phase)
        tone = sum(math.sin(2 * math.pi * frequency * seconds) for frequency in chord) / len(chord)
        kick = math.sin(2 * math.pi * 55.0 * seconds) * math.exp(-12.0 * beat_phase)
        left = 0.45 * tone * (0.5 + 0.5 * envelope) + 0.35 * kick + 0.02 * (generator.random() - 0.5)
        right = 0.4 * tone * (0.5 + 0.5 * envelope) + 0.35 * kick + 0.02 * (generator.random() - 0.5)
        frames += struct.pack("<hh", int(max(-1, min(1, left)) * 32767), int(max(-1, min(1, right)) * 32767))
    with wave.open(str(path), "wb") as writer:
        writer.setnchannels(2)
        writer.setsampwidth(2)
        writer.setframerate(SAMPLE_RATE)
        writer.writeframes(bytes(frames))


def find_library(directory: Path) -> Path:
    for name in ("moss_scorer.dll", "libmoss_scorer.dll", "libmoss_scorer.dylib", "libmoss_scorer.so"):
        candidate = directory / name
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"no moss_scorer library in {directory}")


def peak_memory_gb() -> float | None:
    try:
        import psutil

        info = psutil.Process().memory_info()
        peak = getattr(info, "peak_wset", None) or getattr(info, "rss", 0)
        return peak / 1e9
    except Exception:
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lib-dir", type=Path, required=True)
    parser.add_argument("--lm", type=Path, required=True)
    parser.add_argument("--aud", type=Path, required=True)
    parser.add_argument("--work-dir", type=Path, default=Path("clips"))
    parser.add_argument("--clips-dir", type=Path, help="score every WAV in this folder instead of synthetic clips")
    parser.add_argument("--count", type=int, default=0, help="score only the first N clips (0 = all)")
    parser.add_argument("--reference", type=Path, help="JSON of clip name -> P(YES) to compare with")
    parser.add_argument("--tolerance", type=float, default=0.1, help="largest allowed |P(YES) - reference|")
    parser.add_argument("--write-results", type=Path, help="write the measured P(YES) values here as JSON")
    parser.add_argument("--question-file", type=Path, help="read the question from this file instead of the built-in one")
    parser.add_argument("--require-gpu", action="store_true", help="fail instead of running on the CPU when no GPU is usable")
    arguments = parser.parse_args()
    question = arguments.question_file.read_text() if arguments.question_file else QUESTION

    if arguments.clips_dir:
        clips = sorted(arguments.clips_dir.glob("*.wav"))
    else:
        arguments.work_dir.mkdir(parents=True, exist_ok=True)
        clips = []
        for name, spec in SYNTHETIC_CLIPS.items():
            path = arguments.work_dir / f"{name}.wav"
            if not path.exists():
                started = time.time()
                make_synthetic_clip(path, **spec)
                print(f"generated {path.name} in {time.time() - started:.1f}s", flush=True)
            clips.append(path)
    if arguments.count:
        clips = clips[: arguments.count]

    library_path = find_library(arguments.lib_dir)
    if sys.platform == "win32":
        os.add_dll_directory(str(arguments.lib_dir.resolve()))
    library = ctypes.CDLL(str(library_path.resolve()))
    library.moss_load.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_int]
    library.moss_yes_probability.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_double)]
    library.moss_last_error.restype = ctypes.c_char_p
    library.moss_backend_name.restype = ctypes.c_char_p
    library.moss_encoder_backend_name.restype = ctypes.c_char_p
    library.moss_last_timings.argtypes = [ctypes.POINTER(ctypes.c_double)]

    started = time.time()
    if library.moss_load(str(arguments.lm).encode(), str(arguments.aud).encode(), int(arguments.require_gpu)) != 0:
        print("LOAD FAILED:", library.moss_last_error().decode())
        return 2
    load_seconds = time.time() - started
    print(
        f"loaded in {load_seconds:.1f}s: language model on {library.moss_backend_name().decode()}, "
        f"audio encoder on {library.moss_encoder_backend_name().decode()}",
        flush=True,
    )

    reference = json.loads(arguments.reference.read_text()) if arguments.reference else {}
    results: dict[str, dict] = {}
    worst = 0.0
    for clip in clips:
        probability = ctypes.c_double()
        started = time.time()
        if library.moss_yes_probability(str(clip).encode(), question.encode(), ctypes.byref(probability)) != 0:
            print(f"SCORE FAILED for {clip.name}:", library.moss_last_error().decode())
            return 3
        total = time.time() - started
        timings = (ctypes.c_double * 2)()
        library.moss_last_timings(timings)
        results[clip.stem] = {"p_yes": probability.value, "seconds": total, "encode_seconds": timings[0], "lm_seconds": timings[1]}
        line = f"{clip.stem}: p_yes={probability.value:.4f} total={total:.1f}s (encode {timings[0]:.1f}s, language model {timings[1]:.1f}s)"
        if clip.stem in reference:
            difference = abs(probability.value - reference[clip.stem])
            worst = max(worst, difference)
            line += f" reference={reference[clip.stem]:.4f} diff={difference:.4f}"
        print(line, flush=True)

    memory = peak_memory_gb()
    print(f"peak memory: {memory:.1f} GB" if memory else "peak memory: unavailable")
    library.moss_unload()
    if arguments.write_results:
        arguments.write_results.write_text(json.dumps({"load_seconds": load_seconds, "clips": results}, indent=2))
    if reference and worst > arguments.tolerance:
        print(f"MISMATCH: worst difference {worst:.4f} exceeds {arguments.tolerance}")
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main())
