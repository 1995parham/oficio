# An HTTP service

Read this when the repository serves HTTP, talks to a database, or needs metrics and tracing. The defaults table in `SKILL.md` gives the picks; this is how they fit together.

- **`echo/v5`** (or `fiber/v3` if you've benchmarked and need fasthttp). Mount under `internal/infra/http` with handlers; route registration goes in a `Register(g *echo.Group)` method per handler group. Note v5 changed the handler signature: the context is a concrete `*echo.Context` pointer, not v4's `echo.Context` interface — `func (h URL) List(c *echo.Context) error`.
- **`pgx/v5`** for Postgres in `internal/infra/db` — never GORM. Pair with `sqlc` if you want type-safe generated query code.
- **`prometheus`** collectors in `internal/infra/metrics`, exposed at `/metrics`.
- **OpenTelemetry** SDK + OTLP exporter in `internal/infra/telemetry`. Use contrib instrumentation for echo/fiber/pgx so spans propagate without hand-rolling.
- **`log/slog`** with a JSON handler in production, text in dev. Attach the trace/span IDs from the OTel context to every log via a `slog.Handler` wrapper so logs and traces correlate.
- **`go.uber.org/fx`** for DI once the constructor list outgrows a readable `main` (see koochooloo for the canonical wiring). Lifecycle hooks (`OnStart`/`OnStop`) give you graceful shutdown ordering for free — HTTP server stops *before* the DB pool closes.
- Business interfaces live in `internal/domain/service`; handlers depend on the interface, infra provides the implementation.

**koochooloo shows this wiring** (fx, echo v5, OpenTelemetry), but it uses GORM and zap. Take the wiring from it, and pgx and `log/slog` from this skill.

**A long-running daemon that reloads its config** adds an `fsnotify` watch on the koanf file provider and emits a signal on change; it does not re-read the file on every request.
