#!/usr/bin/env bash
# The catalog's publish checks, run from anywhere (make catalog-gate, CI's
# validate-models job):
#
#   1. comfy.yaml is exactly what `comfyctl fetch build` makes of models/
#   2. the publish gate (tests/catalog/gate.py)
#   3. over a copy holding ONLY the published files, so a reference to anything
#      outside them cannot resolve by accident: `comfyctl fetch check` of the
#      manifest and its lock (which also checks every profile and capability
#      reference), of every profile lock against that lock, and gitleaks
#
# Offline apart from pulling the gitleaks image.
set -euo pipefail
cd "$(dirname "$0")/../.."
comfyctl() { (cd services && uv run --locked comfyctl "$@"); }

# Pinned by tag and digest, like the other CI tools.
GITLEAKS_IMAGE=ghcr.io/gitleaks/gitleaks:v8.30.1@sha256:c00b6bd0aeb3071cbcb79009cb16a60dd9e0a7c60e2be9ab65d25e6bc8abbb7f

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

# Run one named check. comfyctl's messages quote catalog values, and this runs in
# a public log, so in CI a failure names the check and leaves the detail to a
# local run; locally the detail is printed.
step() {
  local name="$1"; shift
  if ! "$@" > "$work/out.log" 2>&1; then
    echo "::error::catalog check failed: ${name}" >&2
    [ -n "${CI:-}" ] || cat "$work/out.log" >&2
    [ -z "${CI:-}" ] || echo "Rerun 'make catalog-gate' locally for the detail." >&2
    exit 1
  fi
}

step "comfy.yaml builds from models/" comfyctl fetch build ../models -O "$work/comfy.yaml" --header ../models/header.txt --output plain
cmp -s "$work/comfy.yaml" comfy.yaml || {
  echo "comfy.yaml is not what 'comfyctl fetch build models/' makes: rebuild it (see models/header.txt)" >&2
  exit 1
}

# The gate's own messages carry no catalog values, so they print as they are.
(cd services && uv run --locked python ../tests/catalog/gate.py ..)

mkdir "$work/pub"
cp -r models locks comfy.yaml comfy-lock.yaml "$work/pub/"
step "manifest and lock agree" comfyctl fetch check "$work/pub/comfy.yaml" "$work/pub/comfy-lock.yaml" --output plain
for lock in "$work"/pub/locks/*.yaml; do
  profile="$(basename "${lock%.yaml}")"
  step "profile ${profile}: lock matches the full lock" comfyctl fetch check "$work/pub/comfy.yaml" "$lock" \
    --profile "$profile" --parent "$work/pub/comfy-lock.yaml" --output plain
done

# One scanned root, stated: `gitleaks dir` takes a single path and quietly
# scans the working directory when given more. --redact keeps a finding's
# secret out of a public log.
if docker info > /dev/null 2>&1; then
  docker run --rm -v "$work/pub":/scan:ro "$GITLEAKS_IMAGE" dir --no-banner --redact /scan
else
  gitleaks dir --no-banner --redact "$work/pub"
fi
echo "catalog checks: ok"
