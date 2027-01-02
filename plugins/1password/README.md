# 1password

Teaches Claude Code to work with 1Password through the `op` command line, without putting a secret in a command line, a transcript or a file.

It covers the right category for each thing, reading and writing items, secret references with `op run` and `op inject`, the SSH agent, and a check after every write. It also covers what the documentation does not say loudly: `--format json` prints secrets without `--reveal`, and `op item create` accepts an SSH key and then drops it.

Skills: `1password`. The plugin is part of the [oficio](../../README.md) marketplace. Install it with:

```bash
claude plugin marketplace add 1995parham/oficio
claude plugin install 1password@oficio
```

This is not an official plugin of 1Password.
