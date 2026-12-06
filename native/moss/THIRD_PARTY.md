# Third-party code in `native/moss/third_party/`

All of it is MIT licensed. Each directory keeps its own `LICENSE`. The code is copied into this repo (not a submodule) so builds need no extra checkout, releases do not depend on another repo staying online, and we can edit the files. None of the files below has been edited; only unused files were left out.

## `hot-step/`: HOT-Step CPP

- Source: https://github.com/scragnog/HOT-Step-CPP, commit `92d56fd59b66b621ca106c4382b6988e5bed8340`, directory `engine/src/`.
- Copied unchanged: `moss/moss-encoder-graph.h`, `moss/moss-lm-graph.h`, `moss/moss-mel.h`, `moss/moss-model.h`, `bpe.h`, `gguf-weights.h`, `weight-ctx.h`, `audio-resample.h`, and the engine's `LICENSE`.
- Not used: `backend.h`. It calls `exit(1)` when no device starts, so `moss_scorer.cpp` has its own short backend setup that returns an error instead.

## `ggml/`: HOT-ggml (ggml fork used by HOT-Step CPP)

- Source: https://github.com/scragnog/HOT-ggml, commit `9a3939d487be7fb9a868537ebc8c970d461fa8f6` (the `engine/ggml` submodule of the commit above).
- Kept: `CMakeLists.txt`, `LICENSE`, `AUTHORS`, `cmake/`, `ggml.pc.in`, `include/`, and in `src/` the core files plus the CPU backend (`ggml-cpu/`) and the Vulkan backend (`ggml-vulkan/`).
- Removed: `docs/`, `examples/`, `tests/`, `scripts/`, `ci/`, `README.md`, `CONTRIBUTING.md`, `requirements.txt`, and the backends we do not build (BLAS, CANN, CUDA, ET, Hexagon, HIP, Metal, MUSA, OpenCL, OpenVINO, RPC, SYCL, VirtGPU, WebGPU, ZDNN, ZenDNN). `native/moss/CMakeLists.txt` switches those options off, so a CMake configure does not look for the removed directories.
- To add a backend later, copy its `src/ggml-<name>/` directory from the commit above and remove it from the options list in `CMakeLists.txt`.

## `yyjson/`: yyjson 0.12.0

- Source: https://github.com/ibireme/yyjson, the copy bundled in HOT-Step CPP at `engine/vendor/yyjson/` (`yyjson.c`, `yyjson.h`), plus the project's MIT `LICENSE`. `bpe.h` needs it to read the tokenizer data.

## Model weights

Not part of this repo: `scragnog/MOSS-Music-8B-Instruct-GGUF` (Apache 2.0), downloaded by the app from Hugging Face. See `api/model_registry.py`.
