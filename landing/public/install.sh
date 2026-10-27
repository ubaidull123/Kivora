#!/usr/bin/env bash
# Kivora Official CLI Installer for macOS and Linux
# Usage:
#   curl -fsSL https://dist-eight-rho-84.vercel.app/install.sh | bash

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

# Default wheel download endpoint
WHEEL_URL="${KIVORA_WHEEL_URL:-https://dist-eight-rho-84.vercel.app/downloads/kivora-0.1.0-py3-none-any.whl}"

echo -e "Downloading and installing Kivora..."
uv tool install --force --reinstall --no-cache --python 3.12 "$WHEEL_URL"

# Ensure PATH is configured
uv tool update-shell >/dev/null 2>&1 || true

echo -e "\n${GREEN}${BOLD}✓ Kivora installed successfully!${NC}\n"
echo -e "To launch Kivora, run:"
echo -e "  ${CYAN}${BOLD}kivora${NC}\n"
echo -e "Additional commands:"
echo -e "  ${BOLD}kivora --web${NC}        Launch Kivora in your default browser"
echo -e "  ${BOLD}kivora --headless${NC}   Start API server in background without GUI"
echo -e "  ${BOLD}kivora --help${NC}       View all options and configuration flags"
echo
echo -e "${YELLOW}Note:${NC} If 'kivora' is not recognized immediately, restart your terminal or run:"
echo -e "  ${BOLD}source ~/.zshrc${NC}  (or ~/.bashrc)"
