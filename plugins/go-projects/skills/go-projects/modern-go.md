# Modern Go: features, types and upgrades

Read this before writing new Go code, before bumping the Go version of a repo, and when a linter starts failing after an upgrade.

## Use the latest release and what it brought

Parham's rule: go with the latest stable Go and use its new features. The latest stable was **1.27** when this file was last checked (2026-11-19, released 2026-08); run `go version` and look at <https://go.dev/dl/> before you assume it still is. Pin `go 1.X` of the latest release in `go.mod` and let `toolchain` follow the patch releases. A newer release than this file knows is not a reason to hold back: read its release notes and use what it adds.

The standard library has absorbed most of what people used to pull in third-party packages for, so reach for it first.

## Types, not `any`; generics, not type switches

Parham's rule: use a type instead of `any`, and use generics, the newest forms included.

- **A parameter, field or return value has a real type.** A concrete type first, then a named interface with a method set, then a type parameter (`[T any]`, `[T comparable]`, `[T Number]`). `any` is for the edges that are heterogeneous by nature: a JSON decode target, a `slog.Attr` value, a reflection or plugin boundary.
- **A function that takes `any` and switches on `.(type)` is a generic function in disguise.** `func Sum[T Number](xs []T) T` beats `func Sum(xs []any) any` on safety, speed (no boxing) and at the call site (no cast on the result).
- **A `map[string]any` config blob is a struct that was not written yet.** Write the struct.
- **A type switch with more than two branches** becomes a generic function or a closed interface (sealed with an unexported method), so a case that was never added is a compile error and not a panic.
- **Generic methods (1.27).** A method may declare type parameters of its own, so a conversion no longer has to be a free function:

```go
// Stack is a typed stack.
type Stack[T any] struct {
    items []T
}

// Map returns a stack of the converted items. U belongs to the method, not to the type.
func (s *Stack[T]) Map[U any](convert func(T) U) *Stack[U] {
    out := &Stack[U]{items: make([]U, 0, len(s.items))}
    for _, item := range s.items {
        out.items = append(out.items, convert(item))
    }

    return out
}
```

  Two limits: an interface method still cannot declare type parameters, and a generic method does **not** satisfy an interface. Keep generic methods on concrete types and keep interfaces monomorphic. This example compiles with Go 1.27.4.
- **Generic type aliases (1.24)**: `type Set[T comparable] = map[T]struct{}`.
- **Spell it `any`, never `interface{}`**, on the rare line where `any` is right.

## Features worth using by default

- **`log/slog`** (1.21) — structured logging. Replaces zap/zerolog for new code. Use `slog.SetDefault(slog.New(slog.NewJSONHandler(os.Stdout, nil)))` in `main`, then `slog.InfoContext(ctx, "msg", "key", value)` everywhere.
- **`slices`, `maps`, `cmp`** (1.21) — generic helpers (`slices.Sort`, `slices.Contains`, `maps.Keys`, `cmp.Or`, `cmp.Compare`). Stop hand-rolling these.
- **`min`, `max`, `clear`** (1.21 builtins) — `clear(m)` empties a map without allocation.
- **`errors.Join`** (1.20) + **`%w` wrapping** + **`errors.Is/As`** — wrap with context (`fmt.Errorf("loading config: %w", err)`); never return bare errors from infra. Use `errors.Join(err1, err2)` for "both happened."
- **`sync.OnceFunc` / `OnceValue` / `OnceValues`** (1.21) — replaces the `sync.Once` + closure boilerplate.
- **`context.WithoutCancel`, `WithDeadlineCause`, `AfterFunc`** (1.21) — use `WithoutCancel` when fanning out cleanup that must outlive the request.
- **Range over int** (1.22) — `for range 10 { ... }` instead of a C-style loop.
- **Loop variable per-iteration scope** (1.22) — the `i := i` shadow dance is no longer needed inside `for ... range`.
- **`net/http.ServeMux` patterns** (1.22) — `mux.Handle("GET /users/{id}", h)` with method matching and path wildcards. Skip third-party routers for simple services.
- **`math/rand/v2`** (1.22) — properly seeded by default; no `rand.Seed(...)`.
- **Range over functions** (1.23) — define iterators as `iter.Seq[T]` / `iter.Seq2[K,V]` and consume with `for v := range seq { ... }`.
- **`unique.Make`** (1.23) — canonicalize repeated values (string interning).
- **`testing/synctest`** (1.25, stable in 1.26) — synthetic clock for testing concurrent code. Replaces brittle `time.Sleep` in tests.
- **`encoding/json` `omitzero`** (1.24) — emits nothing for zero-valued fields, fixing the `omitempty`-vs-zero ambiguity for time/struct fields.
- **Generic type aliases** (1.24) — `type Set[T comparable] = map[T]struct{}` finally works.
- **`tool` directive in `go.mod`** (1.24) — declare build/test tooling (`go tool add github.com/google/wire/cmd/wire`); run with `go tool wire`. Retire `tools.go` and the blank-import workaround.
- **`new(expr)`** (1.26) — `p := new(int64(300))` returns `*int64` pointing at
  300. Drop the temporary variable.
