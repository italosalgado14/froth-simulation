#!/usr/bin/env bash
# run_pipeline.sh — Full dataset generation pipeline
# Usage: bash run_pipeline.sh
#
# Steps:
#   1. Clean previous dataset
#   2. Generate dataset (headless Blender + Cycles GPU)
#   3. Convert EXR → PNG masks
#   4. Verify dataset & show results

set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_ROOT"

CONFIG="config/dataset_config.json"

echo "============================================"
echo " Froth Simulation — Full Pipeline"
echo "============================================"
echo "Config: $CONFIG"
echo ""

# ── Step 1: Clean previous dataset ────────────────────────────────
echo "──── Step 1/4: Cleaning previous dataset ────"
uv run python tools/clean_dataset.py --all
echo ""

# ── Step 2: Generate dataset (headless Blender) ──────────────────
echo "──── Step 2/4: Generating dataset (Blender headless) ────"
blender --background --python blender/scripts/generate_dataset.py
echo ""

# ── Step 3: Convert EXR → PNG masks ──────────────────────────────
echo "──── Step 3/4: Converting EXR → PNG masks ────"
uv run python tools/exr_to_png_mask.py
echo ""

# ── Step 4: Verify dataset & show results ─────────────────────────
echo "──── Step 4/4: Verifying dataset ────"
uv run python tools/verify_dataset.py
echo ""

echo "============================================"
echo " Pipeline complete!"
echo " Output: dataset/"
echo "============================================"

# Open the verification grid image if a viewer is available
GRID_IMG="dataset/analysis/verification_grid.png"
if [ -f "$GRID_IMG" ]; then
    if command -v xdg-open &>/dev/null; then
        xdg-open "$GRID_IMG" &
    elif command -v eog &>/dev/null; then
        eog "$GRID_IMG" &
    fi
fi
