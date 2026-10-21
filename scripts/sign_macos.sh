#!/usr/bin/env bash
# Sign the macOS app when CODESIGN_IDENTITY is configured.
# For a real release, use a Developer ID Application certificate and notarize.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP="$ROOT/dist/Kivora.app"

if [[ ! -d "$APP" ]]; then
  echo "Build the app first with: pnpm build" >&2
  exit 1
fi

IDENTITY="${CODESIGN_IDENTITY:--}"
if [[ "$IDENTITY" == "-" ]]; then
  echo "Signing ad-hoc (no CODESIGN_IDENTITY configured)."
  codesign --force --deep --sign - "$APP"
else
  codesign --force --deep --options runtime --timestamp --sign "$IDENTITY" "$APP"
fi

codesign --verify --deep --strict --verbose=2 "$APP"
echo "Signed: $APP"
