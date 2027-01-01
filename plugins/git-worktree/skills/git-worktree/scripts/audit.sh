#!/usr/bin/env bash
# Report which worktrees of a repository look finished. It fetches, and deletes nothing.
# Usage: audit.sh [repository ...]   (default: the current directory)
set -uo pipefail

# ignored paths that a build or an install makes again
regenerated='(^|/)(node_modules|\.venv|venv|__pycache__|target|dist|build|\.next|\.turbo|\.gradle|\.direnv|\.husky/_|\.[a-z]+_cache|\.DS_Store)(/|$)|\.pyc$'

here="$(pwd -P)"

audit() {
    local repo="$1" path="$2" head="$3" branch="$4" locked="$5" base="$6"
    local verdict note="" prs="" pr state number pr_head dirty ignored

    if [[ ! -d $path ]]; then
        verdict=GONE
        if [[ -z $(git -C "$repo" for-each-ref --contains "$head" --count=1 2>/dev/null) ]]; then
            note="commit ${head:0:9} is on no branch or tag; prune can lose it"
        else
            note="its commits are on a branch or tag"
        fi
        printf '%-9s %s [%s] %s\n' "$verdict" "$path" "${branch:-detached}" "$note"
        return
    fi

    if [[ -n $branch ]]; then
        if prs="$(cd "$path" && gh pr list --head "$branch" --state all --limit 20 \
            --json number,state,headRefOid --jq '.[] | "\(.state) \(.number) \(.headRefOid)"' 2>/dev/null)"; then
            # an open pull request wins, then a merged one
            pr="$(grep -m1 '^OPEN' <<<"$prs" || grep -m1 '^MERGED' <<<"$prs" || head -n1 <<<"$prs")"
        else
            pr=""
            note="pull requests not checked; "
        fi
        read -r state number pr_head <<<"$pr"
    fi

    case "${state:-}" in
    OPEN) verdict=KEEP note+="#$number is open" ;;
    MERGED)
        if [[ $pr_head == "$head" ]]; then
            verdict=FINISHED note+="#$number is merged"
        else
            verdict=CHECK note+="#$number is merged, but HEAD is not the commit it merged"
        fi
        ;;
    CLOSED) verdict=CHECK note+="#$number was closed without a merge" ;;
    *)
        if [[ -z $base ]]; then
            verdict=CHECK note+="no default branch to compare with"
        elif git -C "$path" merge-base --is-ancestor "$head" "$base"; then
            verdict=CHECK note+="no commits outside $base: merged, or only just started"
        else
            verdict=CHECK note+="$(git -C "$path" rev-list --count "$base..$head") commits outside $base, no pull request"
        fi
        ;;
    esac

    if ! dirty="$(git -C "$path" status --porcelain 2>/dev/null)"; then
        verdict=CHECK note+="; git status failed"
    elif [[ -n $dirty ]]; then
        [[ $verdict == FINISHED ]] && verdict=CHECK
        note+="; $(wc -l <<<"$dirty" | tr -d ' ') uncommitted files"
    fi
    ignored="$(git -C "$path" status --porcelain --ignored 2>/dev/null | sed -n 's/^!! //p' | grep -vE "$regenerated")"
    if [[ -n $ignored ]]; then
        [[ $verdict == FINISHED ]] && verdict=CHECK
        note+="; ignored files: $(head -n 5 <<<"$ignored" | paste -sd ' ' -)"
    fi
    if [[ -n $locked ]]; then
        verdict=KEEP note+="; locked"
    fi
    if [[ $here/ == "$path"/* ]]; then
        verdict=KEEP note+="; this session is in it"
    fi
    printf '%-9s %s [%s] %s\n' "$verdict" "$path" "${branch:-detached}" "$note"
}

audit_repo() {
    local repo="$1" base path="" head="" branch="" locked="" first=1 line
    git -C "$repo" rev-parse --git-dir >/dev/null 2>&1 || {
        echo "$repo: not a git repository" >&2
        return 1
    }
    git -C "$repo" fetch --quiet origin 2>/dev/null || echo "$repo: fetch failed, the result can be out of date" >&2
    base="$(git -C "$repo" symbolic-ref --quiet --short refs/remotes/origin/HEAD)" ||
        for base in origin/main origin/master ""; do
            [[ -n $base ]] && git -C "$repo" rev-parse --verify --quiet "$base" >/dev/null && break
        done

    # the first record is the main checkout; an empty line ends each record
    while IFS= read -r line; do
        case "$line" in
        "worktree "*) path="${line#worktree }" head="" branch="" locked="" ;;
        "HEAD "*) head="${line#HEAD }" ;;
        "branch "*) branch="${line#branch refs/heads/}" ;;
        locked*) locked=1 ;;
        "")
            [[ -z $path ]] && continue
            [[ $first ]] || audit "$repo" "$path" "$head" "$branch" "$locked" "$base" </dev/null
            first="" path=""
            ;;
        esac
    done < <(git -C "$repo" worktree list --porcelain; echo)
}

status=0
[[ $# -eq 0 ]] && set -- .
# one job per repository, since nearly all the time is spent on the network
pids=()
for repo in "$@"; do
    audit_repo "$repo" &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid" || status=1; done
exit "$status"
