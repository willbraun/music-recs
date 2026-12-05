// Spike prototype: score a clip with MOSS-Music GGUF using HOT-Step CPP's engine headers (MIT).
// The prompt and chunked encode mirror engine/tools/ace-caption.cpp at the pinned commit.
#include "moss_scorer.h"

// HOT-Step's headers rely on their includer for these (backend.h uses std::wstring on Windows without <string>).
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <functional>
#include <map>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>

#include "audio-resample.h"
#include "backend.h"
#include "bpe.h"
#include "moss/moss-encoder-graph.h"
#include "moss/moss-lm-graph.h"
#include "moss/moss-mel.h"
#include "moss/moss-model.h"
namespace {

struct Scorer {
    BackendPair      backend{};
    moss::AudioTower tower;
    moss::LmModel    lm;
    BPETokenizer     tok;
    int32_t          yes_id = -1;
    int32_t          no_id  = -1;
    bool             loaded = false;
};

Scorer      g_scorer;
std::string g_error;
double      g_timings[2] = { 0.0, 0.0 };

// The model was trained on 4 s encoder chunks; see the note in ace-caption.cpp.
constexpr int ENCODER_CHUNK_FRAMES = 400;
// Time markers are interleaved every 2 s; the model needs them (see ace-caption.cpp).
constexpr int TIME_MARKER_SECONDS = 2;
constexpr double MAX_CLIP_SECONDS = 60.0;

double now_seconds() {
    return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count();
}

int fail(const std::string & message, int code = 1) {
    g_error = message;
    fprintf(stderr, "[moss_scorer] %s\n", message.c_str());
    return code;
}

uint32_t read_u32(const unsigned char * bytes) {
    return (uint32_t) bytes[0] | ((uint32_t) bytes[1] << 8) | ((uint32_t) bytes[2] << 16) | ((uint32_t) bytes[3] << 24);
}

uint16_t read_u16(const unsigned char * bytes) {
    return (uint16_t) (bytes[0] | (bytes[1] << 8));
}

// Reads a PCM16/24/32 or float32 WAV, mixes the channels down to mono and resamples to 16 kHz.
bool read_wav_mono_16k(const std::string & path, std::vector<float> & pcm) {
    FILE * file = fopen(path.c_str(), "rb");
    if (!file) {
        g_error = "cannot open " + path;
        return false;
    }
    std::vector<unsigned char> bytes;
    unsigned char chunk[1 << 16];
    size_t count;
    while ((count = fread(chunk, 1, sizeof(chunk), file)) > 0) {
        bytes.insert(bytes.end(), chunk, chunk + count);
    }
    fclose(file);
    if (bytes.size() < 12 || memcmp(bytes.data(), "RIFF", 4) != 0 || memcmp(bytes.data() + 8, "WAVE", 4) != 0) {
        g_error = path + " is not a WAV file";
        return false;
    }

    uint16_t format_tag = 0, channels = 0, bits = 0;
    uint32_t sample_rate = 0;
    const unsigned char * data = nullptr;
    size_t data_size = 0;
    size_t position = 12;
    while (position + 8 <= bytes.size()) {
        const unsigned char * header = bytes.data() + position;
        size_t size = read_u32(header + 4);
        const unsigned char * body = header + 8;
        if (memcmp(header, "fmt ", 4) == 0 && size >= 16 && position + 8 + 16 <= bytes.size()) {
            format_tag = read_u16(body);
            channels = read_u16(body + 2);
            sample_rate = read_u32(body + 4);
            bits = read_u16(body + 14);
            if (format_tag == 0xFFFE && size >= 26) {
                format_tag = read_u16(body + 24);
            }
        } else if (memcmp(header, "data", 4) == 0) {
            data = body;
            data_size = std::min(size, bytes.size() - (position + 8));
            break;
        }
        position += 8 + size + (size & 1);
    }
    const bool is_float = format_tag == 3 && bits == 32;
    const bool is_int = format_tag == 1 && (bits == 16 || bits == 24 || bits == 32);
    if (!data || channels == 0 || sample_rate == 0 || !(is_float || is_int)) {
        g_error = path + ": unsupported WAV (need PCM 16/24/32-bit or float32)";
        return false;
    }

    const size_t bytes_per_sample = bits / 8;
    const size_t frames = data_size / (bytes_per_sample * channels);
    std::vector<float> mono(frames, 0.0f);
    for (size_t frame = 0; frame < frames; ++frame) {
        float sum = 0.0f;
        for (size_t channel = 0; channel < channels; ++channel) {
            const unsigned char * sample = data + (frame * channels + channel) * bytes_per_sample;
            float value;
            if (is_float) {
                memcpy(&value, sample, 4);
            } else if (bits == 16) {
                value = (int16_t) read_u16(sample) / 32768.0f;
            } else if (bits == 24) {
                int32_t raw = (int32_t) (sample[0] | (sample[1] << 8) | (sample[2] << 16));
                if (raw & 0x800000) raw |= ~0xFFFFFF;
                value = raw / 8388608.0f;
            } else {
                value = (int32_t) read_u32(sample) / 2147483648.0f;
            }
            sum += value;
        }
        mono[frame] = sum / (float) channels;
    }

    int resampled_count = (int) frames;
    float * resampled = audio_resample(mono.data(), (int) frames, (int) sample_rate, 16000, 1, &resampled_count);
    if (!resampled) {
        g_error = "resample failed for " + path;
        return false;
    }
    const size_t limit = (size_t) (MAX_CLIP_SECONDS * 16000.0);
    pcm.assign(resampled, resampled + std::min((size_t) resampled_count, limit));
    free(resampled);
    return !pcm.empty();
}

bool push_special(const std::string & name, std::vector<int32_t> & ids) {
    auto found = g_scorer.tok.vocab.find(name);
    if (found == g_scorer.tok.vocab.end()) {
        g_error = "tokenizer has no " + name;
        return false;
    }
    ids.push_back((int32_t) found->second);
    return true;
}

void push_text(const std::string & text, std::vector<int32_t> & ids) {
    for (int id : bpe_encode(&g_scorer.tok, text, false)) {
        ids.push_back((int32_t) id);
    }
}

// Mirrors processing_moss_music.py::_build_default_prompt, as ace-caption.cpp does.
bool build_prompt_ids(const std::string & question, int audio_tokens, std::vector<int32_t> & ids) {
    const auto & hp = g_scorer.tower.hp;
    bool ok = push_special("<|im_start|>", ids);
    push_text("system\nYou are a helpful assistant.", ids);
    ok = ok && push_special("<|im_end|>", ids);
    push_text("\n", ids);
    ok = ok && push_special("<|im_start|>", ids);
    push_text("user\n", ids);
    ids.push_back((int32_t) hp.audio_bos_id);

    const double tokens_per_second = (double) hp.tokens_per_second;
    const int tokens_per_marker = (int) (tokens_per_second * TIME_MARKER_SECONDS);
    const int total_seconds = (int) ((double) audio_tokens / tokens_per_second);
    int consumed = 0;
    for (int second = TIME_MARKER_SECONDS; second <= total_seconds; second += TIME_MARKER_SECONDS) {
        const int marker_position = (second / TIME_MARKER_SECONDS) * tokens_per_marker;
        for (int i = consumed; i < marker_position && i < audio_tokens; ++i) {
            ids.push_back((int32_t) hp.audio_token_id);
        }
        consumed = std::min(marker_position, audio_tokens);
        for (char digit : std::to_string(second)) {
            push_text(std::string(1, digit), ids);
        }
    }
    for (int i = consumed; i < audio_tokens; ++i) {
        ids.push_back((int32_t) hp.audio_token_id);
    }
    ids.push_back((int32_t) hp.audio_eos_id);
    push_text("\n" + question, ids);
    ok = ok && push_special("<|im_end|>", ids);
    push_text("\n", ids);
    ok = ok && push_special("<|im_start|>", ids);
    push_text("assistant\n", ids);
    return ok;
}

// Runs the audio tower in 4 s chunks, which is how the model was trained.
bool encode_clip(const std::vector<float> & pcm, moss::EncoderOutput & output) {
    const auto & hp = g_scorer.tower.hp;
    moss::MelParams params;
    params.sample_rate = (int) hp.sample_rate;
    params.n_fft = (int) hp.n_fft;
    params.hop_length = (int) hp.hop_length;
    params.n_mels = (int) hp.n_mels;

    int frames = 0;
    std::vector<float> mel = moss::log_mel(pcm.data(), pcm.size(), params, &frames);
    for (int offset = 0; offset < frames; offset += ENCODER_CHUNK_FRAMES) {
        const int length = std::min(ENCODER_CHUNK_FRAMES, frames - offset);
        std::vector<float> piece((size_t) params.n_mels * length);
        for (int mel_row = 0; mel_row < params.n_mels; ++mel_row) {
            memcpy(piece.data() + (size_t) mel_row * length, mel.data() + (size_t) mel_row * frames + offset,
                   sizeof(float) * (size_t) length);
        }
        moss::EncoderOutput part;
        if (!moss::moss_encode_audio(g_scorer.tower, piece.data(), params.n_mels, length, g_scorer.backend.backend, &part)) {
            g_error = "audio encoder failed";
            return false;
        }
        output.n_tokens += part.n_tokens;
        output.adapter_out.insert(output.adapter_out.end(), part.adapter_out.begin(), part.adapter_out.end());
        output.merger_out.resize(std::max(output.merger_out.size(), part.merger_out.size()));
        for (size_t merger = 0; merger < part.merger_out.size(); ++merger) {
            output.merger_out[merger].insert(output.merger_out[merger].end(), part.merger_out[merger].begin(),
                                             part.merger_out[merger].end());
        }
    }
    return output.n_tokens > 0;
}

}  // namespace

