# Releases and packaging

How the Daftar apps ship: a Homebrew cask on the Mac, AUR `-bin` packages on Arch, GitHub releases for both. Commits are named by repository: `mac`, `linux`, `droid`.

## Versions and tags

- **Release with one recipe:** refuse a dirty tree, write `VERSION` (and every crate's version), commit it alone, tag `vX.Y.Z`, push. In CI, check that `v$(cat VERSION)` equals the tag before you build.
- **Use annotated tags only;** `push --follow-tags` ignores a lightweight tag, so the release workflow never ran (`droid`).
- **Have the release check ask git, not the filesystem, that the changelog is tracked and real;** `commit -a` skips new files, and a release once shipped with an empty "What's new" (`droid 95e242b`).
- **Derive a build number from the version string,** so it never goes backwards.

## Publishing

- **Publish a GitHub release as a draft:** retry each `gh` call with backoff, create it idempotently (`gh release view || gh release create`), upload with `--clobber`, check each asset's sha256 against the built file, and only then set `--draft=false --latest`. GitHub fails calls for minutes now and then; an upload stopped half way and left an empty draft (`droid 3adf9a6`).
- **Build and check the real release artifact on every push,** not only the debug build; a minifier stripped classes loaded by name and SSH failed only in the signed build (`droid 26b2b37`).
- **Pin dependencies that parse untrusted bytes (a terminal emulator) to an exact version,** and read each update before you take it.
- **Group crates that release together into one Dependabot group** (`gtk4`, `libadwaita`, `webkit6`, `soup3`, `glib*`, `gio*`); split pull requests do not build.

## macOS

- **Assemble the `.app` from SwiftPM's output in a script (`just app`).** Find the resource bundle's folder instead of hard-coding it, since Xcode's SwiftPM on CI writes a flat bundle and the command line tools nest `Contents/Resources`, and check with `cmp` that the copied assets are the fresh ones. v0.3.0 failed to build on this (`mac d6143af`).
- **Sign nested code first (extensions with their entitlements), then the app; never `codesign --deep`,** which signs an extension again without its sandbox entitlement, and Quick Look refuses it. Ad-hoc signing (`--sign -`) is enough for a cask, but Core Spotlight refuses it.
- **Zip with `ditto -c -k --keepParent`,** which keeps the bundle's metadata.
- **Ship through a Homebrew tap cask that a `bump` workflow updates after the release.** The app's release job does the bump itself: it clones the tap with a deploy key that has write access, changes its own formula or cask, and pushes. A push with a deploy key starts the tap's CI, and a push with the workflow's own token does not. A deploy key is made with `gh` and never expires, and no API makes a personal access token. A daily run of the bump is the fallback (`daftar-linux`, `daftar-mac`, 2026-11-27). The cask is the only install path: never copy a test build into `/Applications`.

## Linux

- **Build and test the GUI in an `archlinux:latest` container in CI:** it has the newest GTK, libadwaita and WebKitGTK, as the target machines do. Build the GTK-free CLI on a matrix (x86_64 and aarch64 Linux, both Mac architectures, Windows) and attach everything with `softprops/action-gh-release`.
- **Ship an AUR `-bin` package from the release tarball:** `provides` and `conflicts` the source and sibling packages, optional runtime pieces as `optdepends` (`webp-pixbuf-loader`, `librsvg`, `libavif`, `git`, `neovim`), and the LICENSE fetched at the tag. Ship a separate CLI-only `-bin` package that needs only `glibc` and `gcc-libs`.
- **Make the AUR update a CI job after the release is public, with a recipe that also runs by hand:** bump `pkgver`, reset `pkgrel`, `updpkgsums`, `makepkg --printsrcinfo`, push `PKGBUILD` and `.SRCINFO` over SSH, and commit them back to the app's repository. In an `archlinux` container, run the `makepkg` part as a user that is not root (makepkg refuses root), and push with a key only for CI (no passphrase) and the AUR's host key pinned in `GIT_SSH_COMMAND`. The AUR search may show the old version for a while (`daftar-linux`, 2026-11-27).
- **Install the desktop entry and the icon under the app id, with `StartupWMClass` set to it.**
- **Generate an embedded web bundle in a build step that every recipe depends on (`just web`), and do not commit the output;** `include_dir!` needs the folder at compile time.
