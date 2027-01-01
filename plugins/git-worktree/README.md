# git-worktree

Isolate concurrent, unrelated changes in one repository into separate git worktrees instead of stashing, stacking, or branch-hopping on a single checkout. The skill also says when a worktree is the wrong tool: a repository that several sessions commit straight to `main`.

It also runs a cleanup pass from time to time: before it adds another worktree to a repository that has several, and after a pull request merges. `scripts/audit.sh` reports which worktrees are finished and deletes nothing; it uses `gh` to recognise squash merges. `scripts/branches.sh --delete` deletes the local branches whose pull request merged at exactly their commit, and keeps every other branch.

Skills: `git-worktree`. The plugin is part of the [oficio](../../README.md) marketplace. Install it with:

```bash
claude plugin marketplace add 1995parham/oficio
claude plugin install git-worktree@oficio
```