- **`errors.AsType[T]`** (1.26) — type-safe error inspection without the `var x *T; errors.As(err, &x)` dance.
- **`go fix` modernizers** (1.26) — `go fix ./...` will rewrite legacy patterns (`interface{}` → `any`, `sort.Slice` → `slices.Sort`, etc.) to their modern equivalents. Run it after a Go upgrade. 1.27 adds `atomictypes`, `embedlit`, `slicesbackward` and `unsafefuncs`; drops `fmtappendf`; renames `waitgroup` to `waitgroupgo`.
- **`strings.CutLast` / `bytes.CutLast`** (1.27) — split around the *last* separator. Replaces the `LastIndex` + manual re-slicing dance, and is more precise than a `Contains` check when you mean "the trailing segment": `_, commit, ok := strings.CutLast(version, "-")`.
- **Generic methods** (1.27) — methods may now declare their own type parameters (`func (r *Rand) N[Int intType](n Int) Int`). Two restrictions that bite: interface methods still cannot declare type parameters, and a generic method does **not** satisfy an interface. Keep generic methods on concrete types; keep interfaces monomorphic.
- **`testing/synctest.Sleep`** (1.27) — `time.Sleep` + `synctest.Wait` in one call. Inside a `synctest.Test` bubble the clock is synthetic, so an expiry/TTL test that used to cost a real second now costs nothing. Watch the boundary: a fake-clock sleep lands *exactly* on the deadline, so code that tests expiry with a strict `Before(time.Now())` needs you to step past it.
- **`net/http/httptest.NewTestServer`** (1.27) — a `Server` on an in-memory fake network. Unlike `httptest.NewServer` it works inside a synctest bubble.
- **`encoding/json/v2` + `encoding/json/jsontext`** (1.27) — v1 is now backed by v2, so you get the much faster unmarshal for free with no code change. Import v2 explicitly when you want its stricter defaults (rejects duplicate object names and invalid UTF-8) or the `Options` API.
- **`goroutineleak` profile** (1.27, GA) — `runtime/pprof` and `/debug/pprof/goroutineleak` report goroutines permanently blocked on a channel or mutex. Worth wiring `net/http/pprof` into the admin/metrics mux of any long-running service just for this.
- **`net/url` `URL.Clone` / `Values.Clone`** (1.27) — deep copies; stop hand-rolling them before mutating a request URL.
- **`hash/maphash.Hasher` / `ComparableHasher`** (1.27) — the standard contract for feeding your own types to hash-based containers.
- **`math/big.Int.Divide`** (1.27) — quotient+remainder with an explicit rounding mode (`Trunc`, `Floor`, `Round`, `Ceil`) instead of `Quo`/`Div` coin-flips.
- **`crypto/mldsa`** (1.27) — post-quantum ML-DSA (FIPS 204), wired through `crypto/x509` and TLS 1.3 (`MLDSA44/65/87`, plus `MLKEM1024` key exchange).

