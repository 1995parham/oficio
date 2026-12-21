# Architecture: a core, thin apps and shared specs

How the Daftar apps (`daftar-mac` in Swift, `daftar-linux` in Rust, `daftar-android` in Kotlin) are put together, and why. Commits are named by repository: `mac`, `linux`, `droid`.

## A core and thin front ends

- **Put every rule that needs no window in a core library that cannot import the UI toolkit or the platform SDK.** Its tests run in about a second with no display, and the compiler stops the core from reaching for UI state. On the Mac the app is a library target with a one-line `main.swift`, so tests can drive the real views too (`macos.md`).
- **Make the GUI, the CLI, a TUI, an MCP server and a language server thin users of the same core.** They then behave alike for free. Build a feature in this order: spec, core with tests, CLI command, GUI; the GUI is then only wiring.
- **Send every write to the user's files through one function that can refuse** (permissions, a read-only mode, conflicts), in every front end, and list the writing commands in one place. A read-only mode is real only if no new path can go around it, and a disabled button is only how the state is shown.
- **Model who owns the document's text now as one explicit enum** (plain, external starting, external running, external gone), and decide save, follow-disk and accept-edit from it alone. Scattered `session != nil` checks drifted apart and lost typing after Neovim failed to start (`mac 8824801`).
- **Give every piece of new state one of two homes when the app can switch workspaces without a restart:** cleared in a single `leave()` or `open()` function with no widget, or keyed by workspace. Keep one test with a line for each piece.
- **Give every query, cache key, unique key and path the workspace id when the app opens several workspaces,** and check the `WHERE` first in review. Relative paths repeat (`README.md`); a migration once merged two rows onto one key, could not commit, and left the database unopenable, so the app would not start (`droid`).
- **Make one non-reentrant lock cover everything that touches a workspace's files** (sync, write, remove, reset, reindex, a credential test), with private unlocked forms for code that holds it. Removing a vault, a reset and a key test all raced a running sync (`droid a230cbe`).
- **Never swap a process-wide library singleton for one connection;** give each its own config. Testing vault B's SSH key replaced JGit's global factory, so vault A connected with B's key (`droid a230cbe`).
- **Send every removal of an entity through one function that also clears every derived table** (search, links, tasks). With no cascades, a reindex once doubled the search index (`droid`).
- **Hide files at list time, not at index time;** files dropped at index time break every link to them (`droid`).

## Settings

- **Keep every setting in one plain-text file under `$XDG_CONFIG_HOME`,** read by the apps on all platforms with one meaning per key; keep `UserDefaults` empty and the app's own state (caches, reading places, models) in `$XDG_STATE_HOME` or `$XDG_CACHE_HOME`, keyed by a hash of the workspace path, never in the user's repository. Tests then point all of it at a temporary folder.
- **Write the config by changing only the changed line, and keep comments and keys the app does not know.** If the file exists and cannot be read (not UTF-8), never write over it: run on defaults and say so (`mac 8630ef2`).
- **Expect the config folder to be a symlink (dotfiles):** read and watch the real path, apply a change on disk at once (`linux 6eaf300`), and remember that an atomic write replaces a symlinked file with a regular file.
- **When a repository can carry settings, accept only an allow-list of keys with checked ranges,** and refuse by name any key that runs a program, names a file outside, or sends data off the machine. A cloned repository is text other people can change.
- **With settings in a synced file, read one resolved view, send every change through one writer, and keep secrets, device ids and view state out of it.** Write a value that moves (a slider, a pinch) once, about two seconds after it stops, or each step is a commit (`droid`).

## Child processes

- **Run every external CLI through one wrapper:** it finds the binary (beside the app, then `$PATH`, then Homebrew's and Cargo's folders; an app opened from Finder has no Homebrew on its `$PATH`), runs it off the main thread, reads both pipes as they fill, writes stdin with `F_SETNOSIGPIPE`, sets a QoS or nice level, cancels with SIGTERM then SIGKILL, and keeps a registry that the app's termination empties.
- **Put `--` before a user's file name in a child's arguments;** a name that starts with a dash is an option (`mac baf8c95`).
- **Read a child's output after the pipe reaches EOF, not when the process exits;** the last chunk was lost and a sync test flaked (`mac 882994d`).
- **Give every call to an embedded process a time limit;** past it, end the process and save from the view.
- **When a tool is too old for a feature, say so once, in the feature's words** ("Export needs daftar-cli 0.23.0 or later") (`mac 335e883`).
- **Let a native app run its sibling CLI for heavy, pure work (format, lint, audit) instead of porting it again,** niced, in the background and cancellable. Write the CLI's output down as a versioned contract: JSON Lines on stdout only, messages on stderr, fixed exit codes, keys in a fixed order.
- **Build an MCP server as a plain JSON-RPC loop, one message per line, with no async runtime, and route its writes through the GUI's edit functions,** so agents get the same re-read-and-refuse checks. A language server computes edits and writes no file (positions in UTF-16 units).

## Several apps on several platforms

- **Share rules, not code.** Write each shared rule once as a spec, with the test cases every app must carry, then build each app against the spec's text, never against another app's code. Rules on links, statuses, recurrence, config keys and colours drifted when each app derived them again (`linux 990ff9d`, `droid 2b4a3eb`).
- **Give each change one branch name across the repositories, and one pull request per repository.**
- **When you port a core, port it file by file and test by test under the same names** (`task_line.rs` is `TaskLine.swift`; Swift test names in snake case), so a change on one side has an obvious twin.
- **Keep a shared web bundle's source in one repository,** copy it into the others, and document the few local lines to put back (Ctrl as well as ⌘, middle click); `diff -r` then shows only those.
- **Track each spec's state per platform in the spec index,** with versions or commits, and write "not proven" for what only unit tests or a headless run covered.

### The shape of a shared spec

```text
# <Feature title>
<who shares it (repositories and files) and why the rule exists>
## 1. The data format or the setting      an example, and the template line for a new setting
## 2. Reading                              how every app parses or resolves it, in order; an invalid value is "not there"
## 3. Writing                              what changes it on each platform; re-read, refuse, keep the bytes
## 4. How it is shown                      the UI per platform, with a subsection where they differ
## 5. The contract                         JSON shapes, key order, exit codes (when there is a CLI side)
## N. Tests every app must have            numbered, camelCase names (snake case in Rust), pure functions with a fixed "today"
## Where it stands                         what is built and what is not proven; a table of parts by platform
```

The index row: `| [Title](file.md) | Linux X.Y.Z, macOS A.B.C; not Android yet |`.
