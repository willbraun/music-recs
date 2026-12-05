// C API for scoring a clip with the MOSS-Music GGUF models: P(YES) for a question.
// Load once, score many clips, unload. All functions return 0 on success and a
// nonzero code on failure; moss_last_error() describes the most recent failure.
#pragma once

#ifdef _WIN32
#    define MOSS_API extern "C" __declspec(dllexport)
#else
#    define MOSS_API extern "C" __attribute__((visibility("default")))
#endif

// Loads the language model and the audio tower. Calling it twice without unloading is an error.
MOSS_API int moss_load(const char * lm_path, const char * aud_path);

// audio_path must be a WAV file. P(YES) is softmax over the YES and NO logits at the answer position.
MOSS_API int moss_yes_probability(const char * audio_path, const char * question, double * out_p_yes);

// Seconds spent in the last call: [0] mel + audio encoder, [1] language model pass.
MOSS_API void moss_last_timings(double * out_seconds_pair);

// Name of the backend in use ("Metal", "Vulkan0", "CPU", ...), valid while loaded.
MOSS_API const char * moss_backend_name(void);

MOSS_API void moss_unload(void);

MOSS_API const char * moss_last_error(void);
