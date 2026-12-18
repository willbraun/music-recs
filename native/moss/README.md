# MOSS scoring library

A small native library that returns P(YES) for an audio clip and a question, using the MOSS-Music GGUF models. The API loads it through ctypes (`api/inference/moss_library.py`) on the GGUF backend (Windows). It is built on HOT-Step CPP's headers (see `THIRD_PARTY.md`).

## Files
- `moss_scorer.h`, `moss_scorer.cpp`: the C API (`moss_load`, `moss_yes_probability`, `moss_unload`, and status calls).
- `CMakeLists.txt`: builds one shared library with ggml linked statically. Only the CPU and Vulkan backends are vendored.
- `score_clips.py`: loads a built library, scores clips and compares them with a reference. It generates synthetic clips, so no copyrighted audio is stored.
- `reference_mac_metal.json`: P(YES) for the synthetic clips measured on an Apple M2 Pro (Metal).
- `third_party/`: vendored code.

## Build
```
cmake -S native/moss -B native/moss/build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build native/moss/build
```
This is a CPU build, which also works on a Mac for development. A GPU build adds `-DGGML_VULKAN=ON` and needs the Vulkan SDK (on a Mac, `brew install vulkan-headers vulkan-loader molten-vk shaderc spirv-headers spirv-tools` and run with `VK_ICD_FILENAMES` pointing at MoltenVK's `MoltenVK_icd.json`; MoltenVK is a development aid, not a Windows driver). On Windows, `scripts/build-native.ps1` builds this library and llama-cpp-python together with the flags the spike used: MSVC cannot use `GGML_NATIVE`, so it sets `-DGGML_NATIVE=OFF -DGGML_AVX2=ON -DGGML_FMA=ON -DGGML_F16C=ON -DGGML_OPENMP=OFF`, and the static MSVC runtime (`-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreaded`) avoids the VC++ redistributable.

The API looks for the library at `native/moss/build/` in development, or in the bundle when frozen; `MUSIC_RECS_MOSS_LIBRARY` overrides the path.

## Check a build
```
python native/moss/score_clips.py --lib-dir native/moss/build \
  --lm moss-lm-q8_0.gguf --aud moss-aud-f16.gguf \
  --reference native/moss/reference_mac_metal.json
```
Add `--require-gpu` to fail instead of running on the CPU. The input must be a WAV file (the app already produces WAV clips). CPU results differ from Metal by a few hundredths in P(YES); the CPU build on a Mac gave 0.131 against 0.149 for `synthetic-a`.

## Devices
`moss_load` takes the best device ggml finds and places the two models by the GPU's free memory, best first:
1. both on the GPU;
2. the audio encoder (about 1.6 GB, a few seconds per clip on the CPU) on the CPU and the language model (about 8.3 GB) on the GPU;
3. both on the CPU, which is slow (minutes per clip).

A placement that looked like it fit but fails to allocate falls through to the next one. With `require_gpu` set, option 3 is not allowed: a machine without a usable GPU gets `MOSS_ERROR_NO_GPU`, and one whose GPU cannot hold the language model gets `MOSS_ERROR_GPU_MEMORY`. Without it, a machine that cannot fit the models even in system memory gets `MOSS_ERROR_MEMORY`. The API passes `require_gpu=0`, so a machine without a usable GPU runs on the CPU and the API warns in the run stream. `moss_gpu_available` answers "can a GPU start" without loading anything, so the API can refuse before downloading 15 GB of models. `moss_backend_name` and `moss_encoder_backend_name` report where each part ended up.

The memory the library budgets beyond the weights (`LM_WORKING_BYTES`, `ENCODER_WORKING_BYTES` in `moss_scorer.cpp`) are estimates to tune on real GPUs. `MOSS_GPU_MEMORY_LIMIT_MB` caps the free memory the library sees, to try the placements on a larger card.

## Limits
- WAV input only.
- Placement is per model. The language model's own layers are not split between GPU and CPU: HOT-Step's graph code runs on one device, and splitting it would mean editing the vendored headers.
