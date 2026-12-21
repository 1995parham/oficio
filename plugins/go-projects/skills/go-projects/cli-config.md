# The CLI and its configuration

Read this before adding a command or a flag, or wiring configuration. New repositories use urfave/cli v3 and koanf v2.

## urfave/cli v3

v3 is a breaking rewrite of v2. Notable shifts:

- `cli.NewApp()` is gone. Use `&cli.Command{...}` as the root.
- `*cli.Context` is gone. Action signature is `func(ctx context.Context, cmd *cli.Command) error`.
- `Subcommands` field renamed to `Commands`.
- Hooks: `BeforeFunc = func(context.Context, *cli.Command) (context.Context, error)`.

Read flag values via methods on the `*cli.Command` passed to the action: `cmd.String("flag")`, `cmd.Int("flag")`, `cmd.Duration("flag")`, `cmd.Bool("flag")`. Check whether a flag was explicitly set with `cmd.IsSet("flag")` — this is the hook that lets config defaults coexist with per-invocation overrides.

Wire env-var fallback declaratively:

```go
&cli.StringFlag{
    Name:    "config",
    Aliases: []string{"c"},
    Usage:   "path to a config file",
    Sources: cli.EnvVars("APP_CONFIG"),
}
```

Mark required at declaration time (avoid runtime checks):

```go
&cli.StringFlag{Name: "context", Required: true, ...}
```

Subcommand group pattern — one factory function per group, leaf commands as unexported helpers in the same package:

```go
// internal/cmd/<group>/<group>.go
func Command() *cli.Command {
    return &cli.Command{
        Name:  "<group>",
        Usage: "...",
        Commands: []*cli.Command{
            scanCommand(),
            applyCommand(),
        },
    }
}
```

`int` flag caveat: `cmd.Int(...)` returns plain `int`, not `int64`. Cast at the boundary if the consuming struct uses `int64`.

## cobra, in a repository that already uses it

koochooloo uses cobra with a `<group>.Register(root)` pattern instead of a `Command()` factory. Follow it there; do not start a new repository on cobra.

```go
// internal/cmd/server/main.go
func Register(root *cobra.Command) {
    root.AddCommand(&cobra.Command{ ... })
}
```

## koanf v2

The provider/parser split is the *whole* design. The core module knows nothing about YAML/TOML/env vars/files — you compose it. That means `go mod tidy` only pulls what you actually use.

Layered load order: **defaults (via `structs.Provider`) → file → env → flags**. Last `Load`/`Merge` wins.

```go
k := koanf.New(".")

// hardcoded defaults
if err := k.Load(structs.Provider(Default(), "koanf"), nil); err != nil {
    return nil, fmt.Errorf("loading defaults: %w", err)
}

// file overrides
if err := k.Load(file.Provider(path), toml.Parser()); err != nil {
    return nil, fmt.Errorf("loading %s: %w", path, err)
}

// env overrides; the any in TransformFunc is koanf's own signature
if err := k.Load(env.Provider(".", env.Opt{
    Prefix: "APP_",
    TransformFunc: func(key, val string) (string, any) {
        return strings.ReplaceAll(
            strings.ToLower(strings.TrimPrefix(key, "APP_")), "__", "."), val
    },
}), nil); err != nil {
    return nil, fmt.Errorf("loading environment: %w", err)
}

var cfg Config
if err := k.Unmarshal("", &cfg); err != nil {
    return nil, fmt.Errorf("unmarshalling config: %w", err)
}
```

The koochooloo pattern uses `__` (double underscore) as the env-var nesting separator so single underscores can appear in field names. Use it if your config has snake_case keys.

### Pitfalls with koanf

1. **Sub-module versioning.** `github.com/knadh/koanf/providers/env/v2` is a separate Go module from `github.com/knadh/koanf/v2`. `go mod tidy` won't discover it on its own — `go get github.com/knadh/koanf/providers/env/v2@v2.0.0` explicitly. Same applies to any provider that has a `/v2` suffix; the non-`/v2` providers (`file`, `parsers/yaml`, `parsers/toml/v2`) live where their published path says and are picked up automatically.
2. **`@latest` lies for sub-modules.** Asking for `@latest` on the parent module won't resolve the `/v2`-suffixed sub-modules — Go's module proxy treats them as different modules. Pin a version.
3. **Don't fight the provider for flag merging.** koanf has `posflag`/`basicflag` providers, but they assume `pflag`/stdlib `flag`. With urfave/cli v3 it's cleaner to load defaults+file+env into koanf, then in the Action apply CLI overrides by reading `cmd.IsSet("name")` and `cmd.String("name")` etc. directly into the same struct.

Config struct: lean on `koanf:` tags. koochooloo also adds `json:` for the "loaded configuration" debug print:

```go
type Config struct {
    Defaults Defaults                  `json:"defaults" koanf:"defaults"`
    Contexts map[string]ContextOptions `json:"contexts" koanf:"contexts"`
}
```

Hardcoded defaults belong in a `Default()` function fed via `structs.Provider`, not on the struct literal at Unmarshal time — that way `--print-config` shows exactly the same shape no matter where a value came from.

## The version stamp

```go
import "github.com/carlmjohnson/versioninfo"

root := &cli.Command{
    Name:    "<binary>",
    Version: versioninfo.Short(), // urfave/cli v3 Version field
}
// or for cobra:
// root := &cobra.Command{Use: "<binary>", Version: versioninfo.Short()}
```

`versioninfo.Short()` reads the VCS info Go embeds at build time — no `-ldflags` needed. Dirty workspaces are flagged automatically.
