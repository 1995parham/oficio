---
name: go-projects
description: Use when scaffolding a Go CLI or service, writing or reviewing Go code, adding a command or a config key, choosing a Go library, upgrading the Go version, fixing a golangci-lint failure, or writing Go that talks to NATS JetStream. Rules for golang-standards/project-layout, the latest Go release and its features, real types and generics instead of any, golangci-lint with nearly every linter on, urfave/cli v3, koanf v2, log/slog, justfile and GitHub Actions.
---

# Go projects

**This skill is the rule.** Its defaults are what its author, Parham Alvani, wants in new code, and they win over what an existing repository happens to do. Four of them come first:

1. **The layout is [golang-standards/project-layout](https://github.com/golang-standards/project-layout).**
2. **As much golangci-lint as we can**: `default: all`, a short global disable list, and every other exception suppressed on its line with a reason.
3. **Types, not `any`**: a concrete type, a named interface or a type parameter. Use generics, generic methods (Go 1.27) included.
4. **The latest Go release and its new features.** Bump within a release of upstream, and use what the release adds.

**The layout fixes where code goes inside one repository, not which repository.** Before you start a new Go repository, a new binary under `cmd/`, or a service that could live beside an existing one, ask the user: a new repository or an existing one, a monorepo or separate repositories. Give your recommendation with the question. A new repository goes where the user's own `~/.claude/CLAUDE.md` puts repositories, when it says so.

**The reference projects show the layout and the wiring, not the library picks.** [1995parham/koochooloo](https://github.com/1995parham/koochooloo) is the reference for the directory layout, the fx wiring and the CI workflows, but it uses cobra, zap and GORM: in a new repository this skill's table wins. [1995parham/cheshmhayash](https://github.com/1995parham/cheshmhayash) is the reference for urfave/cli v3 with koanf v2, but not for its linter config. When you work *inside* one of them, follow what is there and offer the move to these defaults; do not rewrite it unasked.

## Read these when the task needs them

| File (beside this one) | Read it before |
| --- | --- |
| `modern-go.md` | writing new Go code, bumping the Go version, or chasing a linter failure after an upgrade |
| `cli-config.md` | adding a command or a flag, or wiring configuration (urfave/cli v3, koanf v2, the version stamp) |
| `tooling.md` | touching a `justfile`, `.golangci.yml`, a workflow or `go.mod` |
| `service.md` | an HTTP service: echo, pgx, metrics, tracing, fx |
| `nats.md` | code that talks to NATS JetStream |
| `pitfalls.md` | chasing a failure with an unclear cause, or reviewing Go code: symptoms with their fixes, and the patterns to refuse |

## Before you say it is done

Run all four in the repository and read the output; a change is not finished while one of them fails:

```bash
go build ./...
go test -race ./...
golangci-lint run        # zero findings, with no linter disabled to get there
go mod tidy && git diff --exit-code go.mod go.sum
```

Then check the change against the four rules at the top: is anything new typed `any`, was a linter silenced without a reason, did a file land outside the layout, and is a newer language or library feature the better fit?

## Defaults

| Decision | Pick | Reason |
| --- | --- | --- |
| Go version | The latest stable release (1.27 on 2026-11-19; check `go version`). Pin `go 1.X` in `go.mod`; let `toolchain` follow patch releases. | Modern stdlib (`slog`, `slices`, `maps`, `iter`, `cmp`, `synctest`, `encoding/json/v2`) and language features (range-over-int, range-over-func, generic type aliases, `new(expr)`, generic methods) are only available on recent toolchains. Bump within a release of upstream. |
| Types | A concrete type, a named interface, or a type parameter; never `any` to avoid writing a type. | Safety at compile time, no boxing, no cast at the call site. `modern-go.md` has the rules and a generic-method example. |
| Logger | `log/slog` (stdlib) | Structured logging in the stdlib since 1.21; no third-party dependency. Use `zap`/`zerolog` only when an existing repo already commits to it. |
| CLI framework | `github.com/urfave/cli/v3` | Stdlib `context.Context` plumbing built in; smaller surface than cobra; no codegen. cobra only in a repository that already uses it. |
| Config | `github.com/knadh/koanf/v2` | Provider/parser split keeps the binary small. Layers defaults → file → env → flags cleanly. |
| Config format | TOML (koochooloo) or YAML | TOML matches the koochooloo precedent; YAML is fine for human-edited config. Both via koanf parsers. |
| Project layout | [golang-standards/project-layout](https://github.com/golang-standards/project-layout) — `cmd/<binary>/main.go` + `internal/cmd` + `internal/infra` + `internal/domain`, plus `api/`, `configs/`, `deployments/`, `build/package/`, `docs/` as needed. | Community-consensus layout; predictable for outside contributors. Note it is community, not officially blessed by the Go team — but the convention is broad enough that following it is the path of least friction. |
| DI | none for small CLIs; **`go.uber.org/fx`** once the dependency graph grows (HTTP server + DB + queue + scheduler + telemetry). | fx gives lifecycle hooks (`OnStart`/`OnStop`), graceful shutdown ordering, and graph validation at startup. Constructor-injection style fits Go better than tags-on-structs. Reach for it when you find yourself writing a 40-line `main` that wires components by hand. |
| HTTP framework | `github.com/labstack/echo/v5` (default) or `github.com/gofiber/fiber/v3` (when raw throughput matters more than stdlib compatibility) | Both have first-class middleware, route groups, validators, and OpenTelemetry instrumentation. Pick one per repo; do not mix. Echo's `net/http` compatibility makes it the safer default; fiber's fasthttp engine wins on benchmarks but breaks the `http.Handler` contract. Stdlib `net/http` + `ServeMux` (1.22+) is fine for the smallest services. |
| Postgres driver | `github.com/jackc/pgx/v5` (direct or via `database/sql` adapter) — **not** GORM. | Native Postgres types (arrays, JSON, ranges, LISTEN/NOTIFY), no reflection-heavy ORM layer, predictable SQL. Pair with `sqlc` for type-safe queries or write SQL by hand. GORM hides cost, surfaces footguns (N+1, auto-migrate in prod), and the abstraction leaks when you need anything Postgres-specific. |
| Metrics | `github.com/prometheus/client_golang/prometheus` + `/metrics` HTTP endpoint | Prometheus is the de-facto standard; the official client is well-maintained. Register collectors in `internal/infra/metrics`; expose via the same HTTP server or a sidecar mux. |
| Tracing | OpenTelemetry — `go.opentelemetry.io/otel` + an OTLP exporter | Vendor-neutral; switches backends (Jaeger, Tempo, Honeycomb, Datadog) by swapping the exporter. Use the contrib instrumentations for echo/fiber/pgx/grpc; don't hand-instrument what's already covered. |
| Version stamp | `github.com/carlmjohnson/versioninfo` | `--version` shows VCS commit + dirty flag with zero ldflags. |
| Linter | `golangci-lint` v2 with `default: all` and the disable list kept *short*; suppress noise per-line with `//nolint:<linter> // <reason>` rather than disabling globally. | Fail fast on the lint server. A small global disable list is fine; everything else gets an inline opt-out with a documented reason so reviewers can audit it. |
| Task runner | `justfile` | Discoverable (`just --list`), no Makefile-isms, ships with one binary. |
| CI | GitHub Actions: **lint (golangci-lint, required)**, test, build, codeql, dependabot | `golangci-lint` runs on every push and PR — no exceptions. Mirrors koochooloo's `.github/`. |
| Tool deps | `tool` directive in `go.mod` (Go 1.24+) | Replaces the old `tools.go` + blank-import trick. `go tool <name>` runs them. |
| License | Apache-2.0 (`LICENSE` at repo root) | Standard for new OSS Go tooling; matches NATS / Synadia / HashiCorp ecosystem. |
| Module path | `github.com/<owner>/<repo>` | Matches the canonical Go tooling assumption; avoids vanity-URL maintenance. |

## Repository skeleton

Follows [golang-standards/project-layout](https://github.com/golang-standards/project-layout) — `cmd/` for entrypoints, `internal/` for private code, `api/` for protocol definitions, `configs/` for sample config, `deployments/` for compose/k8s/helm, `build/package/` for Dockerfiles, `docs/` for prose. The layout is community convention, not Go-team blessed, but new contributors recognize it on sight.

```text
<repo>/
├── LICENSE
├── README.md
├── .gitignore                       # /<repo>, /dist/, *.test, *.out, coverage.*, .DS_Store, /.idea, /.vscode
├── .golangci.yml                    # linter config (see below)
├── justfile                         # build/test/lint/tidy/update recipes
├── go.mod
├── go.sum
├── cmd/
│   └── <binary>/
│       └── main.go                  # 5-line entrypoint that calls internal/cmd.Execute()
├── internal/
│   ├── cmd/                         # CLI command tree (urfave/cli v3 *Command)
│   │   ├── root.go                  # root command, wires subcommand groups
│   │   └── <group>/                 # one package per subcommand group
│   │       ├── <group>.go           # returns *cli.Command containing leaf commands
│   │       └── <verb>.go            # one file per leaf command
│   ├── domain/                      # pure logic — no external I/O
│   │   ├── model/                   # entity types (rarely needed in CLI tools)
│   │   └── <area>/                  # domain services, classifiers, validators
│   └── infra/                       # adapters that talk to the outside world
│       ├── config/                  # koanf wrapper
│       ├── logger/                  # log/slog handler setup (when needed)
│       └── <client>/                # external API clients, DB drivers, etc.
├── api/                             # OpenAPI / Proto / k6 scripts (when relevant)
├── configs/                         # config.example.toml
├── deployments/                     # docker-compose.yml, k8s/, helm/ (when relevant)
├── build/package/                   # Dockerfile, docker-bake.json (when relevant)
├── docs/                            # ROADMAP.md, architecture notes
└── .github/
    ├── workflows/
    │   ├── test.yaml                # lint + test (codecov) + build
    │   └── codeql.yml               # security scan, weekly schedule
    └── dependabot.yml               # gomod + github-actions weekly
```

Drop `api/`, `configs/`, `deployments/`, `build/package/` for a CLI-only project. Keep them as soon as you ship a server, container, or config file.

## The thin entrypoint

`cmd/<binary>/main.go` should be small enough to read in one breath:

```go
package main

import "github.com/<owner>/<repo>/internal/cmd"

func main() {
    cmd.Execute()
}
```

`internal/cmd/root.go` does the work — it builds the command tree, registers subcommand groups (one factory per group), prints VCS info, and calls Run. Keeping `main` thin is what lets you test the command wiring from another binary or from `go test`.

## Comments on exported identifiers

Every exported type, function, method, constant, and package-level variable **gets a godoc comment**. The comment starts with the identifier's name and is one or more complete sentences:

```go
// Config holds the loaded configuration tree, layered from defaults,
// the on-disk config file, environment variables, and CLI flags.
type Config struct { ... }

// Load reads cfg from the file at path. It returns the first non-nil
// error from any provider; partial loads are reported but not fatal.
func Load(path string) (*Config, error) { ... }
```

Package docs go in `doc.go` (or above `package xyz` in the smallest file) and start with `Package xyz ...`.

This is enforced by `revive`'s `exported` rule (which is part of the default golangci-lint set). Don't disable revive globally to silence it — fix the missing comment, or annotate the one legitimate exception with `//nolint:revive // <reason>`.

## The domain / infra / cmd split

The three internal trees have **strict directionality**:

- `internal/cmd` may import `internal/domain` *and* `internal/infra`.
- `internal/infra` may import `internal/domain` (to fulfill domain interfaces).
- `internal/domain` may import *nothing else in the project*.

If `internal/domain` ends up importing `github.com/nats-io/...`, you've mis-classified — that file belongs in `internal/infra/<name>`. The litmus test: can this package be unit-tested with no network, no filesystem, no clock, no external client? If yes, it's domain.

For tiny CLIs (one verb, no business logic) you can collapse this to just `internal/cmd` + `internal/infra` — see "When to break the defaults" below.

## When to break the defaults

- **Tiny one-binary tool with three flags.** Skip koanf entirely; bind flags directly to a config struct. Skip `internal/domain` — everything can live in `internal/<area>`. The overhead isn't worth it.
- **Library, not binary.** Drop `cmd/`; export from the repo root. Don't make consumers traverse `internal/` paths.
- **HTTP service.** Keep every default and read `service.md` for the stack.
- **TUI.** Most of this still applies, but the CLI framework choice flips to `bubbletea` (or `tview`) and the root command lives inside the program loop.

## Reference

- **[1995parham/koochooloo](https://github.com/1995parham/koochooloo)** — the reference for layout and wiring: koanf TOML config with `structs` defaults, echo v5 under `internal/infra`, JWT + OIDC auth, an embedded React admin SPA, OTel telemetry, fx DI, k6 load tests, docker-bake, codecov. It differs from this skill in three picks (cobra, zap, GORM); do not copy those into a new repository.
- **[1995parham/cheshmhayash](https://github.com/1995parham/cheshmhayash)** — a NATS dashboard with urfave/cli v3 + koanf v2 (TOML and YAML files, environment variables, `structs` defaults) and a version set with `-ldflags` in `internal/version`. Its linter config is looser than this skill asks; do not copy it.
- [urfave/cli v3 migration guide](https://cli.urfave.org/migrate-v2-to-v3/)
- [knadh/koanf README](https://github.com/knadh/koanf)
- [golangci-lint v2 linter list](https://golangci-lint.run/usage/linters/)
