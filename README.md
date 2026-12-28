# Supernote Utilities

Python utilities for managing and transcribing handwritten notes from Ratta Supernote tablets.

## Features

- **Transcribes handwriting to Markdown** from .note, PDF and image files (PNG, JPEG, WebP)
- **Local models** via Ollama: private, no API costs
- **Cloud models** from Anthropic (Claude), Google (Gemini) and OpenAI, with your own API key
- **Multi-page notes** sent in batches, with a check for dropped pages
- **PDF export** from .note files
- **Model comparison** script for scoring transcription quality

## Installation

### Requirements

- Python 3.11 or higher

### Quick Install

Install directly from the repository:

```bash
pip install git+https://github.com/gkossinets/supernote-utils.git
```

### Development Install

For local development or to use the latest code:

```bash
# Clone the repository
git clone https://github.com/gkossinets/supernote-utils.git
cd supernote-utils

# Install in editable mode
pip install -e .

# Install with testing dependencies (optional)
pip install -e ".[test]"

# Install with development tools (optional)
pip install -e ".[dev]"

# Add OpenAI support (optional)
pip install -e ".[openai]"
```

### System Dependencies

Poppler renders PDF pages to images. You need it to transcribe PDFs that have no embedded page images, or with `--force-render`; transcribing or exporting `.note` files works without it.

```bash
# On macOS:
brew install poppler

# On Ubuntu/Debian:
sudo apt-get install poppler-utils

# On Windows:
# Download poppler from: https://github.com/oschwartz10612/poppler-windows/releases/
# Add the bin/ directory to your PATH
```

### Verify Installation

After installation, verify the CLI is working:

```bash
supernote --help
supernote list-models
```

## Environment Variables

Set the required API keys based on which services you'll use:

```bash
# For Claude (Anthropic)
export ANTHROPIC_API_KEY="your-key-here"

# For Gemini (Google)
export GOOGLE_API_KEY="your-key-here"

# For GPT (OpenAI; needs the [openai] extra)
export OPENAI_API_KEY="your-key-here"

# For Ollama (local models) - no key needed, just install:
# https://ollama.com
# If the server isn't at http://localhost:11434, set its address:
# export OLLAMA_BASE_URL="http://your-server:11434"
```

## Usage

### Supported Formats

| Format | Extension | Multi-page | Notes |
|--------|-----------|------------|-------|
| Supernote | .note | Yes | Native Supernote format |
| PDF | .pdf | Yes | Scanned or exported PDFs |
| PNG | .png | No | Single image |
| JPEG | .jpg, .jpeg | No | Single image |
| WebP | .webp | No | Single image |

### Transcribe Files to Markdown

The `supernote transcribe` command automatically detects the file format and processes it accordingly:

```bash
# Basic usage with Gemini Helium (default; needs GOOGLE_API_KEY) - works with any supported format
supernote transcribe input.note -o output.md
supernote transcribe input.pdf -o output.md
supernote transcribe photo.png -o output.md
supernote transcribe scan.jpg -o output.md

# Use Claude Sonnet model
supernote transcribe input.note -o output.md -m claude-sonnet

# Use local Ollama model
supernote transcribe input.note -o output.md -m ollama:gemma4:26b-a4b

# Use a specific model
supernote transcribe input.pdf -o output.md -m anthropic:claude-opus-5-5

# Output plain text (strip Markdown formatting)
supernote transcribe input.pdf -m claude --plain-text -o output.txt

# Generate both Markdown and PDF (.note files only)
supernote transcribe input.note -o output.md --pdf output.pdf

# Multiple files → individual outputs in a directory
supernote transcribe -t markdown *.note -d transcribed/

# Adjust batch size for multi-page processing (default: 5; 1 for Ollama)
supernote transcribe input.pdf --batch-size 10 -o output.md

# Disable batch processing (process one page at a time)
supernote transcribe input.note --batch-size 1 --page-separator -o output.md

# Give the expected header date explicitly (default: read it from the filename)
supernote transcribe scan.pdf --date-hint 2026-09-20 -o output.md

# Add a personal context file (names, spellings) to the prompt
supernote transcribe input.note --context ~/notes/names.md -o output.md
```

