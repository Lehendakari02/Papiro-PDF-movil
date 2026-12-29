// «Traducir» on the phone: one Marian model (CTranslate2) with its two
// SentencePiece files, behind four plain functions that Python calls with
// ctypes. Python's own packages of both are not needed, nor numpy with them.
// The same options as app/core/translation.py of the desktop program (Engine).

#include <algorithm>
#include <cstdlib>
#include <cstring>
#include <exception>
#include <memory>
#include <sstream>
#include <string>
#include <vector>

#include <ctranslate2/translator.h>
#include <sentencepiece_processor.h>

namespace {

struct Engine {
  std::unique_ptr<ctranslate2::Translator> translator;
  sentencepiece::SentencePieceProcessor source, target;
};

char* copied(const std::string& text) {
  char* out = static_cast<char*>(std::malloc(text.size() + 1));
  if (out) std::memcpy(out, text.c_str(), text.size() + 1);
  return out;
}

void check(const sentencepiece::util::Status& status) {
  if (!status.ok()) throw std::runtime_error(status.ToString());
}

}  // namespace

#define PAPIRO extern "C" __attribute__((visibility("default")))

PAPIRO void papiro_free(char* text) { std::free(text); }

PAPIRO void papiro_close(void* engine) { delete static_cast<Engine*>(engine); }

// The engine, or null, with why in ``error`` (to be freed).
PAPIRO void* papiro_open(const char* folder, int threads, char** error) {
  *error = nullptr;
  try {
    auto engine = std::make_unique<Engine>();
    ctranslate2::ReplicaPoolConfig config;
    config.num_threads_per_replica = threads;
    engine->translator = std::make_unique<ctranslate2::Translator>(
        std::string(folder), ctranslate2::Device::CPU, ctranslate2::ComputeType::INT8,
        std::vector<int>{0}, false, config);
    check(engine->source.Load(std::string(folder) + "/source.spm"));
    check(engine->target.Load(std::string(folder) + "/target.spm"));
    return engine.release();
  } catch (const std::exception& problem) {
    *error = copied(problem.what());
    return nullptr;
  }
}

// The sentences, one a line, translated, one a line. Null, and why, if not.
PAPIRO char* papiro_translate(void* handle, const char* text, const char* prefix, int beam, char** error) {
  *error = nullptr;
  try {
    Engine& engine = *static_cast<Engine*>(handle);
    std::vector<std::vector<std::string>> batch;
    size_t longest = 0;
    std::istringstream lines(text);
    for (std::string line; std::getline(lines, line);) {
      std::vector<std::string> pieces, tokens;
      check(engine.source.Encode(line, &pieces));
      if (*prefix) tokens.push_back(prefix);
      tokens.insert(tokens.end(), pieces.begin(), pieces.end());
      tokens.push_back("</s>");
      longest = std::max(longest, tokens.size());
      batch.push_back(std::move(tokens));
    }
    ctranslate2::TranslationOptions options;
    options.beam_size = beam;
    options.max_decoding_length = std::min<size_t>(512, 2 * longest + 16);
    options.replace_unknowns = true;
    std::string out;
    for (const auto& result : engine.translator->translate_batch(batch, options, 16)) {
      std::vector<std::string> tokens;
      for (const auto& token : result.output())
        if (token != "</s>" && token != "<pad>") tokens.push_back(token);
      std::string said;
      check(engine.target.Decode(tokens, &said));
      std::replace(said.begin(), said.end(), '\n', ' ');
      out += said + "\n";
    }
    return copied(out);
  } catch (const std::exception& problem) {
    *error = copied(problem.what());
    return nullptr;
  }
}
