#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PIPELINE_DIR="${REPO_ROOT}/pitch-studio/pipeline"
COMPILE_SCRIPT="${REPO_ROOT}/scripts/compile_scenes.py"
VOICE_SCRIPT="${PIPELINE_DIR}/generate_voices.py"
MP4_SCRIPT="${PIPELINE_DIR}/render_linear_mp4.py"
UV_BIN="${UV_BIN:-$(command -v uv || echo /Users/h/.local/bin/uv)}"
BUN_BIN="${BUN_BIN:-$(command -v bun || echo /Users/h/.bun/bin/bun)}"

MODE="sync"
STRICT_FLAG=()
BUILD_WEB=0
RENDER_MP4=0
VERIFY_FLAGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --check)
      MODE="check"
      shift
      ;;
    --watch)
      MODE="watch"
      shift
      ;;
    --strict)
      STRICT_FLAG=(--strict)
      shift
      ;;
    --strict-duration)
      VERIFY_FLAGS+=(--strict-duration)
      shift
      ;;
    --no-strict-v4-claims)
      VERIFY_FLAGS+=(--no-strict-v4-claims)
      shift
      ;;
    --build-web)
      BUILD_WEB=1
      shift
      ;;
    --render-mp4)
      RENDER_MP4=1
      shift
      ;;
    -h|--help)
      cat <<'EOF'
Usage: ./sync_scenes.sh [options]

Default (no options):
  Compile scenes/**/*.md -> config/story_script.json + scenes/index.json,
  re-voice only changed beats (SHA-256 cached Kokoro-82M), and run --verify.

Options:
  --check                 Verify scenes/ matches config/story_script.json and scenes/index.json
  --watch                 Watch scenes/**/*.md and incrementally re-voice on save
  --strict                Fail non-zero if a word-trigger cue is stale after text edits
  --strict-duration       Enforce the 170-220 s V4 pitch master duration window in --verify
  --no-strict-v4-claims   Skip forbidden V3 claim checks in --verify
  --build-web             Also rebuild pitch-studio/dist/ with Bun
  --render-mp4            Also re-render video/hexcell_pitch_1080p.mp4 and verify
EOF
      exit 0
      ;;
    *)
      echo "Unknown option: $1 (try --help)" >&2
      exit 2
      ;;
  esac
done

run_py() {
  "${UV_BIN}" run --python 3.12 --project "${PIPELINE_DIR}" python "$@"
}

if [[ "${MODE}" == "check" ]]; then
  exec "${UV_BIN}" run --python 3.12 --project "${PIPELINE_DIR}" python "${COMPILE_SCRIPT}" --check ${STRICT_FLAG[@]+"${STRICT_FLAG[@]}"}
fi

if [[ "${MODE}" == "watch" ]]; then
  exec "${UV_BIN}" run --python 3.12 --project "${PIPELINE_DIR}" python "${COMPILE_SCRIPT}" --watch ${STRICT_FLAG[@]+"${STRICT_FLAG[@]}"}
fi

echo "==> [1/3] Compiling scenes/**/*.md -> config/story_script.json + scenes/index.json"
run_py "${COMPILE_SCRIPT}" ${STRICT_FLAG[@]+"${STRICT_FLAG[@]}"}

echo "==> [2/3] Syncing local AI voices (SHA-256 incremental cache)"
run_py "${VOICE_SCRIPT}" --no-compile-scenes

echo "==> [3/3] Verifying audio, loudness, word timings, and captions"
run_py "${VOICE_SCRIPT}" --verify ${VERIFY_FLAGS[@]+"${VERIFY_FLAGS[@]}"}

if [[ "${BUILD_WEB}" -eq 1 ]]; then
  echo "==> Rebuilding pitch-studio web bundle"
  (cd "${REPO_ROOT}/pitch-studio" && "${BUN_BIN}" run build)
fi

if [[ "${RENDER_MP4}" -eq 1 ]]; then
  echo "==> Re-rendering linear 1080p MP4"
  run_py "${MP4_SCRIPT}" --render-fps 6 --workers 2 --eevee-samples 4 --res-pct 65
  run_py "${MP4_SCRIPT}" --verify
fi

echo "DONE: scenes/ synced cleanly."
