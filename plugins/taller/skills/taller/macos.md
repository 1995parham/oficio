# macOS: SwiftUI and AppKit

What Daftar for macOS (`elcuaderno/daftar-mac`) learned. Each rule names the commit that taught it in that repository, when there was one. The editor's rules (TextKit 2, Neovim) are in `editor.md`; signing and the cask are in `release.md`.

## The toolchain without Xcode

- **Make the app a library target with a one-line `main.swift`, and keep the logic in a core target that does not import AppKit.** A test target that depends on an executable target, or on anything with a build-tool plugin (SwiftTerm's), loses the swift-testing macro plugin with the command line tools only (`plugin for module 'TestingMacros' not found`).
- **Let `Package.swift` adapt to the toolchain:** add `-load-plugin-library` for `libTestingMacros.dylib` only when Xcode is absent. The same manifest then builds on a Mac with the command line tools and on CI with Xcode.
- **Avoid the SwiftUI macros when you build without Xcode on a recent SDK:** a type alias instead of `@State`, a plain `EnvironmentKey` or `FocusedValueKey` instead of `@Entry`. In the macOS 27 SDK these are macros, and the `SwiftUIMacros` plugin ships only with Xcode. App Intents metadata, `@Generable` and Icon Composer also need Xcode.
- **Add an override that is not in every SDK at run time** with `class_addMethod`, once, calling the superclass's implementation first. `NSTextView.textViewportLayoutControllerDidLayout` is in the macOS 27 SDK and not in 26's, so a plain override fails on one SDK and conflicts on the other (`a45d458`).
- **Check for a bundle identifier before `UNUserNotificationCenter.current()`.** It aborts the process outside an app bundle (`swift run`, tests).

## SwiftUI: what a body may read

- **Make `App.body` read nothing that changes, and keep each window's root `body` minimal.** Menus go in their own `Commands`, the title and `onChange` handlers in their own views. Reading the focused window or the store in `App.body` made SwiftUI rebuild every window's root view on each change; New Tab went from 870 to 450 ms when it stopped (`869f419`).
- **Keep the toolbar's shape fixed: dim a control with nothing to act on, never remove it.** Adding and removing items made SwiftUI rebuild the whole toolbar, 140 ms of `NSToolbarView` layout.
- **Do not use `.searchable(placement: .sidebar)` where the toolbar's cost matters; wrap your own `NSSearchField`.** SwiftUI treats that field as a toolbar item and rebuilt every toolbar item each time the window became key or stopped being key (`d4939e3`).
- **Use `ScrollView` with `LazyVStack`, not `List`, for a panel that changes with each document,** and cache what it derives by document and revision, off the main thread. Each `List` row is an AppKit row with its own hosting view, made again for each document.
- **Do not use `HSplitView`.** It changed a pane's size limits during a layout pass, AppKit threw and the app quit, and its panes did not fill the window's height (`f48d1c8`). Use an `HStack` or an `NSSplitView` you control.
- **Never attach `.task` to an empty `Group`.** The modifier goes to each child, and with no child it never runs.
- **Add `handlesExternalEvents` to both the scene and the root view** when a custom URL scheme must open in the existing window; without it each `myapp://` opens a new window.
- **Keep app-wide work on an object the app owns from launch, never on a window's view:** the Dock badge, notifications, Spotlight, a global hot key, Services. Work attached to a window runs once per window, or not at all with no window open (`6ef4fdc`).

## Windows and tabs

- **Make tabs models inside one window** (a `ZStack` of tab views; the ones behind at no opacity, no hit testing, paused and hidden from accessibility), not native `NSWindow` tabs. Each native tab was a whole window: New Tab went from 870 to 72 ms, a switch from 590 to 85 ms, and memory from up to 1 GB to 384 MB (`869f419`).
- **With your own tabs, turn AppKit's tabbing off** (`NSWindow.allowsAutomaticWindowTabbing = false`, `tabbingMode = .disallowed` before the window is on screen) and keep a `tabbingIdentifier` only to recognise your windows. Set after the window shows, it is too late on macOS 27: ⌘T opened a window, and in full screen a whole Space (`9e4e82d`).
- **Move the first responder yourself between tabs:** take it from the tab you leave, remember who had it, give it back when the tab returns. AppKit does this for a new window, not for a tab, and a hidden view keeps the keys.
- **Show a switched-to tab's content first, and its chrome (sidebar, inspector, title) one run-loop turn later.** The note is on screen in about 25 ms, and the chrome's 60 ms goes to the next frame.
- **To own ⌘W (a tab before the window), swizzle `NSWindow.performClose(_:)`,** and treat a sender that is an `NSButton` as the red button. Catch ⌃Tab with a local event monitor, since AppKit uses it to move the focus.
- **In full screen, turn `revealsOnEdgeHoverInFullscreen` off on windows not in view** (private: check `responds(to:)`). `NSSplitViewController` follows every pointer move, in any app, for every window, and asks the window server about Spaces (`869f419`).
- **If Escape must not leave full screen, refuse it in `NSWindow.cancelOperation(_:)` and `exitFullScreenMode:`,** on SwiftUI's own window class (`SwiftUI.AppKitWindow`) too, only while the current event is Escape. `NSHostingView` sends an unused `cancelOperation:` there, and a `WKWebView` passes on every Escape its page does not use.

- **Native tabs have no colour API; style them only through AppKit's private views, and check with a capture of the real window.** Paint the `NSTitlebarView` layer and hide `NSTitlebarBackgroundView`, tint the selected `NSTabButton`'s `NSGlassEffectView`, colour the title labels, and do it again after 50 and 400 ms, because AppKit sets its colours back at the end of its animations and ignores `NSWindowTab.attributedTitle`'s colour; the glass track keeps its grey. `cacheDisplay` draws tinted glass white and a background app shows only the inactive look, so test with `screencapture -l <window id>` after a person clicks the window (`1995parham/elabrava` `11cd9d3`, as Ghostty does on macOS 26 and 27).

## Keys

- **Match shortcuts by key code on the Latin layout, not by the characters the event gives.** With a Persian (or any non-Latin) input source, ⌃W, ⌘B and ⌥⌘1 give other characters and stop working (`6f0d41e`).
- **For a global hot key with no Accessibility permission, use Carbon `RegisterEventHotKey` and a non-activating `NSPanel`.** The app in front stays in front. A synthetic test key fires it only when the modifier keys go down first, at `.cghidEventTap`; a key posted to the app's pid never reaches it.

## WKWebView for content the user wrote

- **Load the page only through your own `WKURLSchemeHandler` schemes, with a strict CSP** (`script-src 'self'`, `base-uri 'none'`, `form-action 'none'`). Load the main frame only when the app asks, sandbox (`Content-Security-Policy: sandbox`) any user file WebKit would draw as a document, and answer script messages from the main frame only. The XHTML `<script>` of an RSS file ran in a frame and ticked a task (`f4b2bc9`).
- **Treat every message from the page as untrusted:** act on an identifier only if the app gave it to this render, and put a document id in each message so a stale one is dropped. A click that arrived after a navigation acted on the new document (`90475c5`, `184591c`).
- **Sanitize user HTML with an allow-list of tags, attributes and CSS properties, written without a DOM** so Node and JavaScriptCore both run it. Drop `class`, `id`, `data-*` and `on*`: they are how the page finds its own controls (`5f7ca92`).
- **Block remote content in two layers:** the renderer writes placeholders after it reads addresses as the browser does (`https:/x`, a tab in the scheme, `srcset`), and the CSP leaves `https:` out of `img-src` for what the renderer misses, such as pictures a diagram library fetches itself (`d7f83f3`, `558b487`).
- **WebKit has no scroll anchoring: keep the place yourself.** Record the first visible block before a change above the viewport and put it back; the text slid by 80 pt before (`c888100`).
- **On a re-render after a file change, replace only the changed middle of the top-level blocks,** keeping heavy blocks (diagrams, math) and the scroll: 638–700 ms with an 884 px slide became 10 ms with the place kept (`dbb8fe8`).
- **Use `callAsyncJavaScript`, not `evaluateJavaScript`, for a script whose value is async;** the latter gave nothing back (`61fd815`). Pass an optional as `value.map { $0 as Any } ?? NSNull()`; `value as Any?` does not arrive as `null`.
- **A web view in a window behind others does not paint, and a page not seen runs no transitions or `requestAnimationFrame`.** Bring the window to the front before a capture, give a scroll handler a timer fallback, and in tests check that the page is visible.
- **Make print and PDF use the light palette** (`@media screen and (prefers-color-scheme: dark)` for the dark one), or a dark-mode export prints white on white.

## System services

- **Treat FSEvents' `MustScanSubDirs`, `UserDropped` and `KernelDropped` as "scan everything again",** and gather events for about 250 ms before you apply them. Do not compare watched paths after `resolvingSymlinksInPath`: it drops `/private`, and FSEvents keeps it (`4daccde`, `26b7996`).
- **Never give `NSWorkspace.open` a user file whose type is not on an allow-list of documents and media;** show anything else in Finder, and allow only a fixed list of URL schemes from content. A link in a note could start a script (`5f4da0f`).
- **Build a Quick Look extension without Xcode as a SwiftPM executable whose `main` calls `NSExtensionMain`** (found with `dlsym`). Render the preview to finished HTML in the extension (Quick Look runs no script), send pictures as `cid:` attachments, and give it a strict CSP (`59b8248`).
- **To test an extension, run a copy of the app once with another bundle ID,** then remove it with `pluginkit -r` and `lsregister -u`. macOS takes an extension only from an app that has run, and a copy with the real ID takes over the URL scheme and the preview from the installed app.
- **Expect Core Spotlight to refuse an ad-hoc signed app** (`CSIndexErrorDomain -1000`), and stop after the first refusal until the next launch.
- **Keep on-device AI on the device** (`SystemLanguageModel.default`, no Private Cloud Compute) when the data is about other people.

## Accessibility

- **Give every icon-only control `.accessibilityLabel` and `.help`, hide decorative pictures, and say in words what only a colour or an icon shows** (status, priority, overdue).
- **Send every animation through one helper that honours Reduce Motion and Increase Contrast.**
- **In a test, set `AXEnhancedUserInterface`:** SwiftUI builds the `NSAccessibility` tree only after the app gets it.
