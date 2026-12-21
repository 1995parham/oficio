---
name: explain
description: Explain in depth how a part of the current codebase works — a file, a function, a flow or a design — with the files, the reason from the git history and the non-obvious behaviour. Use when Parham runs /explain, or asks for a walkthrough or a deep explanation of how something in the repository is built. Not for a quick question that one file read answers.
argument-hint: "[file-or-concept]"
---

# Explain

Explain **$ARGUMENTS** in this codebase. This skill runs in the conversation, so use what the conversation already found; do not start from zero.

## Where to look, in this order

1. **The written knowledge.** The repository's `CLAUDE.md` and `README`, then any notes the user keeps on the project (a wiki, a notes vault, design documents), which often say why a thing is as it is. Name each note you use.
2. **The code.** Find the entry point, then follow one real call from start to end. Read the implementation; do not explain from the names of the functions.
3. **The history.** `git log --follow` and `git blame` on the central lines give the reason and the date of a decision. A commit message or a merge request is evidence; a guess is not.
4. **The tests.** They show the expected behaviour and the edge cases that somebody found.

For a wide subject that needs many files, give the search to an `Explore` agent and keep the conclusion; say that you did.

## The answer

Write for Parham, the conclusion first, under the `parham:writing` rules when that skill is installed. Use only the parts that apply:

- **What it does**: one paragraph.
- **How it works**: the steps of one real path, each with its `file:line`.
- **Why it is built this way**: from the history or a note, with the source. When no source says why, say that the reason is not recorded.
- **What depends on it, and what it depends on.**
- **What surprises**: behaviour that the names do not suggest, edge cases, known limits.

Rules:

- Each claim about the code has a `file:line` that you read in this session. Mark what you did not verify.
- When the code and a note (or a comment, or the `README`) disagree, say so; the code is what runs.
- A diagram only when the flow has more than three parts; plain text arrows are enough.
- Do not change code. When the explanation shows a bug, report it at the end and let Parham decide.
- When the explanation gives knowledge that was written nowhere (a decision, a trap, a flow), offer to write it down where the project keeps such knowledge.
