---
name: android-projects
description: Parham's rules for his Android apps (elpasaporte/pasaporte-android, elcuaderno/daftar-android and any new one) — Jetpack Compose and Material 3 from the Compose BOM, AGP 9 with built-in Kotlin, build-logic convention plugins with the SDK levels in one place, JDK 17, Kotlin and Android lint warnings as errors, JVM-first tests with Robolectric, a justfile, and CI on GitHub Actions that builds what a machine without the Android SDK cannot. Use when you start an Android app, upgrade the Compose BOM, AGP, Kotlin or compileSdk, fix a CI failure in an Android repository (a deprecation, ktlint, lint, R8), or migrate a deprecated Compose API (text fields, ListItem, Slider).
---

# Android projects

Parham has two Android apps: [pasaporte-android](https://github.com/elpasaporte/pasaporte-android) (a gopass client) and [daftar-android](https://github.com/elcuaderno/daftar-android) (Daftar, an Obsidian reader). pasaporte-android copied its build setup from daftar-android, so both have the same toolchain. A new app copies the same setup, and its repository is cloned and declared as the rule "Clone a repository in its place and declare it" of the global `~/.claude/CLAUDE.md` says. Each repository has a `CLAUDE.md` with what is special to that app; read it first. This skill holds what is true for all of them.

## Read these when the task needs them

| File (beside this one) | Read it before |
| --- | --- |
| `compose-migrations.md` | an upgrade of the Compose BOM or material3, or a CI failure on a deprecated Compose API |
| `scripts/listitem.py` | the material3 1.5 `ListItem` migration on many call sites |

## The setup

- **AGP 9 compiles Kotlin itself.** Never apply `org.jetbrains.kotlin.android`. There is no `kotlin { }` extension; set the compiler options on the `KotlinJvmCompile` tasks in `build-logic/`.
- **JDK 17 for the build.** AGP 9 rejects a newer JDK with an error that does not say so. CI uses Temurin 17. Robolectric needs Java 21 to run SDK 37, so tests pin `sdk=34` in `robolectric.properties` for each module.
- **The SDK levels are in one place:** `object AndroidSdk` in `build-logic/convention/src/main/kotlin/ProjectExtensions.kt`. daftar-android repeats them in `baselineprofile/build.gradle.kts`. When the levels change, also change the `justfile` (`sdk` and `doctor` recipes), the `README.md` and the `CLAUDE.md`.
- **A minor API level is set with `release(…) { minorApiLevel = … }`.** Compose 1.13 needs compileSdk 37.1 or later. Both apps use 37.2:

  ```kotlin
  commonExtension.compileSdk {
      version = release(AndroidSdk.COMPILE) { minorApiLevel = AndroidSdk.COMPILE_MINOR }
  }
  ```

  The SDK platform package is then `platforms;android-37.2`.
- **Warnings are errors.** `allWarningsAsErrors` is on for Kotlin and `warningsAsErrors` is on for Android lint. Thus a deprecation in a new library release fails CI. Migrate the call. Do not turn the flag off, and do not add `@Suppress("DEPRECATION")` unless the replacement does not exist yet.
- **Compose versions come from the BOM.** Do not give a version to a Compose artifact that the BOM covers (material3 included). The adaptive libraries are not in the BOM and have their own version.
- **Keep Android out of the core modules.** Logic goes into `kotlin("jvm")` modules under `core/`. Their tests run in seconds, and the compiler stops a `Context` from getting in.
- **Use `just`.** `just ci` runs what CI runs: ktlint, Android lint, the tests and the debug build. `just fmt` formats.

## CI is the build machine

The Linux machine has no Android SDK and no JDK 17. Do not install them for one upgrade. Push the change to a branch, open a PR, and let CI build it. The workflow `ci.yaml` has four jobs: "Format and linting" (`ktlintCheck lintDebug`), "Tests", "Build APK", and "Release build survives R8" (`lintRelease assembleRelease` and `tools/verify-apk.sh`). Read the log of a red job with `gh run view <id> --log-failed`. One push often shows only the first error in each module, so expect two or three rounds.

Before you push, run ktlint locally to remove one round. The Gradle plugin `org.jlleitschuh.gradle.ktlint` 14.2.0 uses ktlint 1.5.0. A portable Temurin 21 JRE and the ktlint 1.5.0 binary are in `~/.cache/dep-sweep/tools/`:

```bash
PATH=~/.cache/dep-sweep/tools/jre/bin:$PATH ~/.cache/dep-sweep/tools/ktlint 'app/src/**/*.kt' 'core/**/src/**/*.kt'
```

Add `-F` to format. If the folder is gone, download the JRE from Adoptium and the `ktlint` binary from its GitHub release 1.5.0. The release workflow runs only on a `v*` tag, so a push to `main` does not publish anything.

## Upgrades

- Dependabot opens one PR for each library. The Compose BOM PR fails alone when the new Compose needs a code change. Do the upgrade in one branch: the BOM, compileSdk and the code migration together.
- Before you write code against a new Compose API, read its current documentation and the release notes. When you need the exact signature, read the source JAR from Google Maven (`dl.google.com/android/maven2/androidx/...-sources.jar`).
- **Kotlin 2.5 turns on the unused return value checker**, and `allWarningsAsErrors` makes each ignored result fatal, above all a bare `runCatching { }`. Kotlin's own answer, `val _ = …`, fails ktlint 1.5.0 (it reads it as a badly named backing property). daftar-android routes such calls through `ignoringFailure` in `core/data/.../Failures.kt` and compiles test code with `-Xreturn-value-checker=disable` on the `KotlinJvmCompile` tasks whose name contains `Test` (2026-12-08, #55). Kotlin 2.5 with Hilt 2.61 also needs `kotlin-metadata-jvm` forced to the Kotlin version in the root `build.gradle.kts`.
- A CI pass proves the build, the unit tests, lint and R8. It does not prove how a text field, a gesture or the keyboard acts on the phone. For a change to the input, write a checklist for the device test in the PR body, and tell Parham that the test on the phone is still open.

## Secrets in the UI

pasaporte-android keeps secrets as a `CharArray` and wipes them after use. A secure field uses `OutlinedSecureTextField` with a `TextFieldState`. Copy the text out with `toCharArray()` from `ui/SecretText.kt`, which reads the `CharSequence` and makes no `String`. Then call `state.clearText()`. Do not call `state.text.toString()` on a secret.
