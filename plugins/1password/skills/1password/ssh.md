# SSH keys in 1Password

**To make a new key**, let 1Password make it. The key is Ed25519, and the private key is never in a file. `op` refuses every later edit of an SSH Key item, also of its title, so the title, tags and notes must be right now:

```bash
op item create --category ssh --title "host - deploy key" --tags server --vault Work --format json \
  'notesPlain=Opens host as the user deploy.' </dev/null | jq -r .id
```

**`op` cannot import an existing key.** `op item create` with an `SSH_KEY` template exits 0, prints an ID, and saves an item without the key. Every form fails in the same way: OpenSSH, PKCS#8, and the full JSON of a working item. So the user imports it in the desktop app, which takes a minute:

1. **New Item > SSH Key > Add Private Key**, then paste the key or choose **Import a Key File**. An encrypted key asks for its passphrase once.
2. Give it a title, tags and notes, and save it in the right vault. Give the user these texts, because only the app can change them later (`SSH Key item editing in the CLI is not yet supported`).

Then check it. Compare `op read "op://Work/$id/fingerprint"` with `ssh-keygen -lf` on the public key where it is used. Remove the old copy of the key only after that.

The SDKs can import a key by their documentation (not tested here). They need a setting that lets any local program ask for the whole account, so for a single key the app is the better way.

1Password takes Ed25519 and RSA (2048, 3072, 4096 bits). It does not take ECDSA, DSA or hardware-backed keys (`sk-*`): those last cannot leave their device, so save only the public key, as a note.

**To read one**: `op read "op://Work/$id/private key?ssh-format=openssh"`, and `public key` or `fingerprint` for the rest. Without `ssh-format` the private key comes as PKCS#8.

## The SSH agent

It offers the keys of the default vault (Personal, Private or Employee) until `~/.config/1Password/ssh/agent.toml` exists; then it offers only what the file names, in that order:

```toml
[[ssh-keys]]
vault = "Work"
item = "host - deploy key"
```

Most servers stop after six keys (`Too many authentication failures`). Name the keys in this file, and in `~/.ssh/config` point `IdentityFile` at the saved public key with `IdentitiesOnly yes`. An error in the file stops the agent, and a renamed or moved item is no longer found by its old name.