MOSS_API int moss_load(const char * lm_path, const char * aud_path) {
    if (g_scorer.loaded) return fail("already loaded; call moss_unload first");
    if (!lm_path || !aud_path) return fail("null model path");
    g_scorer.backend = backend_init("MOSS");
    if (!g_scorer.backend.backend) return fail("no ggml backend available");

    const bool loaded = moss::moss_load_audio_tower(&g_scorer.tower, aud_path, g_scorer.backend.backend) &&
                        moss::moss_load_lm(&g_scorer.lm, lm_path, g_scorer.backend.backend) &&
                        load_bpe_from_gguf(&g_scorer.tok, lm_path);
    if (!loaded) {
        moss::moss_free_lm(&g_scorer.lm);
        moss::moss_free_audio_tower(&g_scorer.tower);
        backend_release(g_scorer.backend.backend, g_scorer.backend.cpu_backend);
        g_scorer.backend = {};
        return fail(std::string("could not load models: ") + lm_path + ", " + aud_path);
    }

    // Same ids the app reads in analyze.py: the first token of "YES" and "NO".
    const std::vector<int> yes_tokens = bpe_encode(&g_scorer.tok, "YES", false);
    const std::vector<int> no_tokens = bpe_encode(&g_scorer.tok, "NO", false);
    g_scorer.yes_id = yes_tokens.empty() ? -1 : yes_tokens[0];
    g_scorer.no_id = no_tokens.empty() ? -1 : no_tokens[0];
    g_scorer.loaded = true;
    return 0;
}

