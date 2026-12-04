#!/usr/bin/env bash
set -euo pipefail

PLUGIN_DIR="${HOME}/.local/share/rhythmbox/plugins/simple-eq"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Installing Rhythmbox Simple Graphic Equalizer plugin..."
mkdir -p "${PLUGIN_DIR}"

if [[ ! -f "${SCRIPT_DIR}/simple-eq.plugin" ]]; then
    echo "Error: simple-eq.plugin not found in ${SCRIPT_DIR}" >&2
    exit 1
fi

if [[ ! -f "${SCRIPT_DIR}/simple-eq.py" ]]; then
    echo "Error: simple-eq.py not found in ${SCRIPT_DIR}" >&2
    exit 1
fi

cp "${SCRIPT_DIR}/simple-eq.plugin" "${PLUGIN_DIR}/simple-eq.plugin"
cp "${SCRIPT_DIR}/simple-eq.py" "${PLUGIN_DIR}/simple-eq.py"

if command -v gst-inspect-1.0 >/dev/null 2>&1; then
    if ! gst-inspect-1.0 equalizer-10bands >/dev/null 2>&1; then
        echo "Warning: GStreamer 'equalizer-10bands' not found."
        echo "On Linux Mint, install it with:"
        echo "  sudo apt update && sudo apt install -y gstreamer1.0-plugins-good"
    else
        echo "GStreamer 'equalizer-10bands' is available."
    fi
fi

echo "Installed to ${PLUGIN_DIR}."
echo "Restart Rhythmbox and enable 'Simple Graphic Equalizer' under Plugins if required."