**Batch Processing:** By default, multi-page documents (.note, .pdf) are processed in batches of 5 pages in a single API call. This is faster and more cost-effective than processing pages individually. The batch size can be adjusted with `--batch-size`, or disabled entirely by setting it to 1. Ollama models get one page per request unless you set `--batch-size`: small local models sometimes drop a whole page from a multi-page request without any error, and local requests cost nothing. To catch dropped pages, each page in a multi-page request is tagged with a marker; any page missing from the response is transcribed again on its own, with a warning. Pages are joined with a blank line, but a sentence that runs from one page onto the next is stitched back together: when a page ends mid-sentence (a letter, digit, comma or dash) and the next starts with a lowercase letter, they are joined with a space, and a word hyphenated across the break is rejoined. With `--page-separator`, every page starts with a `---- Page N ----` line and nothing is joined.

**Date headers:** Vision models often misread the year in a handwritten date header (e.g. "2026" as "2020" or "2024"), and may then shift the day or weekday so the wrong date looks consistent. The prompt tells the model to transcribe dates digit by digit and never reconcile a date with its weekday. When an input filename contains a date (`Pages 20260920.note`, `scan 2026-09-20.pdf`), it is also given to the model as a hint, and after transcription the first date in the output is checked against it. Mismatches, and weekdays that don't fit their date, are printed as warnings on stderr; the transcription itself is never changed, since a late-night entry may genuinely be headed with the next day. Use `--date-hint YYYY-MM-DD` to set the date for every input, or `--date-hint off` to disable both the hint and the check.

**Personal context:** Proper nouns are the most common transcription errors, and the shared prompt can't know who appears in your notes. Put a list of names and spellings in `~/.config/supernote-utils/context.md` (or `$XDG_CONFIG_HOME/supernote-utils/context.md`), and its text is added to the end of every transcription prompt under "Additional instructions". The file stays on your machine, and the shared prompt stays the same for everyone. `--context FILE` uses another file for one run, and `--no-context` skips the default file. When a context file is used, its path is printed on stderr. For example:

```markdown
People and names that appear often in my notes. If a handwritten name looks
close to one of these, use this spelling. If it is clearly a different name,
transcribe what is written.

- Jane Doe
- Tomasz Wiśniewski
- Иванов (Russian surname)
```

Keep the list to names you actually use. A name the model can't relate to the handwriting won't be fixed, and a long list can pull an unclear name toward the wrong entry. To check whether the file helps on your own pages, run `misc/calibrate.py` with and without `--context FILE` (calibration never reads the default file). Like the notes themselves, the context text is sent to whichever provider does the transcription.

### Generate PDF from .note File

```bash
supernote convert input.note -o output.pdf
supernote convert input.note          # writes input.pdf next to input.note
```

## Temperature Settings

Temperature controls the randomness of LLM generation. The CLI default is `1.0`, and `--temperature` matters mainly for Ollama models.

