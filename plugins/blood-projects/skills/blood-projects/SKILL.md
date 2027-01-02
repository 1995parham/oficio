---
name: blood-projects
description: Use when starting a Blood (blood-lang, `.blood` files) program or service, choosing where code goes in a Blood repository, splitting one into packages, writing `package.blood` or `workspace.blood`, fixing a capability, grant or lock refusal, wiring services and layers, or setting up a justfile and CI for Blood. Rules for a cmd / internal/domain / internal/infra workspace in which the compiler keeps I/O out of the domain. Not for the language itself, which `blood guide` and Blood's own skill cover.
---

# Blood projects

**This skill is about the shape of a repository, not about the language.** For syntax and the standard library, use `blood guide`, `blood guide std` and the skill that ships with the compiler (`~/.blood/default/share/skill/SKILL.md`).

Four rules come first:

1. **The layout is `cmd/`, `internal/domain`, `internal/infra`**, as in [golang-standards/project-layout](https://github.com/golang-standards/project-layout), and each part is a package of one workspace.
2. **The domain has `caps: []`.** The compiler then refuses a file, a socket, a clock or a database there, so the boundary is not a matter of review.
3. **The domain declares a `service`, the infrastructure provides a `layer`, and only `main` chooses.** `provide` is the dependency injection; do not build another one.
4. **Read the API of the version you have.** Blood is pre-alpha, and what you remember, or what the `dev` branch says, is often wrong for the installed release.

The layout fixes where code goes inside one repository. Before you start a new repository, ask the user whether it should be one, and where it goes.

The reference is [1995parham/atajo](https://github.com/1995parham/atajo), a URL shortener with an HTTP API, SQLite, configuration and tests. This skill was written with Blood 0.0.30 (2027-01-02). When the installed version is newer, trust the compiler over this page.

## Find the real API

The website and the default branch of `anomalyco/blood` describe the next release. In 0.0.30, for example, `dev` already had a package `http.server` that the release did not.

```bash
blood --version
blood map --sig 'http.Response.*'      # signatures, with the packages you added
blood show --docs http.serve_on_signals
blood pkg search sqlite                # before you write a helper
```

To read a whole example, check out the tag of your version (`git clone --depth 1 --branch v0.0.30 https://github.com/anomalyco/blood`). `bench/everyday/todobackend` is a complete HTTP service with SQLite.

## Layout

```text
<repo>/
├── workspace.blood                  # members, toolchain pin, grants
├── package.lock                     # committed
├── cmd/<binary>/
│   ├── package.blood                # name: "<binary>", entry: "<binary>.main"
│   └── main.blood                   # settings, layers, serve
├── internal/
│   ├── domain/                      # package <binary>.domain, caps: []
│   │   ├── <noun>.blood             # types and their rules
│   │   ├── <verb>.blood             # use cases, and the services they need
│   │   └── domain_tests.blood
│   └── infra/
│       ├── config/                  # <binary>.infra.config: defaults, TOML, environment
│       ├── store/                   # <binary>.infra.store: a layer over sql.Db, migrations
│       └── http/                    # <binary>.infra.http: routes, JSON, status codes
├── configs/config.example.toml
├── api.http                         # one example of each request
├── justfile
├── LICENSE
└── .github/workflows/test.yaml
```

- **The package name, the namespace and the path agree**: `internal/infra/store` is the package `atajo.infra.store` with `namespace atajo.infra.store`.
- **`internal/` is enforced**: a package outside the repository cannot depend on one inside it.
- **`infra` depends on `domain`, never the other way.** One `infra` package uses another only in its tests.
- **Tests sit beside the code** as `*_tests.blood`.
- **A tool with one job does not need this.** Keep one `package.blood` and a few files until there is I/O to hide from some logic.

## Manifests

The workspace pins the compiler and holds every grant:

```blood
Workspace {
    members: ["cmd/*", "internal/domain", "internal/infra/*"]
    toolchain: "0.0.30"
    grants: [
        Grant { via: ["sql.sqlite", "bsqlite"], source: .Blood, caps: [.Clock, .Fs, .Random, .Stdio] }
    ]
}
```

A package names the capabilities it has and passes on no more than that:

```blood
Package {
    name: "atajo.infra.store"
    caps: [.Clock]
    test_caps: [.Clock, .Fs, .Random, .Stdio]
    deps: [
        Dep { name: "atajo.domain" }
        Dep { name: "sql", source: .Blood, caps: [.Clock] }
    ]
    test_deps: [
        Dep { name: "sql.sqlite", source: .Blood, caps: [.Clock, .Fs, .Random, .Stdio] }
    ]
}
```

`blood pkg add <name> --dry-run` prints the exact `Dep` and `Grant` lines. Paste them, then run `blood pkg lock`. What the refusals mean:

| Refusal | Cause |
| --- | --- |
| `own caps/test_caps ceiling does not include …` | A dependency gets more than the package has. A test dependency needs `test_caps` |
| `requires capabilities …, not granted in Dep` | The edge to a workspace member needs `caps` too, not only the edge to a fetched package |
| `needs blood pkg lock` | The manifest changed after the lock |
| `cannot provide …: package does not declare capability` | I/O in the wrong package. In the domain, move the code; do not add the capability |

Read a capability as a question for review: a package that asks for `.Net` and only parses text is wrong.

## Services and layers

The domain says what it needs, with its own error type, so that no SQL error reaches it:

```blood
pub enum StoreError { Taken, Broken { why: str } }

pub service LinkStore {
    fn insert(code: str, url: str) -> Link fails { StoreError }
    fn find(code: str) -> Option<Link> fails { StoreError }
}

pub fn shorten(raw_url: str, alias: Option<str>) -> Link
    needs { LinkStore, std.sys.Random }
    fails { ShortenError }
```

A function may say `needs { std.sys.Random }` in a package with `caps: []`: the caller provides it. What the package cannot do is provide the real one itself.

`main` is the only place with `std.sys.Host`, and it lists every layer:

```blood
provide { std.sys.Host } {
    let settings = …
    provide {
        std.Log.Null,
        log.Stderr(log.Stderr.Config {}),
        sql.sqlite.Open(settings.database, .{}),
        atajo.infra.store.Sql,
        atajo.infra.http.Api(base_url.clone()),
    } {
        …
    }
}
```

- `log.Stderr` wraps another `std.Log`, so it needs the base `std.Log.Null` before it.
- Log through `std.Log` in `infra`. Tests then provide `std.Log.Null`.
- Serve with `http.serve_on_signals`, so that Ctrl-C and SIGTERM finish the open requests.
- A trap (an index out of bounds, an overflow) ends the whole server, not one request. For data from a request, use the calls that fail: `get_view`, `parse_u64`, `decode_bytes`.

## Errors

- `try f()` gives a `Result` only when `f` has one error type. With more, use `catch` with an arm for each.
- A catch-all arm `e => …` can print `e` only when there is one error type. Turn errors into one domain type at the edge of each package, and this stays easy.
- In a loop that tries again, `return f() catch { E.Taken => continue, … }` avoids returning a view of a local.
- An uncaught failure in `main` prints only its type, such as `blood failure: config.Error`. Catch the errors a user can cause, print the details and return an exit code.

## Configuration

Use the `config` package: a struct with `@derive(config.Config)` and defaults, then `Loader.new().with_toml_file(file, optional).with_env_prefixed("APP_", ["HTTP_PORT"]).decode<Settings>()`. Each field has a `key` for the file (`http.port`) and an `env` for the variable (`HTTP_PORT`, read as `APP_HTTP_PORT`). A missing file is an error only when the user named it.

## Tests

| Level | Layers |
| --- | --- |
| Domain | `std.sys.Random.Fixed` and small layers written in the test file, such as a store in which everything is taken |
| Store | `std.sys.Clock.Fixed`, `std.sys.Random.Fixed`, `sql.sqlite.Memory` |
| HTTP | The same and the API layer, with `http.call(.Get, "/path")`: no socket |
| Configuration | `std.sys.MemFs`, `std.sys.Env.Test` |

`Random.Fixed` gives the same bytes on every call, which makes a collision easy to test.

These tests do not start the program. Build it once, run it, and send real requests, a `HEAD` and a wrong configuration file among them, before you say it works.

## Tooling

- **`justfile`** with `build`, `run`, `check`, `lint`, `test` and `lock`, and a `default` recipe that lists them.
- **CI** runs `check`, `lint`, `test` and `build`. Install the compiler with `anomalyco/blood/.github/actions/setup-blood@v<version>`, which reads the pin in `workspace.blood`.
- **`.gitignore`** has the binary with a leading slash (`/<binary>`), or it also hides `cmd/<binary>`.
- **An upgrade** is a change of its own: set `toolchain`, run `blood pkg update`, then `blood rewrite --to <version>` to preview the migration, and `--apply` to write it.

## Containers and load

- **`http.listen` binds the loopback address only**, which a container cannot publish. Make the address a setting that defaults to `127.0.0.1`, read it with `std.sys.Ipv4Addr.parse`, pass `addr.bits()` to `http.listen_on`, and let the image set `0.0.0.0`.
- **Build in `debian:trixie-slim` with `clang`, run on `gcr.io/distroless/base-debian13:nonroot`.** The program needs glibc and nothing else. Read the version from `toolchain` in `workspace.blood`, so the Dockerfile does not repeat it, and install before you copy the sources, so the layer is cached.
- **A server from `http.serve_on_signals` has one thread.** Give it one core in a load test and the load generator the others, and expect more connections to add waiting, not requests.
- **Check the data after the load**, not only the speed: stop the server and compare what the database holds with the answers that were given.

## Before you say it is done

```bash
blood check --all-errors
blood lint          # zero findings
blood test
blood build <binary>.main -o <binary>
```

Then look at the manifests: does the domain still have `caps: []`, and did any package get a capability only to silence a refusal?

## Not for production

Blood has no compatibility before 1.0, its ownership checker has known gaps, and its own TLS and cryptography are not audited. Say so in the README of a project, and do not put one on the internet without a reverse proxy that ends TLS and asks who is there.
