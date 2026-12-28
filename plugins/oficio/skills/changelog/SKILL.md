---
name: changelog
description: Use when the user asks for a changelog, release notes, "what changed since <tag>", or a summary of the commits for a release. Writes it for people from the git commits since a tag or a ref, grouped by the commit prefixes (feat, fix, …), with one sentence per change.
argument-hint: "[since-ref] [file]"
allowed-tools: Bash(git log *) Bash(git diff *) Bash(git tag *) Bash(git describe *) Bash(git for-each-ref *) Bash(git show *)
---

# Changelog

Write a changelog from the git history of the current repository. Arguments: **$ARGUMENTS**

## Git context

- **Newest tags**: !`git for-each-ref --sort=-creatordate --count=5 --format='%(refname:short) %(creatordate:short)' refs/tags`
- **Newest commits**: !`git log --oneline --no-decorate -15`

## Which commits

1. The range is `<since-ref>..HEAD`. The first argument is the since-ref. With no argument, use the newest tag in the list above. With no argument and no tag, ask the user for the start; do not guess a number of commits.
2. List them yourself: `git log --no-decorate --no-merges --format='%h %s' <since-ref>..HEAD`. Do not use `git log <ref>` without `..HEAD`: that lists the commits up to the ref, which is the opposite.
3. When a subject line does not say what changed ("update", "fix", "wip"), read the commit (`git show --stat <hash>`) before you write its line.

## Groups

When the commits start with a Conventional Commits prefix, the prefix gives the group. Leave out a group with no entry.

| Group | Prefixes |
| --- | --- |
| **Added** | `feat` |
| **Fixed** | `fix` |
| **Changed** | `refactor`, `perf`, `revert`, and a `feat` that changes or removes something that existed |
| **Documentation** | `docs` |
| **Infrastructure** | `ci`, `build`, `chore`, `test`, dependency updates |

- A commit with `!` after the prefix or `BREAKING CHANGE` in its body goes first, in a group **Breaking**, with what a user must do.
- A commit with no prefix goes where its content puts it.
- Leave out commits that mean nothing to a reader: `feat: update memories`, `chore: update tokens`, merge commits, a fix of a mistake that the same range introduced.
- Join commits that are one change (a feature and the fix of its typo) into one line.

## How to write it

- One sentence per change, from the reader's side: what is different for a person who uses the project, not which file changed. Keep the scope when it helps (`api:`, `docs:`).
- The short hash in parentheses at the end of the line; all hashes when lines were joined.
- Markdown with one paragraph per line, no hard wrap.
- The heading is the version and the date when a tag is the end of the range (`## v1.4.0 (2026-11-19)`), or `## Unreleased`.
- Never put a secret, a token or a customer's name from a commit message into the changelog.

## Where it goes

Show the changelog in the reply. Write it to a file only when the user names one (the second argument, or in words): add the new section first in that file, after its title, and leave the older sections as they are. Do not commit, tag or publish a release unless the user asks.