## Stop reaching for

- `ioutil` — every helper moved to `io` or `os` in 1.16.
- `github.com/pkg/errors` — `errors.Is/As/Join` + `%w` cover it.
- `github.com/sirupsen/logrus` and similar — `log/slog` covers it.
- Hand-rolled `Min`/`Max`/`Contains` generics — `slices`/`min`/`max`.
- `tools.go` with blank imports — `tool` directive in `go.mod`.

## Upgrading a repo to a new Go release

The order that avoids thrash:

1. Bump `go 1.X` in `go.mod`, then `go mod tidy`. From `go 1.27` on, tidy also merges duplicate `require` blocks down to at most two (direct, indirect).
2. Bump the builder image in `build/package/Dockerfile` (`golang:1.X-bookworm`) to match. CI needs no change if `actions/setup-go` uses `go-version-file: "go.mod"`.
3. `go build ./... && go test ./...`. From 1.27 `go test` runs the `stdversion` vet check by default, so anything referencing stdlib symbols newer than your `go` directive fails here rather than at a user's build.
4. `go fix ./...` to apply the release's new modernizers.
5. **Run `golangci-lint` last, and expect new findings from the bump itself.** Two categories, both real:
   - `exhaustruct` flags struct literals that were exhaustive until the stdlib grew a field. Go 1.27 added `MaxHeaderValueCount` and `DisableClientPriority` to `http.Server`, so every fully-specified `&http.Server{...}` needs both added.
   - `modernize` starts suggesting the new release's rewrites, which can conflict with another linter (see the `embedlit` trap below).
6. Read the release notes for what is new and use it: this skill's list above is only as new as its last edit.

## The `embedlit` and `exhaustruct` trap (Go 1.27)

Go 1.27 lets a struct literal key a promoted field, and `modernize`'s `embedlit` tells you to do it:

```go
// before — modernize: "embedded field type can be removed from struct literal"
claims := Claims{
    RegisteredClaims: jwt.RegisteredClaims{Subject: id, IssuedAt: now},
    Username:         user.Username,
}

// after — what embedlit wants
claims := Claims{Subject: id, IssuedAt: now, Username: user.Username}
```

With golangci-lint 2.15.0 this passes: checked on 2026-11-19, `exhaustruct_v5` accepts a literal that keys promoted fields. Follow `embedlit`.

With an older linter, exhaustruct v5.0.3 **panicked** (`makeslice: cap out of range`) on any such literal. A panicking analyzer aborts the whole run and cannot be silenced with `//nolint`, because suppression is applied after analysis. If you meet that panic, upgrade the linter first; only when you cannot, keep the nested literal and put `//nolint:modernize // embedlit output crashes this exhaustruct; remove after the linter upgrade` above it. Remove such a suppression when you find one and the linter is new enough.

The lesson holds for any linter: when it *crashes* instead of reporting, `//nolint` does nothing. Upgrade it, change the code, or disable it globally.

## A renamed linter leaves the old one running

golangci-lint v2.13.0 deprecated `exhaustruct` and added `exhaustruct_v5`. The same happened to `wsl` (`wsl_v5`) and `gomodguard` (`gomodguard_v2`). With `default: all` **both run**, so every literal is reported twice, and every existing `//nolint:exhaustruct` silences only the deprecated one. The fix is mechanical:

```yaml
linters:
  disable:
    # deprecated in v2.13.0; exhaustruct_v5 replaces it and the two
    # double-report every literal when both are on.
    - exhaustruct
```

```console
$ grep -rl nolint --include='*.go' . \
    | xargs perl -pi -e 's/\bexhaustruct\b(?!_v5)/exhaustruct_v5/g if /nolint/'
```

Check `golangci-lint help linters` for `[deprecated]` markers after every linter upgrade — a rename silently turns a whole class of suppressions into dead comments.
