#!/bin/bash

# Script to automatically discover and run ESLint on frontend projects
# This script looks for package.json files with ESLint dependencies and lint scripts

set -e

# Colors for output
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to check if a directory has ESLint setup
has_eslint_setup() {
    local dir="$1"
    local package_json="$dir/package.json"
    
    # Check if package.json exists
    if [[ ! -f "$package_json" ]]; then
        return 1
    fi
    
    # Check if package.json has eslint dependency and lint script
    if command -v jq >/dev/null 2>&1; then
        # Use jq if available
        local has_eslint_dep=$(jq -r '(.devDependencies // {}) | has("eslint") or ((.dependencies // {}) | has("eslint"))' "$package_json")
        local has_lint_script=$(jq -r '(.scripts // {}) | has("lint")' "$package_json")
        
        if [[ "$has_eslint_dep" == "true" && "$has_lint_script" == "true" ]]; then
            return 0
        fi
    else
        # Fallback to grep if jq is not available
        if grep -q '"eslint"' "$package_json" && grep -q '"lint"' "$package_json"; then
            return 0
        fi
    fi
    
    return 1
}

# Find all directories with ESLint setup
eslint_dirs=()
for dir in frontend/*/; do
    if [[ -d "$dir" ]] && has_eslint_setup "$dir"; then
        eslint_dirs+=("$dir")
    fi
done

# If no ESLint directories found, exit successfully
if [[ ${#eslint_dirs[@]} -eq 0 ]]; then
    echo -e "${YELLOW}No frontend projects with ESLint setup found${NC}"
    exit 0
fi

# Run ESLint on each discovered directory
exit_code=0
for dir in "${eslint_dirs[@]}"; do
    dir_name=$(basename "$dir")
    echo -e "${YELLOW}Running ESLint on $dir_name...${NC}"
    
    if (cd "$dir" && npm run lint -- --fix); then
        echo -e "${GREEN}✓ ESLint passed for $dir_name${NC}"
    else
        echo -e "${RED}✗ ESLint failed for $dir_name${NC}"
        exit_code=1
    fi
    echo
done

exit $exit_code 