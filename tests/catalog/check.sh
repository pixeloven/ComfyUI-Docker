#!/usr/bin/env bash
# The catalog's publish checks that need comfyctl, run from the repository root:
#
#   1. comfy.yaml is exactly what `comfyctl fetch build` makes of models/
#   2. the publish gate (tests/catalog/gate.py)
#   3. `comfyctl fetch check` over a copy holding ONLY the published files, so a
#      reference to anything outside them cannot resolve by accident
#
# Offline. gitleaks runs separately (make catalog-gate, the CI step).
set -euo pipefail
cd "$(dirname "$0")/../.."
comfyctl() { (cd services && uv run --locked comfyctl "$@"); }

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

comfyctl fetch build ../models -O "$work/comfy.yaml" --header ../models/header.txt
cmp -s "$work/comfy.yaml" comfy.yaml || {
  echo "comfy.yaml is not what 'comfyctl fetch build models/' makes: rebuild it (see models/header.txt)" >&2
  diff -u comfy.yaml "$work/comfy.yaml" | head -40 >&2 || true
  exit 1
}

(cd services && uv run --locked python ../tests/catalog/gate.py ..)

mkdir "$work/pub"
cp -r models locks comfy.yaml comfy-lock.yaml "$work/pub/"
comfyctl fetch check "$work/pub/comfy.yaml" "$work/pub/comfy-lock.yaml"
for lock in "$work"/pub/locks/*.yaml; do
  comfyctl fetch check "$work/pub/comfy.yaml" "$lock" \
    --profile "$(basename "${lock%.yaml}")" --parent "$work/pub/comfy-lock.yaml"
done
echo "catalog checks: ok"