- **Gemini:** leave it at the default. Google has [deprecated the setting](https://aistudio.google.com/docs/whats-new-gemini-3.6#api-changes-and-parameter-updates) for Gemini 3.5 Flash and later, including the Gemini 4 models, and says that current models ignore it and future ones may reject it. The tool doesn't send it to those models, and warns if you set it. Older Gemini models still use it.
- **Ollama:** the default `1.0` is fine; 0.1, 0.5 and 1.0 made no measurable difference on the benchmark.
- **Claude and OpenAI:** `--temperature` is ignored, with a warning. Current models from both providers use fixed sampling settings and reject the parameter.

For models that use the setting, values above 1.0 increase hallucination risk and are not recommended for transcription.

**Thinking level:** for Gemini 3 and later, the tool asks for Google's low thinking level. With Gemini 3.8 Flash on a two-page benchmark, that was about 6x faster than the default level (around 4 s per page) with nearly the same accuracy.

## Model Calibration

`misc/calibrate.py` compares transcription quality across models and temperatures against a reference transcription. Provide any supported input format (`.note`, `.pdf`, `.png`, etc.) and a ground truth text file.

```bash
# Compare models on your own note against a transcription you have checked
python misc/calibrate.py --input my.note --reference reference.md
python misc/calibrate.py --input photo.png --reference ground_truth.txt

# Quick run (one temperature per model, fewer API calls)
python misc/calibrate.py --input my.note --reference reference.md --quick

# Ollama models only (no cloud API calls)
python misc/calibrate.py --input my.note --reference reference.md --ollama-only
```

Requires the test dependencies: `pip install -e ".[test]"`

Metrics calculated:
- **WER (Word Error Rate)**: Percentage of word-level errors
- **CER (Character Error Rate)**: Percentage of character-level errors
- **BLEU Score**: N-gram overlap with reference (0–1, higher is better)
- **Levenshtein Distance**: Raw edit distance
- **Semantic Similarity**: Meaning similarity using sentence embeddings (0–1, higher is better)

Results are saved to `misc/results/run_TIMESTAMP.md`

### Benchmark on your own handwriting

`misc/benchmark/` holds two texts to copy by hand, one Russian (`handwriting-ru.md`) and one English (`handwriting-en.md`). Each uses every letter of its alphabet, plus letter shapes that are easy to confuse in handwriting, unusual names, numbers, and lists of unrelated words that a model can't guess from context.

1. Write each text in its own note on your tablet and copy the `.note` files to your computer.
2. If your page differs from the text (a skipped word, a slip, ё written as е), edit a copy of the reference to match the page. The model is scored against what is written, not against what was meant.
3. Run the calibration script on each note:

```bash
python misc/calibrate.py --input ru.note --reference misc/benchmark/handwriting-ru.md
python misc/calibrate.py --input en.note --reference misc/benchmark/handwriting-en.md
```

`.note` files are gitignored, so your handwriting stays out of the repository.

## Local Models (Ollama)

[Ollama](https://ollama.com) runs vision models on your own computer, so your notes never leave it and there are no API costs. Local models are slower and less accurate than the cloud models, especially on Cyrillic. On English handwriting, the recommended ones come close.

| | Model | Download | Speed | Errors, English | Errors, Russian |
|---|---|---|---|---|---|
| **Recommended** | `gemma4:26b-a4b` | 16 GB | ~5 s/page | ~1% | 7–9% |
| **For smaller computers** | `qwen3.5:9b` | 7.6 GB | ~6 s/page | 1–2% | 13–19% |

Measured on a two-page handwritten copy of the texts in [`misc/benchmark/`](misc/benchmark/) (one English page, one Russian page) on an M1 Max with 64 GB of memory. Errors are the share of characters transcribed wrong. For cloud models on the same pages, see [How the models compare](#how-the-models-compare). As a rough guide, gemma4:26b-a4b wants a computer with 32 GB of memory or more, and qwen3.5:9b fits in 16 GB.

```bash
ollama pull gemma4:26b-a4b        # or: ollama pull qwen3.5:9b
supernote transcribe notes.note -m ollama -o notes.md
```

With `-m ollama`, the tool picks the first of these it finds installed: `gemma4:26b-a4b`, `gemma4:26b`, `gemma4:31b-mlx`, `qwen3.5:9b`, `gemma4:e4b-it-q8_0`, `gemma4:latest`, and otherwise any installed model that can read images. Name a model explicitly with `-m ollama:MODEL`.

- **Most accurate local option:** `gemma4:31b-mlx` (19 GB) makes about half the Russian errors of gemma4:26b-a4b, but is about 3× slower.
- **Not recommended:** `gemma4:12b` invents plausible Russian words; `qwen3-vl:8b` keeps reasoning even when asked not to, which makes it very slow, and was the least accurate.

Ollama requests are sent one page at a time, with thinking turned off. Small local models sometimes drop a whole page from a multi-page request without any error, and current local vision models (Gemma 4, Qwen 3.x) think by default, which made them several times slower with no gain in accuracy. A few models (qwen3-vl:8b) think anyway; the tool warns when that happens, because those models take minutes per page.

## Supported Models

Run `supernote list-models` to see what's available in your environment (it prints the same shortcut table as below). Use either shortcuts or explicit `provider:model` format:

**Shortcuts:**

| Shortcut | Model |
|---|---|
| `gemini-flash` (default) | `google:gemini-helium` |
| `gemini`, `gemini-pro` | `google:gemini-4-hydrogen` |
| `claude`, `claude-sonnet` | `anthropic:claude-sonnet-5-6` |
| `claude-haiku` | `anthropic:claude-haiku-5-5` |
| `claude-opus` | `anthropic:claude-opus-5-5` |
| `gpt`, `openai` | `openai:gpt-6.2-sol` |
| `gpt-mini` | `openai:gpt-6-luna` |
| `ollama` | Auto-detected local vision model, preferring `gemma4:26b-a4b` |

**Data use:** on the Gemini API's free tier, Google uses what you send to improve its products; for private notes, use a paid key or a local model. The `claude-opus` shortcut stays on Opus 5.5 because Anthropic requires 30-day data retention for Opus 5.6. To use 5.6 anyway, pass `-m anthropic:claude-opus-5-6`.

**Explicit provider:model format:**
```bash
-m anthropic:claude-opus-5-5
-m google:gemini-4-carbon
-m openai:gpt-6.2-astra
-m ollama:gemma4:26b-a4b
```

**Note:** Only locally installed Ollama models appear in the output. See [Local Models (Ollama)](#local-models-ollama) for which to install.

### How the models compare

| Model | Use with `-m` | Runs on | Time per page | Errors, Russian | Errors, English |
|---|---|---|---|---|---|
| Gemini 4 Neon | `google:gemini-4-neon` | cloud | ~10 s | 0% | 0.1% |
| Gemini Helium (default) | `gemini-flash` | cloud | ~4 s | 0–0.1% | 0.1% |
| Gemini 4 Carbon | `google:gemini-4-carbon` | cloud | ~5 s | 0–0.1% | 0.1% |
| Gemini 4 Hydrogen | `gemini-pro` | cloud | ~5 s | 0–0.3% | 0.1% |
| Claude Sonnet 5.6 | `claude-sonnet` | cloud | ~3 s | 0–0.8% | 0.1% |
| Claude Opus 5.5 | `claude-opus` | cloud | ~8 s | 0.3–0.8% | 0% |
| GPT-6.2 Sol | `gpt` | cloud | ~6 s | 0.4–0.9% | 0–0.1% |
| Gemini 3.8 Flash | `google:gemini-3.8-flash` | cloud | ~4 s | 0.5–1.2% | 0.1% |
| Gemma 4 31B (MLX) | `ollama:gemma4:31b-mlx` | your computer | ~15 s | 3.9–4.9% | 1.0–1.3% |
| Gemma 4 26B A4B | `ollama:gemma4:26b-a4b` | your computer | ~5 s | 7.1–9.1% | 1.0–1.1% |
| GPT-6 Luna | `gpt-mini` | cloud | ~16 s | 8.5–9.2% | 0.7–1.9% |
| Qwen 3.5 9B | `ollama:qwen3.5:9b` | your computer | ~6 s | 13–19% | 1–2% |

Measured on a two-page handwritten copy of the texts in [`misc/benchmark/`](misc/benchmark/) (one Russian page, one English page), four runs per model, one page per request, with the tool's current settings. Errors are the share of characters transcribed wrong. Cloud times vary with server load; local times are from an M1 Max with 64 GB of memory. Claude Haiku 5.5 was not tested. Your handwriting may rank the models differently: see [Benchmark on your own handwriting](#benchmark-on-your-own-handwriting).

## Project Structure

```
.
├── supernote_utils/         # Main package
│   ├── cli/                 # Command-line interface
│   ├── core/                # Transcription engine
│   ├── providers/           # LLM provider implementations
│   ├── sources/             # File source handlers
│   └── note_format/         # Supernote .note file format parser
├── test/                    # Unit tests (offline; no API keys needed)
├── misc/                    # Model calibration
│   ├── calibrate.py             # Model comparison script
│   └── benchmark/               # Texts to copy by hand for a benchmark
└── pyproject.toml           # Package configuration
```

## Tips for Best Results

1. **Leave the temperature at its default**; most cloud models ignore it, and it made no measurable difference with local models
2. **Run the calibration script** (`misc/calibrate.py`) to find the best model for your handwriting
3. **For non-Latin scripts** such as Cyrillic, the Gemini 4 models, Gemini Helium, Claude Sonnet, Claude Opus and `gpt` were the most accurate (see [How the models compare](#how-the-models-compare))
4. **For names the model keeps getting wrong**, list them in a personal context file (see [Personal context](#transcribe-files-to-markdown))
5. **For privacy-sensitive content**, use Ollama with local models
6. **Test multiple models** — different models excel at different handwriting styles and languages

## License

Apache License 2.0

## Credits

Built on top of [supernote-tool](https://github.com/jya-dev/supernote-tool) by jya.
