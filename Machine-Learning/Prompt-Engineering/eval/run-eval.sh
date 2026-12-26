#!/usr/bin/env bash
# Resumable: rerun to continue. Stops itself after 215 min; seeds are completed in order.
OUT=$(realpath -m "$OUT"); export OUT
cd "$(dirname "$0")"
timeout 12900 bash -c 'for i in $(seq 30); do python3 -I ab.py run -o "$OUT" -m qwen3.5:4b,gemma4:e4b,llama3.2:3b --seeds 3 -j 4 && break; sleep 10; done'
echo "exit $? rows $(wc -l < "$OUT")"
