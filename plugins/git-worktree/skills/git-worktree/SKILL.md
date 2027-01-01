---
name: git-worktree
description: Use when a second task arrives while the working tree is dirty, when asked to work on several features, fixes or reviews at once, when a hotfix or PR review must not disturb work in progress, when a long build or test run must keep owning the checkout, when parallel agents would edit the same files, when a pull request has merged and its worktree or local branch is left over, or when asked to review, clean up or delete old worktrees or merged branches. Keeps concurrent changes in separate git worktrees instead of stashing or branch-hopping, and says when not to (a repository that several sessions commit straight to main). Covers naming, Claude sessions, moving, repairing and cleaning up worktrees.
---

# git worktree — one repo, many checkouts

Use this skill the moment a repository has **more than one change in flight**. The default reflex — `git stash`, or committing a half-finished WIP so you can jump branches — serializes work that is naturally parallel and loses context every time you switch. A worktree gives each change its own directory, its own index, and its own HEAD, all backed by a single `.git` object store.

## Mental model — read this first

- **A worktree is an extra checkout, not an extra clone.** `git worktree add` creates a directory whose `.git` is a *file* pointing back into `<main-repo>/.git/worktrees/<name>`. Objects, packs, and most refs are shared, so a worktree costs working-tree bytes only — not another copy of history.
- **Per worktree:** `HEAD`, the index, the working tree, `MERGE_HEAD`/rebase and bisect state, `refs/bisect/*`, `refs/worktree/*`, and (only if `extensions.worktreeConfig=true`) `git config --worktree` values.
- **Shared across every worktree:** objects, `refs/heads/*`, `refs/remotes/*`, tags, hooks (`.git/hooks`), repo `config`, and — the surprising one — **`refs/stash`**. A stash pushed in one worktree shows up in `git stash list` in all of them.
- **A branch can be checked out in exactly one worktree at a time.** A second attempt fails with `fatal: '<branch>' is already used by worktree at <path>`. This is a feature: it makes "which directory is that branch in?" answerable by `git worktree list`.
- **Untracked and ignored files do not come along.** A fresh worktree has no `.env`, no `node_modules`, no `.venv`, no `vendor/`, no `target/`, no `.direnv`. Budget one setup step per worktree (see [Bootstrapping a new worktree](#bootstrapping-a-new-worktree)).
- **The main checkout is just a worktree too.** It's the first row of `git worktree list`, and nothing else about it is special.

## When to reach for a worktree

| Situation | Do this | Why |
|---|---|---|
| Second unrelated task arrives, working tree is dirty | **New worktree** | No stash, no WIP commit; the in-progress change keeps its exact state |
| Urgent hotfix on `main` while mid-feature | **New worktree off `origin/main`** | Fix, test, and push without touching the feature checkout |
| Reviewing a colleague's PR / Gerrit CL | **New worktree** (see [Review worktrees](#review-worktrees)) | Build and run their branch while yours stays live |
| Long build, test suite, or dev server pinning the checkout | **New worktree for the edits** | The running process keeps a stable tree |
| Comparing two branches by running both | **One worktree each** | Two servers on two ports, side by side |
| Several agents editing files in parallel | **One worktree per agent** | Concurrent writes never collide |
| Bisecting while continuing to work | **New worktree for the bisect** | Bisect state is per-worktree |
| Same branch, one small fix, tree is clean | **Just commit** | A worktree would be pure overhead |
| Quick read-only peek at another branch | `git show <branch>:<file>` / `git log` | No checkout needed at all |
| A stack of dependent commits on one topic | **One branch, one worktree** | Dependent work is not parallel work |

Rule of thumb: **independent changes → separate worktrees; dependent changes → one worktree.** If two pieces of work would sensibly land in two different pull requests, they deserve two worktrees.

## When not to: a repository committed straight to `main`

Some repositories have no branches in daily use, for example a dotfiles repository, a notes vault or a password store. Several Claude sessions and several machines commit to `main` in the same checkout, often at the same time. A worktree is the wrong tool there, because the work would land on a branch nobody merges. In such a repository:

- **Stay in the checkout.** Do not create a worktree or a branch unless the user asks for one.
- **Commit only your own paths**: `git add <the files you changed>`, never `git add -A` or `git commit -a`. A file you did not change belongs to another session; leave it modified and say that you did.
- **Pull before you push**: `git pull --rebase --autostash`, then push. The remote often moves during a session.
- **Do not stash** to get a clean tree: `refs/stash` is shared, and another session's work is in that tree too.

How to tell: the repository's `CLAUDE.md` says commits go to `main`, or `git log --oneline -20` shows no merge commits and no pull-request numbers.

## Layout and naming

**A worktree made by hand is a sibling of its repository, named `<repo>-<topic>`.** The topic is the branch name without its prefix:

```bash
~/Documents/Git/acme/acme-infrastructure/             # main checkout, on main
~/Documents/Git/acme/acme-infrastructure-media-db/    # branch feat/media-db
~/Documents/Git/acme/acme-infrastructure-bump-deps/   # branch chore/bump-deps

git worktree add ../acme-infrastructure-media-db -b feat/media-db origin/main
```

The name says which repository the directory is a checkout of, it sorts beside that repository in `ls` and in shell completion, and `git worktree list` reads like a to-do list. A name such as `infra-media` among a dozen repositories says none of that.

**A worktree a Claude session makes for its own work goes under `.claude/worktrees/`**, through `EnterWorktree` (see [Inside Claude Code](#inside-claude-code)). Claude Code names it, copies the files `.worktreeinclude` lists, and removes it.

Do not nest a hand-made worktree inside the repository. Language servers, linters, test runners and file watchers scan it as project source, which gives duplicate symbols and tests that run twice. The same holds for `.claude/worktrees/`: keep it out of every scanning tool's scope, and out of git with a line in `.gitignore`.

A script that finds repositories by a `.git` *directory* does not see a worktree, which has a `.git` *file*. Such a script never lists a sibling worktree for cleanup.

## Core commands

```bash
# Create: new branch off an explicit base (the common case)
git worktree add ../<repo>-<topic> -b <branch> origin/main

# Create: check out a branch that already exists
git worktree add ../<repo>-<topic> <existing-branch>

# Create: no branch name — git DWIMs a branch named after the directory
git worktree add ../<repo>-spike          # -> new branch "<repo>-spike"

# Create: detached, for a tag/SHA or a branch already checked out elsewhere
git worktree add --detach ../<repo>-check v1.4.2

# Inventory
git worktree list
git worktree list --porcelain             # machine-readable; marks "prunable"

# Tear down (refuses if dirty; --force overrides)
git worktree remove ../<repo>-<topic>
git branch -d <branch>                    # remove does NOT delete the branch

# Housekeeping
git worktree prune -v                     # after a manual rm -rf
git worktree move <from> <to>             # never plain `mv` a worktree
git worktree repair                        # after the repo or worktree was moved
git worktree lock <path> --reason "on external drive"
```

`git fetch`, `git push`, and remote config are shared — fetch once from any worktree and every other one sees the new `origin/*` refs.

### Review worktrees

Reviewing someone else's branch is the highest-value worktree use, because it is inherently a *second* concurrent change:

```bash
git fetch origin
git worktree add --detach ../<repo>-review origin/pr-branch   # detached: no branch lock
# ... build, run, read ...
git worktree remove --force ../<repo>-review
```

For GitHub: `gh pr checkout <N>` inside a dedicated review worktree. For Gerrit, fetch the patch-set ref first, then `git worktree add ../<repo>-review-<CL> FETCH_HEAD`.

## Bootstrapping a new worktree

A fresh worktree contains **only tracked files**. Whatever the repo needs that is gitignored has to be recreated. Do this immediately after `add`, before concluding "the build is broken":

```bash
NEW=../<repo>-<topic>
cp .env .env.local "$NEW"/ 2>/dev/null      # secrets/config — never tracked
git submodule update --init --recursive     # run *inside* the new worktree
```

For a repository where Claude sessions make worktrees, list those files once in a `.worktreeinclude` at the repository root (`.gitignore` syntax): Claude Code then copies them into every worktree it creates. A hand-made worktree still needs the `cp`.

Then the ecosystem step, run inside the new worktree:

| Stack | Command | Notes |
|---|---|---|
| Node | `npm ci` / `pnpm install` | pnpm's content-addressed store makes this cheap; npm re-copies everything |
| Python | `uv sync` / `python -m venv .venv && pip install -e .` | Never symlink one `.venv` across worktrees — paths are baked in |
| Go | nothing | Module and build caches are global (`GOMODCACHE`, `GOCACHE`) |
| Rust | nothing required | `target/` rebuilds; `CARGO_TARGET_DIR` shared across worktrees saves the most time here |
| Java/Gradle | nothing | Gradle cache is in `~/.gradle` |
| direnv | `direnv allow` | Each new directory needs its own approval |
| pre-commit | `pre-commit install` not needed | Hooks live in the shared `.git/hooks` |

If this bootstrap is more than two commands, put it in a repo script (`just worktree <topic>`, `scripts/new-worktree.sh`) so it's one step.

## Inside Claude Code

- **Offer a worktree; do not move into one unasked.** When this skill applies, say that a worktree fits and which one, and create or enter it when the user agrees or asked for it. Moving the session changes where every later command runs, so it is the user's call.
- **`EnterWorktree`** creates a worktree under `.claude/worktrees/<name>/` on a new branch `worktree-<name>` and moves the session into it. The base follows the `worktree.baseRef` setting: `fresh` (the default) branches from the remote's default branch, `head` from the current local HEAD. Pass `path` instead of `name` to step into a worktree that exists already, a hand-made sibling included.
- **`ExitWorktree`** returns to the original directory: `action: "keep"` leaves the directory and branch (the work continues later), `action: "remove"` deletes both. `remove` refuses while uncommitted work or unmerged commits exist unless `discard_changes: true`: read what it lists and confirm with the user before you force it.
- **Subagents**: pass `isolation: "worktree"` to the `Agent` tool (or to `agent()` in a workflow) when several agents will write files at the same time. Each gets a temporary worktree that is removed when the agent ends without changes. It costs setup time and disk per agent, so use it for parallel *writers*, never for read-only explorers.
- **Claude Code never removes a worktree made with `git worktree add`.** Cleaning those up is yours ([Cleanup discipline](#cleanup-discipline)).

### What a worktree shares with the main checkout

| Thing | In a worktree | Source |
| --- | --- | --- |
| Project memory (`~/.claude/projects/<project>/memory`) | shared: every worktree of a repository uses the same directory | documented |
| `.claude/settings.local.json` (where per-repository plugins are enabled) | read from the main checkout's root, for both kinds of worktree | documented |
| Local-scope MCP servers | very likely **missing**: they are stored per path in `~/.claude.json`, and the worktree is a new path | inferred, the documentation does not say |
| Gitignored files (`.env`, `node_modules`, `.venv`) | missing, unless `.worktreeinclude` lists them and Claude Code made the worktree | documented |

When a session in a worktree needs a local-scope MCP server and does not have it, register the server for the worktree's path too (`claude mcp add --scope local` in the worktree), or run the script that registers your servers again.

## Cleanup discipline

Worktrees are cheap to create and easy to forget. Remove each one when its branch merges, and run a cleanup pass now and then for the ones that were missed.

### When to run a cleanup pass

- **Before you create a worktree**, when the repository already has three or more besides the main checkout.
- **After a pull request merges.** If it was not made from a worktree, only step 5 applies.
- **When the user asks**, or complains about disk space or stray directories.

Run it at most once per session and repository unless the user asks, and finish the user's task first. A skill runs only when a session loads it, so it cannot keep a calendar. If the user wants a fixed rhythm, offer a scheduled task on their own machine: a cloud task does not see local worktrees.

### The pass

1. **Audit.** The script next to this file fetches, reads and deletes nothing. Give it one or more repositories:

   ```bash
   <this skill's directory>/scripts/audit.sh ~/Documents/Git/acme/*/
   ```

   A sibling worktree given as an argument reports its whole repository again, so pass main checkouts (the ones whose `.git` is a directory).

   | Verdict | Meaning | Do |
   |---|---|---|
   | `FINISHED` | Its pull request merged at exactly this commit, and nothing else is in the directory | Remove it if the user asked for a cleanup; otherwise list it and offer |
   | `CHECK` | Uncommitted or ignored files, commits after the merge, a closed pull request, or none | Look inside (step 2), then ask |
   | `KEEP` | Open pull request, locked, or the current session is in it | Leave it |
   | `GONE` | The directory no longer exists, only git's record of it | `git worktree prune -v`, unless the note says its commit is on no branch: then offer to save it with `git branch <name> <sha>` first |

   Without `gh`, or on a host other than GitHub, nothing is `FINISHED`. `git branch --merged` does not fill the gap: after a squash merge the branch's own commits are never in `main`.

2. **Look inside each `CHECK`.** Say what the leftover is, not only that it exists. Uncommitted edits are often a formatter's output (format the committed file and compare) or an early version of something that shipped later (compare with `origin/main`). Report "only formatting" or "already in main" only after that comparison.

3. **Check that nobody is working there.** Another session or a dev server can own a finished-looking worktree: `lsof -d cwd -Fn | grep -F "n<absolute path>"` prints the current directories of processes in it. Leave it if there are any.

4. **Remove, without `--force`:** `git worktree remove <path>`. It never touches the branch.

5. **Delete the merged local branches**, those that never had a worktree included:

   ```bash
   <this skill's directory>/scripts/branches.sh --delete ~/Documents/Git/acme/*/
   ```

   No need to ask: it deletes a branch only when its pull request merged at exactly the branch's commit, so nothing is lost, and it prints each commit, so `git branch <name> <sha>` brings one back. It keeps every other branch: an open or closed pull request, commits after the merge, no pull request, or checked out in a worktree. Ask before you delete any of those. It does not touch branches on the remote. Without `--delete` it only lists.

6. **Report** what you removed, what you kept and why, and what needs an answer.

## Before you remove anything

Confirm with the user before `git worktree remove --force` and before `ExitWorktree` with `discard_changes: true`: both destroy uncommitted work.

`git worktree remove` without `--force` refuses modified and untracked files, but **it deletes ignored files without a word**: a `.env` with local secrets, a local database, logs. The audit lists the ignored files that no install or build makes again. Copy out what matters before you remove the worktree.

## Pitfalls — quick reference

| Symptom | Cause | Fix |
|---|---|---|
| `fatal: '<branch>' is already used by worktree at <path>` | A branch may only be checked out once | `git worktree list` to find it and work there, or use `--detach`, or make a new branch |
| New worktree won't build — missing config, modules, or venv | Untracked/ignored files aren't copied | Copy `.env`, re-run the install step ([Bootstrapping](#bootstrapping-a-new-worktree)) |
| `git worktree remove` → `contains modified or untracked files` | Uncommitted work would be lost | Inspect it, then commit/stash, or `--force` once you're sure |
| Branch still around after removing its worktree | `remove` deletes the checkout, not the ref | `git branch -d <branch>` (or `-D` if unmerged and intended) |
| Deleted the directory with `rm -rf`; `git worktree list` still shows it as `prunable` | Admin metadata under `.git/worktrees/` survives | `git worktree prune -v` |
| Worktree broken after moving or renaming the repo | Absolute paths in the `gitdir` link files | `git worktree repair` (run from the main repo, and/or from the worktree) |
| Moving a worktree with `mv` breaks it | Same absolute-path link | Use `git worktree move`, or `mv` then `git worktree repair` |
| `git stash pop` restores someone else's WIP | `refs/stash` is **shared** across worktrees | Prefer worktrees over stashes; if you must stash, name it (`git stash push -m`) and pop by index |
| LSP/linter reports duplicate symbols; tests run twice | Nested worktree is being scanned as project source | Move it to a sibling directory, or add it to `.gitignore` **and** the tool's exclude list |
| A local-scope MCP server is missing in a worktree session | Local-scope servers are registered per path | Register the server for the worktree's path ([What a worktree shares](#what-a-worktree-shares-with-the-main-checkout)) |
| Work landed on a `worktree-…` branch in a repository with no branches | A worktree was used in a repository that is committed straight to `main` | Rebase the commits onto `main`, push, remove the worktree; next time stay in the checkout |
| Submodule directories are empty | `worktree add` doesn't init submodules | `git submodule update --init --recursive` inside the new worktree |
| A hook change appears in every worktree | `.git/hooks` is shared | Expected; use `core.hooksPath` per worktree config only if you truly need divergence |
| Rebase/merge conflict state seems to vanish | In-progress operation state is per-worktree | Finish (or `--abort`) in the worktree that started it |
| A `.env` or local database is gone after `git worktree remove` | Ignored files do not count as changes, so `remove` deletes them | Read the ignored files the [audit](#the-pass) lists before you remove |
| `git branch -d` says a merged branch is not fully merged | It was squash-merged, so its commits are not in `main` | Check that the pull request merged at the branch's commit, which `scripts/branches.sh` does, then `git branch -D` |
| Disk fills up fast | `node_modules`/`target`/`.venv` duplicated per worktree | Share caches (`CARGO_TARGET_DIR`, pnpm store), and remove merged worktrees promptly |
