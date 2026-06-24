#!/bin/bash
# scripts/launchd/install.sh
set -euo pipefail

LA="$HOME/Library/LaunchAgents"
LOG_DIR="$HOME/Library/Logs/step2quant"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

mkdir -p "$LOG_DIR"

for plist in "$SCRIPT_DIR"/com.step2quant.*.plist; do
    name=$(basename "$plist")
    cp "$plist" "$LA/$name"
    launchctl unload "$LA/$name" 2>/dev/null || true
    launchctl load "$LA/$name"
    echo "loaded: $name"
done

echo
echo "Active step2Quant agents:"
launchctl list | grep step2quant || true
echo
echo "Trigger a manual run with:"
echo "  launchctl start com.step2quant.collector"
echo "  launchctl start com.step2quant.signals"
echo "  launchctl start com.step2quant.summarizer"
echo "  launchctl start com.step2quant.notifier"
