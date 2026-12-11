#!/bin/bash
set -e

LOCK_DIR="/tmp/ashirwadparser_sync.lock"
if ! mkdir "$LOCK_DIR" 2>/dev/null; then
  exit 0
fi
trap 'rmdir "$LOCK_DIR"' EXIT

export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH"
cd /Users/shubhthakkar/youtube_topic_parser

# Pull any remote commits (e.g. from GitHub Actions) before scanning
git pull --rebase --autostash origin main >/dev/null 2>&1 || true

/Users/shubhthakkar/youtube_topic_parser/venv/bin/python3 -u indexer.py --once --sync
