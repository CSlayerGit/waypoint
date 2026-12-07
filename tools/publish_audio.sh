#!/usr/bin/env bash
# Record an edition and publish it to the `audio` branch, keeping only the newest KEEP days.
# The branch is rebuilt as a single commit each time, so audio never piles up in git history.
# Usage: tools/publish_audio.sh YYYY-MM-DD [/path/to/waypoint]   (env: KEEP=14 VOICE=af_heart)
set -euo pipefail
DATE="$1"; SITE="$(cd "${2:-$(dirname "$0")/..}" && pwd)"; KEEP="${KEEP:-14}"; VOICE="${VOICE:-af_heart}"
REMOTE="$(git -C "$SITE" remote get-url origin)"
WORK="$(mktemp -d)"; KEPT="$WORK/kept"; NEW="$WORK/new"; mkdir -p "$KEPT/audio"
# 1. get what's on the audio branch now (if it exists)
if git ls-remote --exit-code --heads "$REMOTE" audio >/dev/null 2>&1; then
  git clone -q --depth 1 --branch audio "$REMOTE" "$WORK/old" && cp -r "$WORK/old/audio/." "$KEPT/audio/" 2>/dev/null || true
fi
# 2. record today's edition
python3 "$SITE/tools/narrate.py" --date "$DATE" --site "$SITE" --out "$KEPT" --voice "$VOICE"
# 3. keep only the newest KEEP days
ls -1 "$KEPT/audio" | sort -r | tail -n +"$((KEEP+1))" | while read -r d; do rm -rf "$KEPT/audio/$d"; done
# 4. publish as a single fresh commit
mkdir -p "$NEW" && cd "$NEW" && git init -q -b audio && cp -r "$KEPT/audio" . 
printf "Audio for Waypoint editions (last %s days), rebuilt daily.\n" "$KEEP" > README.md
git add -A && git -c user.name="Claude" -c user.email="noreply@anthropic.com" commit -q -m "Audio up to $DATE"
git push -q -f "$REMOTE" audio:audio
echo "published audio for $(ls -1 audio | wc -l) day(s)"
