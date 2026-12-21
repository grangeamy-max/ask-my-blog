#!/usr/bin/env bash
# Ask My Blog - Part 7, Step 6
# Bring the search up to date with the blog: the Part 2-4 pipeline, in order.
#
# Every step only does work when something has changed:
#   fetch + clean  - always run (free: the WordPress API and local Python)
#   load           - MERGE only updates posts whose "modified" date has changed
#   chunk          - only re-chunks posts that were updated or are new
#   embed          - only embeds chunks that don't have an embedding yet
# So on a night with no new or edited posts, nothing is sent to OCI Generative AI.
#
# Run by hand from the root of the repo:   bash refresh.sh
# Run every night by the ask-my-blog-refresh systemd timer.

set -euo pipefail                 # stop at the first step that fails

cd "$(dirname "$0")"              # the repo folder, wherever this is run from
mkdir -p data

PYTHON=.venv/bin/python

echo "=== Ask My Blog refresh: $(date '+%Y-%m-%d %H:%M:%S') ==="
for step in fetch_posts clean_posts load_posts chunk_posts embed_chunks; do
    echo
    echo "--- ${step}.py ---"
    "$PYTHON" "${step}.py"
done
echo
echo "=== Refresh finished: $(date '+%Y-%m-%d %H:%M:%S') ==="