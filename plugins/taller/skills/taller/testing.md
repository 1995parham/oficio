# Testing a desktop app

What the Daftar apps learned about tests. Commits are named by repository: `mac`, `linux`, `droid`.

## Principles

- **Use only synthetic fixtures; never the person's real data, paths or names,** in tests, pictures or store text. The code is often public and the data private, and folder names alone tell who someone works for and where they live.
- **Put logic in pure functions that take today's date and randomness as parameters.** A clock test failed at 11:11 (`linux 0dd139c`).
- **Prove each new test fails without the fix:** revert, run, see it red, restore. A test that passes either way is worse than none, because it is counted (`droid 7f56209`).
- **After wiring a feature, find its call site and read it;** when you edit by script, check that the anchor matched. A scheduler with no callers and a handler that was an empty lambda both compiled (`droid`).
- **Feed every parser and whole-document transform seeded random input, broken input (unclosed fences, impossible dates) and huge input (long lines, deep nesting, right-to-left, CRLF),** checking invariants: no crash, lines kept, idempotent, the diff applies. Keep the inputs that broke something (`droid 22b3127`).
- **Fuzz a mirror or cache against a plain model** (thousands of random edits against a plain copy of the text).
- **Test a migration with rows in the tables;** a key collision needs two rows (`droid 5f9c5d9`). Count a derived table directly when you test its cleanup; the app's own queries skip orphans.
- **When you port a tool (a formatter, a linter), keep a corpus test against the original's output at zero differences,** on real files and on fuzzed variants.
- **Check behaviour on the runtime you ship,** not only in unit tests: a regex valid in one engine threw in another, and a packaged asset was renamed by the build (`droid`).

## In-process view tests

- **Drive the app's real views in-process against a temporary folder,** with injected settings (`AppSettings(url:)`) and a store that opens nothing by itself. Tests then press real keys and save real files and never reach the person's config.
- **Draw views to pictures off screen, behind an environment variable** (`PICTURE=/tmp/x swift test --filter …`), to look at the drawing with no window. Liquid Glass does not appear in `cacheDisplay`: capture the real window (`CGWindowListCreateImage`) for that.
- **Test page behaviour in a real `WKWebView`, not only in Node.** An exception in the page's main function left every page at its top, and the Node tests never loaded that script (`mac 01df069`).
- **Never use `.enabled(if:)` with a run-time check on a `@MainActor` swift-testing suite;** compute the condition into a global constant, or the whole run deadlocks before it starts.
- **Run GLib tests one at a time on one thread, with their own `MainContext` as the thread default,** and use `glib::timeout_future`, never `timeout_add_local` on the global default: a source left by one test fired on another's thread and aborted CI (`linux 45d6fba`, `bc7cda5`, `0570329`).
- **Test GTK widgets with no display under Broadway** (`gtk4-broadwayd :7`, `GDK_BACKEND=broadway BROADWAY_DISPLAY=:7`), and save a `gtk::WidgetPaintable` through the window's renderer to a PNG.
- **Keep a container with the full GTK, libadwaita and WebKitGTK stack plus Xvfb, xdotool and ImageMagick** to build and drive the Linux app from a machine without GTK: `GDK_BACKEND=x11`, `dbus-run-session`, `import -window root`, and `pkill -x`, not `pkill -f`, which matches the shell.
- **Test a TUI with ratatui's `TestBackend`, git features on temporary clones of a bare remote with unsigned commits, and a helper the GUI calls with a stand-in script on the path.**
- **Mark tests that need a display or an outside binary (`nvim`) as ignored, and run them on purpose;** keep an opt-in, read-only test over a real dataset.
- **Compare screenshot goldens with a small per-pixel tolerance and no pixel changed outright,** never a percentage of pixels; a percentage passed a chevron 40% larger. Look at re-recorded goldens before you commit them (`droid`).
- **Spend UI tests on "compiled, drew, and did nothing":** taps that reach no handler, settings wired to nothing, controls drawn over each other.

## An embedded editor

- **Check writing in an embedded Neovim against headless Neovim:** type the keys in the app on a copy of the data, run the same keys with `nvim --headless -n -u <the same init.lua>`, the file type set and the app's own Lua loaded (Daftar's `o` and Return continue a list), pass the result through the formatter the app runs on leaving, and compare the files. Without the app's Lua, the check reported list and quote differences that were the app's features (2026-11-25).
- **Cover what a person writes:** a long paragraph, a table cell, a callout, a list, right-to-left text, `cw`, `u`, `dd`, `p`, `Vjd`, `yy3p`, and a key held down.

## CI and the running app

- **Wait for a state, not for a delay, with generous time limits on CI runners** (`mac 4396924`, `feb54fc`). Expect Reduce Motion on and no visible window there, and check the preconditions before testing an animation.
- **Start a test's child process with no login shell, and check a timing fix under load before you push it.** A login `sh` reads `/etc/profile`, which took seconds on a busy macOS runner and ran `path_helper` in the child's process group; waits of 100 ms and 5 s that passed on a Mac failed there three times, and one release tag was left unpublished. Wait for the child's own mark with a 30 s limit, and let the child wait for the test's input, never for a time: other suites on the main actor kept a test from looking during the whole second of a `sleep 1`. Run the suite under `yes > /dev/null` on twice as many processes as cores before you trust the fix, end each wait with a check of its mark so that a timeout names what never came, and time a speed budget by the median run: the mean takes in another process's pauses, and the fastest run hides code that is slow only sometimes (`1995parham/elabrava` `cff0181`, `b478db6`, `d5e2d09`).
- **End a timeout in the app by the clock, not only by a timer.** A timer fires late on a loaded machine, so the state that it ends lasts longer than its limit: compare the start time with the uptime where the state is read, and let the timer only ask for the redraw (`1995parham/elabrava`, the render hold of synchronized output, 2026-12-04).
- **Run the web bundle's tests (`node --test`) in the same `just test` as the native ones.**
- **Test a GUI build as a separate copy:** `open -n` with a test `XDG_CONFIG_HOME` and `-ApplePersistenceIgnoreState YES`, never copied into `/Applications` (it breaks the cask install and hides which version is installed).
- **Before you call a fix missing in the installed app, compare the running process's start time with the release.** A running app keeps its old code until it starts again.
- **Write "not proven" in the notes for what only unit tests or a headless run covered.**
- **Never touch the person's clipboard, settings or data in a test,** not even to time a tool: timing `pbcopy` by writing to it replaced what the person had copied, and it could not be put back (2026-11-25).
- **Keep a public repository's commits, pull requests and comments free of the private data's names:** a note's name tells what the data holds (a job search, a person). GitHub keeps the edit history of a pull request's text, so an edit does not take a name back.
