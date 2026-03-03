#!/usr/bin/env bash
#
# setup.sh - Automated installation and configuration for ace-music
#
# Usage:
#   ./setup.sh                     # Full interactive setup
#   ./setup.sh --acestep-dir PATH  # Skip ACE-Step clone, use existing directory
#   ./setup.sh --skip-acestep      # Skip ACE-Step setup entirely
#   ./setup.sh --with-stems        # Also install Demucs for stem separation
#   ./setup.sh --with-dev          # Also install dev dependencies (pytest, ruff)
#
set -euo pipefail

# ---------------------------------------------------------------------------
# Colors and helpers
# ---------------------------------------------------------------------------
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
BOLD='\033[1m'
NC='\033[0m' # No Color

info()    { echo -e "${BLUE}[INFO]${NC}  $*"; }
success() { echo -e "${GREEN}[OK]${NC}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC}  $*"; }
error()   { echo -e "${RED}[ERROR]${NC} $*"; }
step()    { echo -e "\n${BOLD}==> $*${NC}"; }

# ---------------------------------------------------------------------------
# Defaults
# ---------------------------------------------------------------------------
ACESTEP_REPO="https://github.com/ace-step/ACE-Step-1.5.git"
ACESTEP_DEFAULT_DIR="${HOME}/ACE-Step-1.5"
ACESTEP_DIR=""
SKIP_ACESTEP=false
WITH_STEMS=false
WITH_DEV=false
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# ---------------------------------------------------------------------------
# Parse arguments
# ---------------------------------------------------------------------------
while [[ $# -gt 0 ]]; do
    case "$1" in
        --acestep-dir)
            ACESTEP_DIR="$2"
            shift 2
            ;;
        --acestep-dir=*)
            ACESTEP_DIR="${1#*=}"
            shift
            ;;
        --skip-acestep)
            SKIP_ACESTEP=true
            shift
            ;;
        --with-stems)
            WITH_STEMS=true
            shift
            ;;
        --with-dev)
            WITH_DEV=true
            shift
            ;;
        -h|--help)
            echo "Usage: $0 [OPTIONS]"
            echo ""
            echo "Options:"
            echo "  --acestep-dir PATH   Use existing ACE-Step directory (skip clone)"
            echo "  --skip-acestep       Skip ACE-Step setup entirely"
            echo "  --with-stems         Install Demucs for stem separation"
            echo "  --with-dev           Install dev dependencies (pytest, ruff)"
            echo "  -h, --help           Show this help message"
            exit 0
            ;;
        *)
            error "Unknown option: $1"
            exit 1
            ;;
    esac
done

# ---------------------------------------------------------------------------
# Banner
# ---------------------------------------------------------------------------
echo ""
echo -e "${BOLD}  ace-music setup${NC}"
echo -e "  Automated music generation with ACE-Step 1.5"
echo -e "  ─────────────────────────────────────────────"
echo ""

# ---------------------------------------------------------------------------
# Step 1: Check system requirements
# ---------------------------------------------------------------------------
step "Checking system requirements"

# macOS check
if [[ "$(uname -s)" != "Darwin" ]]; then
    warn "This tool is designed for macOS with Apple Silicon."
    warn "Proceeding anyway, but MPS acceleration will not be available."
fi

# Apple Silicon check
if [[ "$(uname -s)" == "Darwin" ]]; then
    ARCH="$(uname -m)"
    if [[ "$ARCH" == "arm64" ]]; then
        success "Apple Silicon detected ($ARCH)"
    else
        warn "Intel Mac detected. MPS acceleration requires Apple Silicon."
    fi
fi

# Python 3.12 check
if command -v python3.12 &>/dev/null; then
    PYTHON_VERSION="$(python3.12 --version 2>&1)"
    success "Python 3.12 found: $PYTHON_VERSION"
elif command -v python3 &>/dev/null; then
    PYTHON_VERSION="$(python3 --version 2>&1)"
    if [[ "$PYTHON_VERSION" == *"3.12"* ]]; then
        success "Python 3.12 found: $PYTHON_VERSION"
    else
        error "Python 3.12 is required, but found: $PYTHON_VERSION"
        echo ""
        echo "  Install Python 3.12:"
        echo "    brew install python@3.12"
        echo "  or:"
        echo "    pyenv install 3.12"
        echo ""
        exit 1
    fi
