#!/bin/bash
# Batch validation script.
# Runs validate-svg.sh against any SVGs already present in test-output/.
# Use this after hand-authoring sample SVGs (one per style) for regression
# review. This script does not render — rendering is Claude's job per
# SKILL.md.

set -euo pipefail

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

SKILL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TEST_DIR="${SKILL_DIR}/test-output"

echo -e "${BLUE}=== Diagram - Batch Validation ===${NC}"
echo "Test directory: $TEST_DIR"
echo ""

if [ ! -d "$TEST_DIR" ]; then
    echo -e "${YELLOW}⚠ Test directory not found: $TEST_DIR${NC}"
    echo "Hand-author one SVG per style under that path, then re-run."
    exit 0
fi

STYLES=(1 2 3 4 5 6 7)
STYLE_NAMES=("Flat Icon" "Dark Terminal" "Blueprint" "Notion Clean" "Glassmorphism" "Claude Official" "OpenAI Official")

TOTAL=0
PASSED=0
FAILED=0

for i in "${!STYLES[@]}"; do
    STYLE="${STYLES[$i]}"
    STYLE_NAME="${STYLE_NAMES[$i]}"

    echo -e "\n${YELLOW}Style $STYLE: $STYLE_NAME${NC}"

    STYLE_FILE=$(find "${SKILL_DIR}/references" -maxdepth 1 -type f -name "style-${STYLE}-*.md" | head -n 1)
    if [ -z "${STYLE_FILE:-}" ] || [ ! -f "$STYLE_FILE" ]; then
        echo -e "${RED}✗ Style reference not found${NC}"
        FAILED=$((FAILED + 1))
        TOTAL=$((TOTAL + 1))
        continue
    fi
    echo -e "${GREEN}✓ Style file found${NC}"

    SVG_FILES=$(find "$TEST_DIR" -maxdepth 1 -type f -name "*style${STYLE}*.svg" 2>/dev/null | sort || true)
    if [ -z "$SVG_FILES" ]; then
        echo -e "${YELLOW}⚠ No SVGs matching *style${STYLE}*.svg in $TEST_DIR${NC}"
        continue
    fi

    while IFS= read -r SVG_FILE; do
        BASENAME=$(basename "$SVG_FILE")
        echo -n "  Validating $BASENAME... "
        TOTAL=$((TOTAL + 1))
        if "${SKILL_DIR}/scripts/validate-svg.sh" "$SVG_FILE" > /dev/null 2>&1; then
            echo -e "${GREEN}✓ Pass${NC}"
            PASSED=$((PASSED + 1))
        else
            echo -e "${RED}✗ Fail${NC}"
            FAILED=$((FAILED + 1))
            "${SKILL_DIR}/scripts/validate-svg.sh" "$SVG_FILE" 2>&1 | grep -E "✗|Error" | sed 's/^/    /' || true
        fi
    done <<< "$SVG_FILES"
done

echo ""
echo "========================================"
echo -e "${BLUE}Validation Summary${NC}"
echo "----------------------------------------"
echo "Total: $TOTAL"
echo -e "${GREEN}Passed: $PASSED${NC}"
echo -e "${RED}Failed: $FAILED${NC}"

if [ "$FAILED" -eq 0 ]; then
    exit 0
else
    exit 1
fi
