# Tooling: just, golangci-lint, CI and modules

Read this before creating or changing a `justfile`, `.golangci.yml`, a workflow or `go.mod`.

## justfile

Default `just` invocation lists recipes:

```just
default:
    @just --list

build:
    @echo '{{ BOLD + CYAN }}Building <binary>{{ NORMAL }}'
    go build -o <binary> ./cmd/<binary>

update:
    @cd ./cmd/<binary> && go get -u

test:
    go test -race -v ./... -covermode=atomic -coverprofile=coverage.out

lint:
    golangci-lint run -c .golangci.yml

tidy:
    go mod tidy
```

For server/daemon projects, add the koochooloo `dev` recipe that drives `docker compose -f deployments/docker-compose.yml` and a `seed`/`database` recipe that runs migrations against the dev environment.

## .golangci.yml

**Posture (Parham's rule: as much golangci-lint as we can):** `default: all`, disable as little as possible globally, and silence the few legitimate exceptions per-line with `//nolint:<linter> // <why>`. A line-level opt-out is reviewable; a global disable is invisible. If a linter fires often enough that you're tempted to disable it, fix the code first.

```yaml
---
version: "2"
linters:
  default: all
  disable:
    # Deprecated names: with `default: all` the old linter runs beside its
    # replacement and reports everything twice.
    - exhaustruct
    - gomodguard
    - wsl
    # Keep the rest short. Each entry needs a one-line "why".
    - depguard # needs a curated allowlist; turn it on when one exists
    - gomodguard_v2 # same reason as depguard
    - tagliatelle # struct tags follow the external API's naming, not Go style
    - varnamelen # short receiver and loop names are idiomatic Go
    - wsl_v5 # whitespace rules produce more churn than signal
  settings:
    revive:
      # `revive` stays enabled: it is what enforces godoc comments on
      # exported names. Tune its rules here; never disable it.
      rules:
        - name: exported
          arguments: ["checkPrivateReceivers", "disableStutteringCheck"]
        - name: package-comments
        - name: var-naming
    wrapcheck:
      # Don't double-wrap stdlib-style sentinels.
      ignore-sigs:
        - .Errorf(
        - errors.New(
        - errors.Unwrap(
        - errors.Join(
        - .Wrap(
        - .Wrapf(
issues:
  # `nolintlint` stays on (it is in `default: all`), so every suppression must
  # name the linter and carry a reason. This is the contract.
  max-issues-per-linter: 0
  max-same-issues: 0
```

This config passes `golangci-lint config verify` on 2.15.0 (2026-11-19). Run `golangci-lint help linters | grep deprecated` after each linter upgrade and move any new name into the first group.

**cheshmhayash is not the model for this file.** Its `.golangci.yml` keeps `default: all` but disables 32 linters, `varnamelen`, `exhaustruct` and `depguard` among them. When you work in a repository whose disable list is longer than the one above, do not copy it to a new repository, and offer to turn linters back on one at a time.

### Line-level suppression: the only acceptable shape

```go
// One linter, with a reason. The reason is mandatory; `nolintlint` rejects
// bare `//nolint` and `//nolint:foo` without `//` reason.
sum := 0 //nolint:revive // accumulator name is fine in a 4-line loop

// Multiple linters in one directive:
if err := f.Close(); err != nil { //nolint:errcheck,gosec // best-effort close on shutdown
    // ...
}

// Whole-block suppression — put the directive on the block opener:
//nolint:gocyclo // state machine, splitting it hurts readability more than the cyclo score
func dispatch(ev Event) error {
    // ...
}
```

Rules of thumb:

- **Never** use a bare `//nolint` or a file-wide `//nolint:all`. Reviewers can't tell what was being silenced or why.
- The reason text after `//` must explain *why this code is the exception*, not *what the linter does*. "errcheck — Close in defer" is bad; "best-effort close on shutdown, nothing to do on error" is good.
- If you find yourself writing the same `//nolint` reason three times in a package, that's a signal to *fix the code* (extract a helper, restructure) or open a discussion about adding the linter to the global disable list — not to keep stamping suppressions.
- `wrapcheck`, `revive`, `errcheck` are kept on because they catch real bugs. Suppress per-line when you have a reason, not globally.

## .github/workflows

Two workflows in koochooloo:

- `test.yaml` — **`lint` job is mandatory** and runs on every push/PR via `golangci/golangci-lint-action@v9` (or current major). It must block merges. Then a `test` job (with codecov upload), and a `build` job that runs after both pass. Use `actions/setup-go@v7` with `go-version-file: "go.mod"` so the runner tracks `go.mod` automatically — and bump `go.mod` to the latest stable Go so the runner picks it up. `version: latest` on the lint action is on purpose: the repositories follow the latest linter. The price is that a linter release can turn CI red with no code change; when that happens, read `modern-go.md` (a renamed linter) before you touch the code.
- `codeql.yml` — security analysis on push, pull request, and a weekly cron (`0 6 * * 1`).

```yaml
# .github/workflows/test.yaml — the lint job
jobs:
  lint:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-go@v7
        with:
          go-version-file: "go.mod"
      - uses: golangci/golangci-lint-action@v9
        with:
          version: latest
          args: --timeout=5m
```

`dependabot.yml` watches `gomod` and `github-actions` weekly so the toolchain, linter version, and module pins stay current automatically.

For service repos add a `docker` job (needs: lint+test) that does `docker/bake-action@v7` against `build/package/docker-bake.json`.

## Go module hygiene

- `go get pkg@vX.Y.Z` for new deps. Pin a version, never blind `@latest`.
- `go get -u` only when you have time to run the test suite afterwards.
- `go mod tidy` after every meaningful import change.
- `go build ./cmd/<binary>` for a single binary; `go build ./...` won't work with `-o /path` because it tries to write *N* outputs to one path.
- gopls "module not in workspace" warnings on a fresh repo are noise — they go away once the directory is opened as its own workspace or referenced from a `go.work` file. Don't paper over by importing wrong paths.
