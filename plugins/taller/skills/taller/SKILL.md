---
name: taller
description: What building Daftar for macOS (SwiftUI, AppKit, TextKit 2, WKWebView) and for Linux (Rust, GTK 4, libadwaita, WebKitGTK 6) taught, for any new or existing desktop app — a pure core and thin front ends, specs shared across apps on different platforms, a text editor (styling by attributes, incremental restyle, an embedded Neovim), data safety when an app edits a person's files and runs git, performance budgets and how to measure a GUI honestly, testing views off screen, and packaging (Homebrew cask, AUR -bin, GitHub releases). Use when starting a macOS or Linux app, adding a window, an editor, a web view, a file watcher, git sync, a CLI or an MCP server beside a GUI, chasing lag or a crash in SwiftUI, AppKit, TextKit, GTK or WebKit, writing tests for a GUI, or cutting a release.
---

# Taller

**Taller** (Spanish and Catalan for "workshop") holds what the three Daftar apps learned the hard way: `elcuaderno/daftar-mac` (Swift), `elcuaderno/daftar-linux` (Rust) and, where a lesson holds on any platform, `elcuaderno/daftar-android` (Kotlin). Each rule has its reason and, when there was one, the incident and the commit that taught it. A rule here is a default for new code; inside an existing app, that app's `CLAUDE.md` wins, and you offer the change.

## The rules that matter most

1. **A core with no UI import holds every rule; the GUI, the CLI and any server are thin users of it.** Core tests run in a second with no display.
2. **Apps on different platforms share specs, not code:** a written rule with test cases, then one branch and one pull request per repository.
3. **Never change the text to draw something.** An editor draws with attributes, tags, fragments and overlays.
4. **Read a file again before every write, and refuse when it is not what the view showed.** All writes pass one gate that can refuse.
5. **Git from a GUI never prompts and never hangs**, and never commits over a rebase, a merge or a detached HEAD.
6. **Never test on the person's real data:** a copy without `.git`, a test `XDG_CONFIG_HOME`, synthetic fixtures.
7. **One plain config file under `$XDG_CONFIG_HOME`, edited line by line, comments kept;** state and caches elsewhere.
8. **A frame is 8.3 ms at 120 Hz.** Keep a seeded large benchmark with budgets, and measure a GUI from a script inside it.
9. **Measure like with like, and take out a change that made no measured difference.**
10. **Content the person wrote is untrusted in a web view:** own schemes, a strict CSP, an allow-listed sanitizer, messages checked against the shown document.
11. **One application id everywhere** (bundle id, desktop file, icon, window class).
12. **A release is `VERSION` plus a tag that CI checks;** publish as a draft, check the checksums, then make it public.

## Read these when the task needs them

| File (beside this one) | Read it before |
| --- | --- |
| `architecture.md` | starting an app, adding a front end (CLI, TUI, MCP, LSP), settings, child processes, workspaces, or a second platform; it has the shape of a shared spec |
| `macos.md` | SwiftUI and AppKit work: the toolchain without Xcode, what a `body` may read, windows and tabs, keys, `WKWebView`, FSEvents, Quick Look, Spotlight |
| `linux.md` | Rust with GTK 4, libadwaita and WebKitGTK: the panics that kill the app, the web view, popovers and splits, the compositor and the desktop file |
| `editor.md` | any text editing view: TextKit 2, `GtkTextView`, incremental styling, many cursors, embedding Neovim |
| `data-safety.md` | code that writes the person's files, takes changes from disk, or runs git |
| `performance.md` | lag, budgets, benchmarks, profiling, screen-recorded frame analysis |
| `testing.md` | tests of any kind for a desktop app, and CI |
| `release.md` | versions, tags, GitHub releases, the Homebrew cask, the AUR package |
| `ux.md` | accessibility, translations, right-to-left text, motion, visible failures |

`/taller:new` starts a new app with these rules; it asks about the structure first.

## Keeping it current

**A lesson that holds for any desktop app goes here; a lesson about one app stays in that app's `CLAUDE.md`.** When a session in any app learns a general lesson (a crash, a trap, a measurement), add it to the right file here in the same form: the rule as one imperative sentence in bold, why, and the incident with its repository and commit. Edit it in the checkout of the `1995parham/oficio` repository (`plugins/taller/`), never in the plugin cache, then commit and push it and run `claude plugin marketplace update oficio`. Change a rule that turned out wrong; do not keep two copies of one rule.