else
    error "Python 3 not found."
    echo ""
    echo "  Install Python 3.12:"
    echo "    brew install python@3.12"
    echo ""
    exit 1
fi

# uv check
if command -v uv &>/dev/null; then
    UV_VERSION="$(uv --version 2>&1)"
    success "uv found: $UV_VERSION"
else
    warn "uv not found. Installing..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # Source the updated PATH
    export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
    if command -v uv &>/dev/null; then
        success "uv installed: $(uv --version 2>&1)"
    else
        error "Failed to install uv. Install manually: https://docs.astral.sh/uv/"
        exit 1
    fi
fi

# git check
if command -v git &>/dev/null; then
    success "git found: $(git --version 2>&1)"
else
    error "git is not installed."
    echo "  Install: brew install git"
    exit 1
fi

# ffmpeg check (needed for audio processing, required for stems)
if command -v ffmpeg &>/dev/null; then
    success "ffmpeg found: $(ffmpeg -version 2>&1 | head -1)"
else
    if [[ "$WITH_STEMS" == true ]]; then
        error "ffmpeg is required for stem separation (--with-stems)."
        echo "  Install: brew install ffmpeg"
        exit 1
    else
        warn "ffmpeg not found. Required only if using --stems flag at runtime."
        echo "       Install later with: brew install ffmpeg"
    fi
fi

# ---------------------------------------------------------------------------
# Step 2: Detect filesystem type (exFAT workaround)
# ---------------------------------------------------------------------------
step "Detecting filesystem"

EXFAT_DETECTED=false
UV_ENV_PREFIX=""

if [[ "$(uname -s)" == "Darwin" ]]; then
    # Check if project directory is on an exFAT volume
    FS_TYPE="$(diskutil info "$(df "$SCRIPT_DIR" | tail -1 | awk '{print $1}')" 2>/dev/null | grep "Type (Bundle)" | awk '{print $NF}')" || FS_TYPE=""
    if [[ "$FS_TYPE" == "exfat" ]]; then
        EXFAT_DETECTED=true
        warn "exFAT filesystem detected at: $SCRIPT_DIR"
        info "Virtual environment will be created at /tmp/wf-ace-venv (APFS)"
        info "exFAT cannot handle symlinks required by some Python packages."
        UV_ENV_PREFIX="UV_PROJECT_ENVIRONMENT=/tmp/wf-ace-venv"
    else
        success "Native filesystem detected ($FS_TYPE)"
    fi
fi

