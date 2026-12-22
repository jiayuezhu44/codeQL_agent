#!/usr/bin/env bash

set -o pipefail

list_file="${1:-logs/paper176_incomplete.txt}"
log_file="${2:-logs/paper176_resume_$(date +%Y%m%d-%H%M%S).log}"

if [[ ! -f "$list_file" ]]; then
    echo "CVE list not found: $list_file" >&2
    exit 2
fi

total=$(grep -cve '^[[:space:]]*$' "$list_file")
i=0

while IFS= read -r id || [[ -n "$id" ]]; do
    id="${id%$'\r'}"
    [[ -z "$id" ]] && continue

    i=$((i + 1))
    echo
    echo "===== [$i/$total] $id ====="
    python3 -u scripts/build_codeql_dbs.py --cve-id "$id"
done < "$list_file" 2>&1 | tee "$log_file"
