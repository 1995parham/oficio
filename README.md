# oficio

*Oficio* is Spanish for "craft" or "trade". This repository is a Claude Code plugin marketplace with the rules and skills Parham Alvani uses in every repository.

| Plugin | What it gives |
| --- | --- |
| `go-projects` | Rules for Go code and repositories: the project layout, the latest Go release, golangci-lint with nearly every linter on, urfave/cli v3 and koanf v2. |
| `android` | Rules for Android apps: Jetpack Compose with Material 3, AGP 9, build-logic convention plugins, warnings as errors, JVM-first tests. |
| `taller` | What building a desktop app for macOS (SwiftUI, AppKit, TextKit 2) and Linux (Rust, GTK 4) taught, and a `/taller:new` command to start one. |
| `git-worktree` | When and how to keep concurrent changes in separate git worktrees. |
| `typescript-native-lsp` | TypeScript and JavaScript code intelligence from the language server in TypeScript 7 (`tsc --lsp`). |
| `oficio` | The `changelog`, `explain` and `test-writer` skills. |

## Install

Add the marketplace, then install the plugins you want:

```bash
claude plugin marketplace add 1995parham/oficio
claude plugin install go-projects@oficio
```

## Check

`bin/check.sh` validates the marketplace and every plugin, as the `plugins` workflow does on each push. It needs Claude Code and `jq`.

## License

MIT, see [LICENSE](LICENSE).