# ---------------------------------------------------------------------------
# Step 3: ACE-Step 1.5 setup
# ---------------------------------------------------------------------------
if [[ "$SKIP_ACESTEP" == false ]]; then
    step "Setting up ACE-Step 1.5"

    # Determine ACE-Step directory
    if [[ -z "$ACESTEP_DIR" ]]; then
        # Check common locations
        if [[ -d "${HOME}/ACE-Step-1.5" ]]; then
            ACESTEP_DIR="${HOME}/ACE-Step-1.5"
            success "Found existing ACE-Step at: $ACESTEP_DIR"
        elif [[ -d "${SCRIPT_DIR}/../ACE-Step-1.5" ]]; then
            ACESTEP_DIR="$(cd "${SCRIPT_DIR}/../ACE-Step-1.5" && pwd)"
            success "Found existing ACE-Step at: $ACESTEP_DIR"
        else
            info "ACE-Step 1.5 not found. Cloning to: $ACESTEP_DEFAULT_DIR"
            echo ""
            read -rp "  Clone ACE-Step 1.5 to ${ACESTEP_DEFAULT_DIR}? [Y/n] " CLONE_CONFIRM
            CLONE_CONFIRM="${CLONE_CONFIRM:-Y}"

            if [[ "$CLONE_CONFIRM" =~ ^[Yy] ]]; then
                ACESTEP_DIR="$ACESTEP_DEFAULT_DIR"
            else
                read -rp "  Enter custom path for ACE-Step 1.5: " ACESTEP_DIR
                ACESTEP_DIR="${ACESTEP_DIR/#\~/$HOME}"
            fi
        fi
    fi

    # Clone if directory doesn't exist
    if [[ ! -d "$ACESTEP_DIR" ]]; then
        info "Cloning ACE-Step 1.5..."
        git clone "$ACESTEP_REPO" "$ACESTEP_DIR"
        success "Cloned ACE-Step 1.5 to: $ACESTEP_DIR"
    else
        success "ACE-Step 1.5 directory exists: $ACESTEP_DIR"

        # Check if it's a git repo and offer to pull
        if [[ -d "${ACESTEP_DIR}/.git" ]]; then
            info "Checking for updates..."
            CURRENT_BRANCH="$(git -C "$ACESTEP_DIR" branch --show-current 2>/dev/null || echo "unknown")"
            git -C "$ACESTEP_DIR" fetch --quiet 2>/dev/null || true
            LOCAL="$(git -C "$ACESTEP_DIR" rev-parse HEAD 2>/dev/null || echo "")"
            REMOTE="$(git -C "$ACESTEP_DIR" rev-parse "origin/${CURRENT_BRANCH}" 2>/dev/null || echo "")"

            if [[ -n "$LOCAL" && -n "$REMOTE" && "$LOCAL" != "$REMOTE" ]]; then
                read -rp "  Updates available. Pull latest? [Y/n] " PULL_CONFIRM
                PULL_CONFIRM="${PULL_CONFIRM:-Y}"
                if [[ "$PULL_CONFIRM" =~ ^[Yy] ]]; then
                    git -C "$ACESTEP_DIR" pull
                    success "ACE-Step updated"
                fi
            else
                success "ACE-Step is up to date"
            fi
        fi
    fi

    # Install ACE-Step dependencies
    if [[ -f "${ACESTEP_DIR}/pyproject.toml" ]]; then
        info "Installing ACE-Step dependencies (this may take a few minutes)..."
        (cd "$ACESTEP_DIR" && uv sync 2>&1 | tail -5)
        success "ACE-Step dependencies installed"
    else
        warn "No pyproject.toml found in ACE-Step directory."
        warn "You may need to install ACE-Step dependencies manually."
    fi
else
    info "Skipping ACE-Step setup (--skip-acestep)"
    ACESTEP_DIR="${ACESTEP_DIR:-/path/to/ACE-Step-1.5}"
fi

# ---------------------------------------------------------------------------
# Step 4: Install ace-music dependencies
# ---------------------------------------------------------------------------
step "Installing ace-music dependencies"

if [[ "$EXFAT_DETECTED" == true ]]; then
    info "Using /tmp/wf-ace-venv for virtual environment (exFAT workaround)"
    UV_PROJECT_ENVIRONMENT=/tmp/wf-ace-venv uv sync 2>&1 | tail -5
else
    uv sync 2>&1 | tail -5
fi
success "Core dependencies installed"

if [[ "$WITH_STEMS" == true ]]; then
    info "Installing Demucs for stem separation..."
    if [[ "$EXFAT_DETECTED" == true ]]; then
        UV_PROJECT_ENVIRONMENT=/tmp/wf-ace-venv uv sync --extra stems 2>&1 | tail -5
    else
        uv sync --extra stems 2>&1 | tail -5
    fi
    success "Demucs installed"
fi

if [[ "$WITH_DEV" == true ]]; then
    info "Installing dev dependencies..."
    if [[ "$EXFAT_DETECTED" == true ]]; then
        UV_PROJECT_ENVIRONMENT=/tmp/wf-ace-venv uv sync --extra dev 2>&1 | tail -5
    else
        uv sync --extra dev 2>&1 | tail -5
    fi
    success "Dev dependencies installed (pytest, ruff)"
fi

# ---------------------------------------------------------------------------
# Step 5: Generate configuration files
# ---------------------------------------------------------------------------
step "Configuring ace-music"

# Generate .env
if [[ ! -f "${SCRIPT_DIR}/.env" ]]; then
    ACESTEP_DIR_ESCAPED="${ACESTEP_DIR//\//\\/}"
    sed "s|/path/to/ACE-Step-1.5|${ACESTEP_DIR}|g" "${SCRIPT_DIR}/.env.example" > "${SCRIPT_DIR}/.env"
    success "Created .env (from .env.example)"
