# oficio

<p align="center">
<img alt="oficio: skills that teach Claude Code a craft. A panda in a leather apron shows a small robot how to use a hand plane." src=".github/assets/banner.webp" width="100%">
</p>

[![plugins](https://img.shields.io/github/actions/workflow/status/1995parham/oficio/plugins.yaml?branch=main&style=flat-square&logo=githubactions&logoColor=white&label=plugins)](https://github.com/1995parham/oficio/actions/workflows/plugins.yaml)
[![Claude Code plugins](https://img.shields.io/badge/Claude_Code-8_plugins-D97757?style=flat-square&logo=claude&logoColor=white)](#the-plugins)
[![License: MIT](https://img.shields.io/badge/license-MIT-19B5B0?style=flat-square)](LICENSE)

*Oficio* is Spanish for "craft" or "trade". These are the plugins that teach Claude Code how I like to work: the rules I follow in every repository, and what I learned the hard way.

- 📐 **Opinions, with reasons.** Each rule says what to choose and why, so you can disagree with it and change it.
- 🧰 **Take only what you need.** Every plugin installs on its own.
- 🪶 **Quiet until needed.** Claude reads a skill when the work calls for it, and its longer pages only when they matter.

## Quick start

In a terminal, add the marketplace once, then install the plugins you want:

```bash
claude plugin marketplace add 1995parham/oficio
claude plugin install go-projects@oficio
```

There is nothing to call: ask Claude Code to work on a Go project, and it follows the rules. `/taller:new` is the one command, and it starts a new desktop app.

## The plugins

| | Plugin | What it gives |
| --- | --- | --- |
| <img src="plugins/go-projects/.claude-plugin/icon.png" alt="" width="56"> | [**`go-projects`**](plugins/go-projects) | Rules for Go code and repositories: the project layout, the latest Go release, golangci-lint with nearly every linter on, urfave/cli v3 and koanf v2. |
| <img src="plugins/blood-projects/.claude-plugin/icon.png" alt="" width="56"> | [**`blood-projects`**](plugins/blood-projects) | Rules for repositories in Blood, a new and pre-alpha language: a workspace whose domain package the compiler keeps free of I/O, services and layers as the wiring, and tests without sockets. |
| <img src="plugins/android/.claude-plugin/icon.png" alt="" width="56"> | [**`android`**](plugins/android) | Rules for Android apps: Jetpack Compose with Material 3, AGP 9, build-logic convention plugins, warnings as errors, JVM-first tests. |
| <img src="plugins/taller/.claude-plugin/icon.png" alt="" width="56"> | [**`taller`**](plugins/taller) | What building a desktop app for macOS (SwiftUI, AppKit, TextKit 2) and Linux (Rust, GTK 4) taught, and a `/taller:new` command to start one. |
| <img src="plugins/git-worktree/.claude-plugin/icon.png" alt="" width="56"> | [**`git-worktree`**](plugins/git-worktree) | When and how to keep concurrent changes in separate git worktrees, and how to clean them up. |
| <img src="plugins/1password/.claude-plugin/icon.png" alt="" width="56"> | [**`1password`**](plugins/1password) | How to work with 1Password from the command line: the right category for each secret, nothing secret in a command line or a transcript, SSH keys as real SSH Key items, a check after every write, and a review that finds duplicates, weak or reused passwords and secrets in notes. |
| <img src="plugins/typescript-native-lsp/.claude-plugin/icon.png" alt="" width="56"> | [**`typescript-native-lsp`**](plugins/typescript-native-lsp) | TypeScript and JavaScript code intelligence from the language server in TypeScript 7 (`tsc --lsp`). |
| <img src="plugins/oficio/.claude-plugin/icon.png" alt="" width="56"> | [**`oficio`**](plugins/oficio) | The `changelog`, `explain` and `test-writer` skills. |

To get the newest version later, run `claude plugin marketplace update oficio`.

## Development

`bin/check.sh` checks the marketplace and every plugin, as CI does on each push. It needs Claude Code and `jq`.

## License

[MIT](LICENSE). The illustration in the banner was made with an image model.