MOSS_API int moss_yes_probability(const char * audio_path, const char * question, double * out_p_yes) {
    if (!g_scorer.loaded) return fail("models are not loaded");
    if (!audio_path || !question || !out_p_yes) return fail("null argument");

    try {
        const double started = now_seconds();
        std::vector<float> pcm;
        if (!read_wav_mono_16k(audio_path, pcm)) return fail(g_error);
        moss::EncoderOutput encoded;
        if (!encode_clip(pcm, encoded)) return fail(g_error);
        std::vector<int32_t> ids;
        if (!build_prompt_ids(question, encoded.n_tokens, ids)) return fail(g_error);
        const double encode_done = now_seconds();

        const int64_t length = (int64_t) ids.size();
        const int64_t hidden = (int64_t) g_scorer.lm.hp.n_embd;
        std::vector<float> text_mask((size_t) length, 1.0f);
        std::vector<float> audio_values((size_t) (hidden * length), 0.0f);
        std::vector<std::vector<float>> merges(encoded.merger_out.size(), std::vector<float>((size_t) (hidden * length), 0.0f));
        int64_t seen = 0;
        for (int64_t position = 0; position < length; ++position) {
            if ((uint32_t) ids[(size_t) position] != g_scorer.tower.hp.audio_token_id) continue;
            text_mask[(size_t) position] = 0.0f;
            memcpy(&audio_values[(size_t) (position * hidden)], &encoded.adapter_out[(size_t) (seen * hidden)], (size_t) hidden * sizeof(float));
            for (size_t merger = 0; merger < merges.size(); ++merger) {
                memcpy(&merges[merger][(size_t) (position * hidden)], &encoded.merger_out[merger][(size_t) (seen * hidden)],
                       (size_t) hidden * sizeof(float));
            }
            ++seen;
        }

        moss::LmKv cache;
        if (!moss::moss_lm_kv_init(&cache, g_scorer.lm, length + 8, g_scorer.backend.backend)) return fail("KV cache allocation failed");
        std::vector<float> logits;
        const bool evaluated = moss::moss_lm_eval(g_scorer.lm, cache, ids, audio_values, merges, text_mask, g_scorer.backend.backend, &logits);
        moss::moss_lm_kv_free(&cache);
        if (!evaluated) return fail("language model pass failed");
        if (g_scorer.yes_id < 0 || g_scorer.no_id < 0 || (size_t) std::max(g_scorer.yes_id, g_scorer.no_id) >= logits.size()) {
            return fail("YES/NO token ids are outside the vocabulary");
        }

        const double yes_logit = logits[(size_t) g_scorer.yes_id];
        const double no_logit = logits[(size_t) g_scorer.no_id];
        *out_p_yes = 1.0 / (1.0 + std::exp(no_logit - yes_logit));
        g_timings[0] = encode_done - started;
        g_timings[1] = now_seconds() - encode_done;
        return 0;
    } catch (const std::exception & error) {
        return fail(std::string("exception: ") + error.what());
    }
}

MOSS_API void moss_last_timings(double * out_seconds_pair) {
    if (out_seconds_pair) {
        out_seconds_pair[0] = g_timings[0];
        out_seconds_pair[1] = g_timings[1];
    }
}

MOSS_API const char * moss_backend_name(void) {
    return g_scorer.loaded && g_scorer.backend.backend ? ggml_backend_name(g_scorer.backend.backend) : "";
}

MOSS_API void moss_unload(void) {
    if (!g_scorer.loaded) return;
    moss::moss_free_lm(&g_scorer.lm);
    moss::moss_free_audio_tower(&g_scorer.tower);
    backend_release(g_scorer.backend.backend, g_scorer.backend.cpu_backend);
    g_scorer = Scorer();
}

MOSS_API const char * moss_last_error(void) {
    return g_error.c_str();
}
