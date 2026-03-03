# ace-music

Local music generation pipeline using ACE-Step 1.5 on Apple Silicon. Takes a style description, lyrics file, and voice sample as inputs, then orchestrates generation via the ACE-Step API with zero-shot voice cloning and commercial mastering via Matchering 2.0.

## Requirements

- **macOS** with Apple Silicon (M1/M2/M3/M4)
- **Python 3.12** (not 3.11, not 3.13)
- **uv** package manager (`curl -LsSf https://astral.sh/uv/install.sh | sh`)
- **ACE-Step 1.5** cloned locally ([ACE-Step repo](https://github.com/ace-step/ACE-Step))
- **32GB unified memory** recommended for the 4B parameter model

## Installation

```bash
# Clone this project
git clone <repo-url> workflow-ace-step
cd workflow-ace-step

# Install dependencies
uv sync

# Install dev dependencies (pytest, ruff)
uv sync --extra dev

# Optional: install Demucs for stem separation
uv sync --extra stems
```

### exFAT volumes

If the project lives on an exFAT volume (e.g., `/Volumes/...`), the virtualenv must be on a native APFS filesystem because exFAT cannot handle symlinks and macOS resource fork files from some Python wheels:

```bash
UV_PROJECT_ENVIRONMENT=/tmp/wf-ace-venv uv sync
```

Prefix all `uv run` commands with `UV_PROJECT_ENVIRONMENT=/tmp/wf-ace-venv` in this case. You can add it to your shell profile:

```bash
export UV_PROJECT_ENVIRONMENT=/tmp/wf-ace-venv
```

## Configuration

Configuration can come from environment variables (`.env` file) or a TOML file (`config.toml`). Environment variables take precedence.

### Quick setup

```bash
# Generate .env and config.toml from templates
uv run ace-music config init
```

This copies `.env.example` to `.env` and `config.toml.example` to `config.toml`. Edit both files with your settings.

### Environment variables (.env)

```bash
# === ACE-Step Server ===
ACESTEP_DIR=/path/to/ACE-Step-1.5    # Required: path to your ACE-Step clone
ACESTEP_PORT=8001                     # API server port (default: 8001)
ACESTEP_HOST=127.0.0.1                # API server host (default: 127.0.0.1)
ACESTEP_API_KEY=local-dev-key         # API key for the server
LM_MODEL_PATH=acestep-5Hz-lm-4B      # Language model to use

# === Workflow ===
DEFAULT_VARIATIONS=3                  # Variations per generation run
DEFAULT_AUDIO_FORMAT=flac             # Output format (always FLAC)
REFERENCE_LIBRARY_DIR=./references    # Mastering reference tracks
OUTPUT_DIR=./output                   # Generated output directory
VOICE_SAMPLES_DIR=./voice_samples     # Voice sample storage
```

### TOML configuration (config.toml)

```toml
[server]
acestep_dir = "/path/to/ACE-Step-1.5"
port = 8001
host = "127.0.0.1"
api_key = "local-dev-key"
lm_model = "acestep-5Hz-lm-4B"

[workflow]
default_variations = 3
audio_format = "flac"

[mastering]
vocal_boost_db = 2.0      # Vocal boost when using --stems
format = "pcm24"           # Matchering output format

[paths]
references = "./references"
output = "./output"
voice_samples = "./voice_samples"

[performance]
lm_batch_chunk_size = 256  # Batch size for language model
generation_timeout = 600   # Max seconds per generation (10 min)
server_startup_timeout = 120  # Max seconds to wait for server boot
polling_interval = 2.0     # Health check interval in seconds
```

### View current configuration

```bash
uv run ace-music config show
```

## Setting up the ACE-Step server

The ACE-Step API server must be running before generating music. It exposes a REST API on port 8001 and needs 60-90 seconds to load models into memory on startup.

### Start the server

```bash
uv run ace-music server start
```

This runs `uv run acestep-api` inside your `ACESTEP_DIR` with the configured environment variables. The command waits until the server health check responds (up to `server_startup_timeout` seconds).

### Check server status

```bash
uv run ace-music server status
```

### Stop the server

```bash
uv run ace-music server stop
```

The server runs as a subprocess. If you need to stop it manually:

```bash
lsof -i :8001 | grep LISTEN
kill <PID>
```

## Mastering references

Matchering masters your generated audio by matching it against a commercial reference track. References are organized by genre in the `references/` directory.

### Directory structure

```
references/
  pop/
    reference_track.flac
  rock/
    classic_rock_ref.flac
  electronic/
    edm_reference.flac
  _default/
    fallback_reference.flac
```

When mastering, ace-music finds a reference matching your style description using fuzzy genre matching. If no match is found, it falls back to `_default/`. If `_default/` is also empty, mastering is skipped.

### Add a reference

```bash
uv run ace-music references add pop /path/to/commercial_track.flac
```

### List references

```bash
uv run ace-music references list
```

## Usage

### Generate music

The `generate` command takes 3 inputs and produces mastered FLAC files:

```bash
uv run ace-music generate \
  --style "Brazilian pop with acoustic guitar and soft female vocals" \
  --lyrics lyrics.txt \
  --voice voice_sample.wav
```

If you omit any of `--style`, `--lyrics`, or `--voice`, the CLI will prompt you interactively.

### All generate options

| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `--style` | `-s` | (prompt) | Music style description |
| `--lyrics` | `-l` | (prompt) | Path to lyrics file (.txt) |
| `--voice` | `-v` | (prompt) | Path to voice sample (.wav/.flac) |
| `--reference` | `-r` | auto | Override mastering reference file |
| `--stems` | | off | Enable Demucs stem separation + vocal boost |
| `--variations` | `-n` | 3 | Number of variations to generate |
| `--output-dir` | `-o` | `./output` | Custom output directory |
| `--verbose` | | off | Show detailed output |

### Examples

Generate 5 variations with a specific mastering reference:

```bash
uv run ace-music generate \
  --style "indie rock, lo-fi, male vocals" \
  --lyrics songs/new_song.txt \
  --voice voice_samples/my_voice.wav \
  --variations 5 \
  --reference references/rock/my_fav_track.flac
```

Generate with stem separation and vocal boost:

```bash
uv run ace-music generate \
  --style "electronic, ambient, ethereal" \
  --lyrics songs/ambient.txt \
  --voice voice_samples/singer.flac \
  --stems
```

### Voice samples

Voice samples are used for zero-shot voice cloning by ACE-Step. Requirements:

- **Format:** WAV or FLAC
- **Duration:** 5-60 seconds (10-30s recommended)
- **Content:** Clean vocal recording, minimal background noise
- **Channels:** Mono or stereo (auto-converted to mono)

The validator checks these constraints before generation and warns about potential issues.

### Lyrics format

Lyrics should use structural tags for best results. If your lyrics don't have tags, ace-music auto-inserts them:

```
[Verse 1]
First verse lyrics here
Line two of the verse

[Chorus]
This is the chorus
Catchy repeated part

[Verse 2]
Second verse lyrics here
Another line

[Bridge]
Bridge section
Something different

[Chorus]
This is the chorus
Catchy repeated part

[Outro]
Final words
```

Supported tags: `[Verse]`, `[Chorus]`, `[Bridge]`, `[Intro]`, `[Outro]`, `[Pre-Chorus]`, `[Hook]`, `[Interlude]`.

Lyrics can be in English or Portuguese.

## Output structure

Each generation run creates a timestamped session directory:

```
output/
  20260302_143022_brazilian-pop-with-acoustic/
    raw/
      variacao_1_seed12345.flac
      variacao_2_seed67890.flac
      variacao_3_seed11111.flac
    master/
      master_1_seed12345.flac
      master_2_seed67890.flac
      master_3_seed11111.flac
    metadata.json
```

- `raw/` -- Direct ACE-Step output (unmastered)
- `master/` -- Matchering-processed output (mastered)
- `metadata.json` -- Full session metadata (style, lyrics, seeds, timing, config)

## Pipeline overview

```
Inputs                    Processing                      Output
------                    ----------                      ------
Style description ------> Prompt Builder ----+
                                             |
Lyrics file ------------> Lyrics Formatter --+--> ACE-Step API --> Raw FLAC
                                             |    (x3 seeds)       |
Voice sample -----------> Voice Validator ---+                     |
                                                                   v
Reference library ------> Reference Match -----> Matchering --> Mastered FLAC
                                                                   |
                          (optional) Demucs ----> Vocal Boost -----+
```

1. **Lyrics Formatter** -- Validates and auto-tags lyrics with structural sections
2. **Prompt Builder** -- Constructs ACE-Step API payloads with CoT flags enabled
3. **Voice Validator** -- Checks format, duration, silence level; converts to mono
4. **ACE-Step Client** -- Sends payloads to the local API server, retrieves FLAC results
5. **Reference Library** -- Fuzzy-matches genre to find a commercial reference track
6. **Mastering Pipeline** -- Runs Matchering (target + reference) for commercial loudness/EQ
7. **Output Manager** -- Creates session directories, saves metadata.json

## Development

### Run tests

```bash
uv run pytest tests/ -v
```

### Run linter

```bash
uv run ruff check src/ tests/
```

### Project structure

```
src/workflow_ace_step/
  __init__.py            # Package version
  models.py              # Data models (dataclasses)
  config.py              # Configuration from env/TOML
  lyrics_formatter.py    # Auto-tagging and validation
  prompt_builder.py      # ACE-Step payload construction
  reference_library.py   # Genre-based reference management
  voice_validator.py     # Voice sample validation + preprocessing
  output_manager.py      # Session directories + metadata
  ace_client.py          # Async HTTP client for ACE-Step API
  server_manager.py      # Server lifecycle (start/stop/health)
  mastering.py           # Matchering + optional Demucs pipeline
  cli.py                 # Typer CLI entry point
```

## License

Private project.
