# Secrets in programs: `op run`, `op inject` and `.env` files

Commit the references, never the values. A reference (`op://vault/item/field`) is not secret, but it names your vaults and items, so think before you put one in a public repository.

## `op run`: environment variables for one process

```bash
# .env, safe to commit in a private repository
DB_PASSWORD="op://Work/db/password"
```

```bash
op run --env-file .env -- ./server
```

- **The shell expands `$VAR` before `op run` starts**, so `op run -- echo "$DB_PASSWORD"` prints the reference. Use `op run -- sh -c 'echo "$DB_PASSWORD"'`.
- **Masking is a help, not a guard.** `op run` replaces a secret in the output with `<concealed by 1Password>`, but a changed form (a length, base64, one character per line) passes. Do not turn it off with `--no-masking` in an agent's session.
- An env file wins over a variable of the shell, and the last of several env files wins.
- Other processes of the same user can read the environment of a process. Prefer stdin or a file descriptor when the program takes one.

## `op inject`: a config file from a template

```yaml
# config.yml.tpl
database:
  password: "{{ op://Work/db/password }}"
```

```bash
op inject --strict -i config.yml.tpl -o config.yml
```

- **The value goes in exactly as it is**, so a quote or a line break in a password can change the file. `--strict` (2.43.0 and later) stops instead.
- The result is a file with a secret in it: keep the mode 0600, add it to `.gitignore`, and delete it after use. Prefer `op run` when the program reads its environment.

## In a script

```bash
TOKEN="${TOKEN:-$(op read "op://Work/api/credential")}"
```

A variable that is already set wins, so the same script runs in CI without `op`. Send a token to `curl` through a config on stdin, because a header in the arguments is visible in the process list:

```bash
printf 'header = "Authorization: Bearer %s"\n' "$TOKEN" | curl --config - https://api.example.com/me
```
