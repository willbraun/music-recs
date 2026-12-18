// C API for scoring a clip with the MOSS-Music GGUF models: P(YES) for a question.
// Load once, score many clips, unload. Functions return 0 on success and a nonzero code
// on failure; moss_last_error() describes the most recent failure.
#pragma once

#ifdef _WIN32
#    define MOSS_API extern "C" __declspec(dllexport)
#else
#    define MOSS_API extern "C" __attribute__((visibility("default")))
#endif

#define MOSS_ERROR 1
// moss_load found no usable GPU and was told to require one.
#define MOSS_ERROR_NO_GPU 2
// moss_load was told to require a GPU, and the models do not fit in its free memory.
#define MOSS_ERROR_GPU_MEMORY 3
// moss_load could not fit the models anywhere, including system memory on the CPU.
#define MOSS_ERROR_MEMORY 4

// Loads the language model and the audio tower onto the best device ggml finds.
// Placement, best first: both on the GPU; the audio tower on the CPU with the language model on the GPU (when the
// GPU is short on memory); both on the CPU. With require_gpu set, the CPU-only placement is not allowed, and a
// machine without a usable GPU gets MOSS_ERROR_NO_GPU, or MOSS_ERROR_GPU_MEMORY when the language model alone does not fit.
// Without it, MOSS_ERROR_MEMORY means even the CPU placement could not allocate.
// Calling it twice without unloading is an error.
MOSS_API int moss_load(const char * lm_path, const char * aud_path, int require_gpu);

// audio_path must be a WAV file. P(YES) is softmax over the YES and NO logits at the answer position.
MOSS_API int moss_yes_probability(const char * audio_path, const char * question, double * out_p_yes);

// Seconds spent in the last call: [0] mel + audio encoder, [1] language model pass.
MOSS_API void moss_last_timings(double * out_seconds_pair);

// Names of the devices in use ("Vulkan0", "CPU", ...) for the language model and for the audio tower, valid while loaded.
MOSS_API const char * moss_backend_name(void);
MOSS_API const char * moss_encoder_backend_name(void);

// 1 when the language model runs on a GPU, 0 on the CPU or when not loaded.
MOSS_API int moss_backend_is_gpu(void);

// 1 when ggml can start a GPU. Cheap enough to call before downloading models; works without anything loaded.
MOSS_API int moss_gpu_available(void);

MOSS_API void moss_unload(void);

MOSS_API const char * moss_last_error(void);
