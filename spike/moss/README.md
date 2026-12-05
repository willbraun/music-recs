# MOSS GGUF scorer spike

A small native library that returns P(YES) for an audio clip and a question, using the MOSS-Music GGUF models. It exists to prove the Windows approach in `plan.md` before the app depends on it. It is not part of the app build.

## Files
- `moss_scorer.h`, `moss_scorer.cpp`: the C API (`moss_load`, `moss_yes_probability`, `moss_unload`) built on HOT-Step CPP's engine headers.
- `CMakeLists.txt`: builds one shared library with ggml linked statically. Backends are chosen with the usual ggml flags (`-DGGML_METAL=ON`, `-DGGML_VULKAN=ON`).
- `score_clips.py`: loads the library through ctypes, scores clips, and compares with a reference. Generates synthetic clips, so no copyrighted audio is stored.
- `reference_mac_metal.json`: P(YES) for the synthetic clips measured on an Apple M2 Pro (Metal).
- `../../.github/workflows/spike-moss-windows.yml`: builds and runs this on a `windows-2025` runner, CPU only.

## Third-party code and licences
- HOT-Step CPP, MIT, pinned at `92d56fd59b66b621ca106c4382b6988e5bed8340` (its `engine/ggml` submodule is the HOT-ggml fork). Cloned at build time, not copied into this repo.
- Weights: `scragnog/MOSS-Music-8B-Instruct-GGUF` (Apache 2.0), `moss-lm-q8_0.gguf` and `moss-aud-f16.gguf`.

## Build and run on a Mac
```
cmake -S spike/moss -B build -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DHOT_STEP_ENGINE=<HOT-Step-CPP>/engine -DGGML_METAL=ON -DGGML_METAL_EMBED_LIBRARY=ON -DGGML_BACKEND_DL=OFF
cmake --build build
python spike/moss/score_clips.py --lib-dir build --lm moss-lm-q8_0.gguf --aud moss-aud-f16.gguf \
  --reference spike/moss/reference_mac_metal.json
```
`<HOT-Step-CPP>` needs its `engine/ggml` submodule initialised. The input must be a WAV file.

## Known limits
- WAV input only; the app already produces WAV clips.
- HOT-Step's `backend_init` calls `exit(1)` when no backend can start. A shipped library must not do that, so this needs replacing before it goes in the app.
