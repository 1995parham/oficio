#!/usr/bin/env bash
# Validate the marketplace and every plugin, as the plugins workflow does.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

# warnings that every plugin here has on purpose
allowed=(
    'version: No version specified'
)

status=0

validate() {
    local out warnings pattern
    claude plugin validate --strict "$1" >/dev/null 2>&1 && return 0
    if ! out="$(claude plugin validate "$1" 2>&1)"; then
        echo "$out"
        return 1
    fi
    warnings="$(awk '/^⚠ Found [0-9]+ warnings?:/ {on = 1; seen = 0; next}
        on && /❯/ {seen = 1; print; next}
        on && seen && /^[[:space:]]*$/ {on = 0}' <<<"$out")"
    for pattern in "${allowed[@]}"; do
        warnings="$(grep -vF -- "$pattern" <<<"$warnings")"
    done
    if [[ -n $warnings ]]; then
        echo "$out"
        return 1
    fi
}

for target in . plugins/*/; do
    echo "== $target"
    validate "$target" || status=1
done

# the marketplace validation passes even when an entry's source does not
# exist, so check the catalog and plugins/ against each other
while IFS=$'\t' read -r name source; do
    manifest="$source/.claude-plugin/plugin.json"
    if [[ ! -f $manifest ]]; then
        echo "marketplace.json: $name: $manifest does not exist"
        status=1
    elif [[ "$(jq -r .name "$manifest")" != "$name" ]]; then
        echo "$manifest: name is not '$name' as in marketplace.json"
        status=1
    fi
done < <(jq -r '.plugins[] | [.name, .source] | @tsv' .claude-plugin/marketplace.json)
for dir in plugins/*/; do
    dir="${dir%/}"
    jq -e --arg s "./$dir" 'any(.plugins[]; .source == $s)' .claude-plugin/marketplace.json >/dev/null || {
        echo "$dir is not listed in marketplace.json"
        status=1
    }
done

exit "$status"
