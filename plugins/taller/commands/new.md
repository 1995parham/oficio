---
description: Start a new macOS or Linux desktop app with the taller skill's layout, tooling and first tests
argument-hint: "<app name> [macos|linux|both]"
---

Start a new desktop app: $ARGUMENTS

1. Load the `taller` skill and read `architecture.md`, then the platform file (`macos.md`, `linux.md` or both) and `release.md`.
2. Before you write a file, ask the user, with your recommendation for each:
    - A new repository, or a folder in an existing one. For two platforms: one repository each (the Daftar way, with a shared spec folder in one of them) or one repository.
    - The name. Spanish first, with Catalan as a local option, each with its meaning.
    - Public or private. The data the app reads is never in the repository.
    - Which parts are shared with an existing app (a core port, a web view, a spec folder).
3. A new repository goes where the user's own rules (the global `~/.claude/CLAUDE.md`) put repositories.
4. Scaffold only what the answers fix: the core with its first test, the thin UI with one window, the `justfile` (build, test, lint, app, release), CI, `CLAUDE.md` with the layout and the commands, `README.md`, `VERSION`.
5. Run the `justfile`'s test and lint recipes, build the app, and start it once with a test config, never the person's own config or data.
6. Say what was made, what was left out, and the next step. Do not commit or push unless the user asks.
