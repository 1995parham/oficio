# Linux: Rust, GTK 4, libadwaita, WebKitGTK 6

What Daftar for Linux (`elcuaderno/daftar-linux`) learned. It targets a tiling Wayland compositor first. Commits are in that repository. The editor's `GtkTextView` rules are in `editor.md`; the AUR and CI are in `release.md`.

## Rust and GLib: the panics that kill the app

- **Never call back into code that may borrow the same `RefCell` while you still hold a borrow.** Clone the handler or the list out of the cell first, and bind `self.tabs.borrow().clone()` to a name before a `for` loop: a temporary in a `for` head or an `if let` condition lives to the end of the block. A panic inside a GTK or WebKit callback aborts the whole app; a link in a hover preview to the note already on screen did that (`a4f1177`).
- **Never remove a `glib::SourceId` that has already fired;** keep it in an `Option` that the callback empties. GLib has dropped a one-shot source, and removing it again panics. A meeting alert that had rung was removed again, and the panic killed the file watcher, so later syncs reached neither the tree nor search (`86a9436`).
- **Wrap the handler of a long-lived background loop (a file watcher) in `std::panic::catch_unwind`** and log the failure, or one panic ends the loop for good and the app silently stops following the disk (`212d0d6`).
- **Measure text in characters in both the core and the GTK buffer, or convert at one boundary only.** `GtkTextBuffer` iterators count characters; a git status line cut at a byte offset inside a Persian file name panicked every sync (`7ae5b77`).

## WebKitGTK

- **Never take a `WebView` out of the widget tree.** A web view removed from the window makes the main loop spin at 100% CPU and stop taking input. To close a split, hide its pane and keep the view for reuse.
- **Register custom URI schemes once per `WebContext`,** and find the current workspace through shared state, not through the window: the context is shared by every window, and a scheme cannot be registered twice.
- **End a script for `evaluate_javascript` with `; undefined` when it calls an async function,** or use `call_async_javascript_function`; a returned promise fails with "Unsupported result type".
- **Lock the page down:** app assets from a scheme compiled into the binary; user files through a second scheme that refuses `..`, absolute paths, symlinks out of the folder and dot paths (`.git` was reachable before `3f2e65e`); a CSP with `script-src 'self'`; user HTML and SVG sandboxed.
- **Serve a range request by seeking, and stream files from disk;** reading a large video into memory on the main thread froze the window when the user seeked (`3f2e65e`).
- **Let only an allow-list of schemes leave the app** (http, https, mailto, tel, sms, geo), through `gtk::UriLauncher` (`7e3d0c8`).
- **Navigate from a dialog in its `closed` handler, not before `close()`:** WebKit draws no frame for a page that changes under a closing dialog.
- **To hide the flash of a web view that has not drawn yet, overlay a `gtk::WidgetPaintable` picture of the old widget** and fade it out when the page says it drew, with a 400 ms fallback. A web view shown early appears at its old scroll and then jumps.
- **A page shared with the Mac talks only through `window.webkit.messageHandlers`;** WebKitGTK and WKWebView give the same bridge, so the page runs unchanged. See `architecture.md` for keeping the copies in step.

## GTK 4 and libadwaita

- **Implement a `gtk::LayoutManager` subclass for custom child placement;** gtk4-rs does not bind `GtkCustomLayout`.
- **Do not make a pane's `gtk::Stack` `hhomogeneous` when the pane can split:** its minimum width becomes the largest page's, and the split pane is drawn clipped.
- **Size a split restored at launch on its first frame with a real width,** not when it is built; a fixed fallback (600 px) gave a lopsided split (`4c41f65`).
- **Give each submenu of a `GtkPopoverMenu` a unique label;** it names submenus by label, so two with one label collide (`212d0d6`).
- **Call `Popover::present` after a popover's content grows, and set only a natural height on what it holds.** GTK sizes a popover only when it shows or its parent is allocated, and it closes one whose minimum size grows on screen.
- **Before you close a hover popover on a leave event, ask where the pointer is:** under X with no compositor the popover's surface (its shadow too) takes the pointer while it is still on the link.
- **Honour `gtk-enable-animations`;** with it off, change content at once, with no fade.
- **Follow the theme through `adw::StyleManager`, and recolour libadwaita's accent and named colours from the app's palette,** so the window and the web content match in both themes (`1f79394`).

## The desktop and the compositor

- **Use one application id everywhere:** the desktop file's name, the icon name, `StartupWMClass` and the window class, and the Mac bundle id. Launchers, compositors and window rules match on it.
- **Give a small utility window a stable title and document the float rule** (Hyprland: `windowrule = float, title:^(Quick Capture)$`); a tiling compositor tiles every new window.
- **Accept a file as an argument (`Exec=app %f`)** so a key binding or a script opens a document directly.
- **Make quick capture register the `GApplication`:** with an instance running, activate an action in it and exit; else run with only the capture window. A compositor key binding then has one fast path.
- **Write the binary's absolute path into a user systemd unit,** since a user service's `$PATH` may lack `~/.local/bin`. Never write over a unit without your marker unless `--force` is given, and leave `systemctl --user enable --now` to the person.
- **Send notifications with `notify-send --app-name=…` and the app id's icon** (`osascript` on macOS), falling back to stdout, so the CLI works with no GUI running.
- **When a window closes, stop the watchers, timers and syncs it owns, and never let a background loop hold a strong reference to a window.** Inotify watches went from 25 to 13 after the fix (`a8abfd1`).
- **Run git one at a time per repository across all windows;** two windows running git in one repository fail on `index.lock` (`a8abfd1`).
- **Turn off an embedded tool's new UI mode when it fights yours:** Neovim 0.12's ui2 drew messages as full-width floats over the text (`e5afb49`).

## The CLI beside the GUI

- **Keep the CLI GTK-free and build it for Linux, both Mac architectures and Windows.** Make it quiet on a closed pipe (EPIPE), since people pipe it into `head` and `fzf`.
- **Write paths in shared data with `/` on every system** (`5004fd0`), and pick a platform's config table by the OS the binary runs on, not the one it was first built for (`6f94c86`).
- **Lint at workspace level: Clippy pedantic plus chosen restriction lints, `unsafe_code = "forbid"`,** each allowed lint listed with its reason, and only `#[expect(..., reason = "…")]` in code, never a bare `allow`. An `expect` fails when its lint stops firing, so a stale exemption shows.
