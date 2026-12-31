#!/usr/bin/env bash
# Kivora Official CLI Installer for macOS and Linux
# Usage:
#   curl -fsSL https://kivora.ubaidullahsaeed.me/install.sh | bash

set -euo pipefail

# ANSI color codes
BOLD='\033[1m'
PURPLE='\033[0;35m'
GREEN='\033[0;32m'
CYAN='\033[0;36m'
YELLOW='\033[0;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

if [ ! -t 1 ]; then
  BOLD=''
  PURPLE=''
  GREEN=''
  CYAN=''
  YELLOW=''
  RED=''
  NC=''
fi

echo -e "${PURPLE}${BOLD}"
echo "   _  ___                     "
echo "  | |/ (_)_ _____  _______ _  "
echo "  | ' <| \ V / _ \/ __/ _ \`/  "
echo "  |_|\_\_|\_/\___/_/  \_,_/   "
echo -e "${NC}"
echo -e "${BOLD}Kivora — The Local-First AI Study Copilot${NC}"
echo -e "Installing the native Kivora CLI onto your machine...\n"

OS="$(uname -s)"
ARCH="$(uname -m)"

case "$OS" in
  Darwin*)
    PLATFORM="macOS ($ARCH)"
    ;;
  Linux*)
    PLATFORM="Linux ($ARCH)"
    ;;
  *)
    echo -e "${RED}Error: Unsupported operating system '$OS'. Kivora CLI installer supports macOS and Linux.${NC}" >&2
    echo "For Windows, please use the direct Kivora Windows Setup installer." >&2
    exit 1
    ;;
esac

echo -e "Detected platform: ${CYAN}${PLATFORM}${NC}"

# Check for uv (Astral) package manager, install if missing
if ! command -v uv >/dev/null 2>&1; then
  # Check common user bin locations
  if [ -x "$HOME/.local/bin/uv" ]; then
    export PATH="$HOME/.local/bin:$PATH"
  elif [ -x "$HOME/.cargo/bin/uv" ]; then
    export PATH="$HOME/.cargo/bin:$PATH"
  fi
fi

if ! command -v uv >/dev/null 2>&1; then
  echo -e "Astral 'uv' is required for standalone isolated execution."
  echo -e "Installing 'uv' via official standalone installer..."
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
fi

if ! command -v uv >/dev/null 2>&1; then
  echo -e "${RED}Error: Failed to install or locate 'uv'. Please install uv manually: https://docs.astral.sh/uv/${NC}" >&2
  exit 1
fi

echo -e "${GREEN}✓${NC} Found uv: $(uv --version)"

# A wheel URL must end in a valid wheel filename (name-version-py3-none-any.whl)
# or uv refuses to install from it. Resolve the current version first.
if [ -n "${KIVORA_WHEEL_URL:-}" ]; then
  WHEEL_URL="$KIVORA_WHEEL_URL"
else
  REPO="ubaidull123/Kivora"
  if ! metadata="$(curl -fsSL --retry 2 --max-time 30 "https://api.github.com/repos/$REPO/releases/latest")"; then
    echo "Cannot read GitHub releases. Set KIVORA_WHEEL_URL to a downloaded versioned wheel." >&2
    exit 1
  fi
  VERSION="$(printf '%s\n' "$metadata" | sed -nE 's/.*"tag_name"[[:space:]]*:[[:space:]]*"v([0-9]+\.[0-9]+\.[0-9]+)".*/\1/p')"
  if ! [[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
    echo "No stable Kivora version found in GitHub release metadata." >&2
    exit 1
  fi
  WHEEL_URL="https://github.com/$REPO/releases/download/v$VERSION/kivora-$VERSION-py3-none-any.whl"
fi

echo -e "Downloading and installing Kivora..."
uv tool install --reinstall --python 3.12 "$WHEEL_URL"

# Ensure PATH is configured
uv tool update-shell >/dev/null 2>&1 || true

echo -e "\n${GREEN}${BOLD}✓ Kivora installed successfully!${NC}\n"
echo -e "${BOLD}How to run Kivora from your terminal:${NC}"
echo -e "  ${CYAN}${BOLD}kivora${NC}                  Launch Kivora (prompts for Desktop window or Browser)"
echo -e "  ${CYAN}${BOLD}kivora --web${NC}            Open Kivora directly in your default web browser"
echo -e "  ${CYAN}${BOLD}kivora --desktop${NC}        Open Kivora in the native desktop window"
echo -e "  ${CYAN}${BOLD}kivora setup${NC}            Open the three-step install & sign-in wizard (/setup)"
echo -e "  ${CYAN}${BOLD}kivora --headless${NC}       Start local API server only (http://127.0.0.1:4317)"
echo -e "  ${CYAN}${BOLD}kivora --port 8080${NC}      Start Kivora on a custom local port"
echo -e "  ${CYAN}${BOLD}kivora --data-dir PATH${NC}  Run in portable mode with a custom workspace folder"
echo -e "  ${CYAN}${BOLD}kivora --help${NC}           View all CLI flags and options"
echo
echo -e "${BOLD}First-time launch:${NC}"
echo -e "  Run ${CYAN}${BOLD}kivora${NC} (or ${CYAN}${BOLD}kivora --web${NC}) to open the setup wizard:"
echo -e "  1. Optional sign-in  ->  2. Profile & Workspace  ->  3. Optional AI setup"
echo
echo -e "${YELLOW}Note:${NC} If 'kivora' is not found in your current shell session, run:"
echo -e "  ${BOLD}export PATH=\"\$HOME/.local/bin:\$PATH\"${NC}   (or restart your terminal / run ${BOLD}source ~/.zshrc${NC} or ${BOLD}source ~/.bashrc${NC})"
