# Pitfalls and anti-patterns

Read this when a build, a test or the linter fails for a reason you do not see, and before you review Go code.

## Pitfalls

| Symptom | Real cause | Fix |
| --- | --- | --- |
| `go mod tidy` keeps dropping a sub-module | Root module doesn't contain `/v2` package | `go get <full-path>@<exact-version>` |
| `cmd.Int(...)` won't assign to `int64` field | v3 returns `int`, not `int64` | Cast: `int64(cmd.Int("x"))` |
| Config defaults disappear after Unmarshal | Defaults set after `Unmarshal` | Feed defaults through `structs.Provider` *before* Unmarshal |
| `--help` shows `default: 0s` for a duration | No `Value:` on the flag | Either set a `Value:` or document via config defaults |
| gopls red squiggles on every import | New module not in any `go.work` | Add to workspace or ignore — `go build` is the truth |
| `cli.Context` undefined | Following v2 examples in v3 code | Action signature is `(context.Context, *cli.Command)` |
| Linter complains about wsl/varnamelen everywhere | Default golangci-lint config | Disable *that linter only* in `.golangci.yml` with a one-line "why" comment; suppress single sites with `//nolint:<linter> // <reason>` |
| `revive` flags every exported type/function | Missing godoc comments | Add `// Name ...` godoc comments; do NOT disable revive |
| `nolintlint` rejects your suppression | Bare `//nolint` or missing reason | Use `//nolint:<linter> // <why this code is the exception>` |
| `go.mod` stuck on an old `go 1.X` | Never bumped after install | Set the latest stable release and let `toolchain` pin the patch; CI's `go-version-file: go.mod` follows |
| golangci-lint dies with `Panic: exhaustruct_v5 ... makeslice: cap out of range` | A struct literal keys a promoted field (Go 1.27 syntax) and the linter is older than the fix | Upgrade golangci-lint (2.15.0 passes); a crashing analyzer ignores `//nolint`. See `modern-go.md` |
| Every `//nolint:exhaustruct` stopped working after a linter bump | v2.13.0 renamed it to `exhaustruct_v5` and runs both | Disable the deprecated `exhaustruct` and rename the directives (`modern-go.md`) |
| Exhaustive `&http.Server{...}` suddenly incomplete | Go 1.27 added `MaxHeaderValueCount` and `DisableClientPriority` | Add both; zero/false are the correct defaults |
| Test sleeps a real second waiting for a TTL | `time.Sleep` against the wall clock | Wrap the body in `synctest.Test` and use `synctest.Sleep` (1.27) — synthetic clock, instant |
| `synctest` expiry test flakes at the boundary | Fake-clock sleep lands *exactly* on the deadline; `IsExpired` uses a strict `Before` | Sleep past the deadline, not onto it |
| `tools.go` blank imports drift from CI versions | Pre-1.24 tooling pattern | Migrate to `tool` directive in `go.mod` (`go tool add <path>`) and `go tool <name>` to run |
| Binary at repo root instead of `./cmd/<binary>` | `main.go` left at top level | Move to `cmd/<binary>/main.go`; update justfile target |

## Anti-patterns to refuse

- **Manual `os.Args` parsing in subcommands.** v3's `cmd.Args()` is enough.
- **`init()` for CLI wiring.** Build the command tree in a factory function (`Execute()`); easier to test.
- **`os.Exit` deep inside a subcommand.** Return an error; the root prints + exits.
- **`internal/domain` importing third-party clients.** That file belongs in `internal/infra/<name>` instead. Domain stays pure.
- **`Makefile` instead of `justfile`.** Make's tab/space rules and POSIX-shell-isms keep hurting new contributors. `just` recipes read like recipes.
- **`viper` in new code.** koanf does the same job with one-tenth the dependency tree. Choose viper only when extending an existing viper-based project.
- **Wide-open `replace` directives.** Pin via `go.mod` `require` lines; only use `replace` for genuinely forked dependencies.
- **Skipping the linter on CI.** golangci-lint runs on every push and PR; it's a *required* check, not advisory.
- **Disabling a linter globally to make red squiggles go away.** Disable globally only with a one-line justification in `.golangci.yml`; otherwise suppress per-line with `//nolint:<linter> // <reason>` and a real reason.
- **Bare `//nolint` or file-wide `//nolint:all`.** Every suppression names the linter *and* explains why. `nolintlint` enforces this — leave it on.
- **Undocumented exported names.** Every exported type/function/constant/variable needs a godoc comment starting with its name. `revive`'s `exported` rule catches this; don't disable it.
- **Staying behind the latest Go.** Track the latest stable release in `go.mod` and use its features. Two releases behind means no security fixes upstream.
- **Reaching for third-party packages the stdlib now ships.** Default to `log/slog`, `slices`/`maps`/`cmp`, `errors.Join`, `sync.OnceValue`, `iter.Seq` — only pull in `zap`/`zerolog`/`lo`/`pkg/errors` when an existing repo already does.
- **GORM for new Postgres code.** Use `pgx/v5` directly, or `database/sql` over pgx, optionally with `sqlc` for typed queries. GORM's reflection layer hides cost, auto-migrate is dangerous in prod, and the API papers over Postgres features you'll eventually need.
- **`any` / `interface{}` to dodge writing types.** Prefer concrete types, named interfaces with method sets, or generics (`[T any]`, `[T comparable]`, `[T Number]`). A `map[string]any` config blob or an `any`-returning helper is almost always a generic in disguise. Reserve `any` for genuinely heterogeneous boundaries (JSON decode targets, `slog.Attr`, reflection-based plugin loaders).
- **`switch v.(type)` chains over `any`.** If you're type-switching on more than two branches, lift the dispatch into a generic function or a closed interface (sealed via an unexported method). Type switches that grow over time are how callers end up panicking on a case that was never added.
- **Hand-rolled DI past ~10 constructors.** Reach for `go.uber.org/fx` — its lifecycle hooks give you correct shutdown ordering and the graph is validated at startup, not at the first request.
- **Bespoke tracing or metrics formats.** Default to OpenTelemetry (any backend) and Prometheus (scrape endpoint). Don't reinvent context propagation or write a custom `/health` JSON when stdlib + the common contrib instrumentations cover it.
