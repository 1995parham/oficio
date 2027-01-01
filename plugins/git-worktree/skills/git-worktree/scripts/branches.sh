#!/usr/bin/env bash
# List local branches whose pull request merged at exactly the branch's commit.
# With --delete, delete them. Every other branch stays.
# Usage: branches.sh [--delete] [repository ...]   (default: the current directory)
set -uo pipefail

delete=""
if [[ ${1:-} == --delete ]]; then
    delete=1
    shift
fi

clean_repo() {
    local repo="$1" branch head worktree prs default
    git -C "$repo" rev-parse --git-dir >/dev/null 2>&1 || {
        echo "$repo: not a git repository" >&2
        return 1
    }
    default="$(git -C "$repo" symbolic-ref --quiet --short refs/remotes/origin/HEAD)"
    default="${default#origin/}"

    while IFS=$'\t' read -r branch head worktree; do
        # a branch that is checked out belongs to its worktree
        [[ -n $worktree ]] && continue
        case "$branch" in "$default" | main | master) continue ;; esac

        prs="$(cd "$repo" && gh pr list --head "$branch" --state all --limit 100 \
            --json number,state,headRefOid --jq '.[] | "\(.state) \(.headRefOid) \(.number)"' </dev/null 2>/dev/null)" || {
            echo "$repo: pull requests not checked for $branch, kept" >&2
            continue
        }
        grep -q '^OPEN ' <<<"$prs" && continue
        prs="$(grep -m1 "^MERGED $head " <<<"$prs")" || continue

        if [[ -z $delete ]]; then
            echo "MERGED    $repo $branch (#${prs##* }, $head)"
        elif git -C "$repo" branch --quiet -D "$branch"; then
            echo "DELETED   $repo $branch (#${prs##* }, was $head)"
        fi
    done < <(git -C "$repo" for-each-ref --format='%(refname:lstrip=2)%09%(objectname)%09%(worktreepath)' refs/heads)
}

status=0
[[ $# -eq 0 ]] && set -- .
# one job per repository, since nearly all the time is spent on the network
pids=()
for repo in "$@"; do
    clean_repo "$repo" &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid" || status=1; done
exit "$status"