else
    warn ".env already exists, not overwriting"
    # Check if it still has the placeholder
    if grep -q "/path/to/ACE-Step-1.5" "${SCRIPT_DIR}/.env"; then
        warn ".env still has placeholder ACESTEP_DIR. Updating..."
        sed -i '' "s|/path/to/ACE-Step-1.5|${ACESTEP_DIR}|g" "${SCRIPT_DIR}/.env"
        success "Updated ACESTEP_DIR in .env"
    fi
fi

# Generate config.toml
if [[ ! -f "${SCRIPT_DIR}/config.toml" ]]; then
    sed "s|/path/to/ACE-Step-1.5|${ACESTEP_DIR}|g" "${SCRIPT_DIR}/config.toml.example" > "${SCRIPT_DIR}/config.toml"
    success "Created config.toml (from config.toml.example)"
else
    warn "config.toml already exists, not overwriting"
    if grep -q "/path/to/ACE-Step-1.5" "${SCRIPT_DIR}/config.toml"; then
        warn "config.toml still has placeholder acestep_dir. Updating..."
        sed -i '' "s|/path/to/ACE-Step-1.5|${ACESTEP_DIR}|g" "${SCRIPT_DIR}/config.toml"
        success "Updated acestep_dir in config.toml"
    fi
fi

# ---------------------------------------------------------------------------
# Step 6: Create directory structure
# ---------------------------------------------------------------------------
step "Creating directory structure"

mkdir -p "${SCRIPT_DIR}/references/_default"
mkdir -p "${SCRIPT_DIR}/voice_samples"
mkdir -p "${SCRIPT_DIR}/output"

success "references/_default/"
success "voice_samples/"
success "output/"

# ---------------------------------------------------------------------------
# Step 7: Verify installation
# ---------------------------------------------------------------------------
step "Verifying installation"

RUN_CMD="uv run"
if [[ "$EXFAT_DETECTED" == true ]]; then
    RUN_CMD="UV_PROJECT_ENVIRONMENT=/tmp/wf-ace-venv uv run"
fi

# Test CLI entry point
if eval "$RUN_CMD ace-music --help" &>/dev/null; then
    success "ace-music CLI is working"
else
    error "ace-music CLI failed to start"
    exit 1
fi

# Test config show
if eval "$RUN_CMD ace-music config show" &>/dev/null; then
    success "ace-music config show works"
else
    warn "ace-music config show had issues (check your .env)"
fi

# Run tests if dev dependencies are installed
if [[ "$WITH_DEV" == true ]]; then
    info "Running test suite..."
    TEST_OUTPUT="$(eval "$RUN_CMD pytest tests/ -q" 2>&1 | tail -3)"
    echo "       $TEST_OUTPUT"
    if echo "$TEST_OUTPUT" | grep -q "passed"; then
        success "All tests passing"
    else
        warn "Some tests may have failed. Run: $RUN_CMD pytest tests/ -v"
    fi
fi

# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------
echo ""
echo -e "${BOLD}  ─────────────────────────────────────────────${NC}"
echo -e "${GREEN}${BOLD}  Setup complete!${NC}"
echo -e "${BOLD}  ─────────────────────────────────────────────${NC}"
echo ""
echo -e "  ${BOLD}ACE-Step directory:${NC}  $ACESTEP_DIR"
echo -e "  ${BOLD}Configuration:${NC}       ${SCRIPT_DIR}/.env"
echo -e "                       ${SCRIPT_DIR}/config.toml"

if [[ "$EXFAT_DETECTED" == true ]]; then
    echo ""
    echo -e "  ${YELLOW}${BOLD}exFAT note:${NC} Prefix all commands with:"
    echo -e "    export UV_PROJECT_ENVIRONMENT=/tmp/wf-ace-venv"
fi

echo ""
echo -e "  ${BOLD}Next steps:${NC}"
echo ""
echo "  1. Add a mastering reference track:"
echo "     $RUN_CMD ace-music references add pop /path/to/reference.flac"
echo ""
echo "  2. Start the ACE-Step server:"
echo "     $RUN_CMD ace-music server start"
echo ""
echo "  3. Generate music:"
echo "     $RUN_CMD ace-music generate \\"
echo "       --style \"Brazilian pop with acoustic guitar\" \\"
echo "       --lyrics lyrics.txt \\"
echo "       --voice voice_samples/my_voice.wav"
echo ""
