---
name: 1password
description: Use when a secret must be stored in, read from, updated in or shared through 1Password, when an `op` command is written or fails, when an SSH key, an API token, a server login or a recovery file is saved, when a script, a `.env` or a config file needs a secret, or when the 1Password SSH agent offers the wrong key. Teaches the `op` CLI - the right category for each thing, secrets that never reach a command line, a transcript or a file, importing an existing SSH key (which `op` silently fails to do), secret references, `op run` and `op inject`, and a check of every write.
---

# 1Password

Tested with `op` 2.44.0 on macOS in January 2027. Run `op <command> --help` when a flag here does not work: the CLI changes often.

## Rules

1. **A secret is never in an argument.** `op item edit X password=...` puts it in the process list and the shell history. Pipe JSON into `op` instead ([Write](#write-a-secret)).
2. **A secret is never in your output.** Everything you print is in the transcript. Compare secrets by hash or by fingerprint, and print labels and lengths, not values.
3. **`--format json` shows every secret, also without `--reveal`.** Only the human-readable output hides them. This is true for `op item get`, and for what `op item create` and `op item edit` print. Filter with `jq` or send the output to `/dev/null`:

   ```bash
   op item get "$id" --vault Work --format json |
     jq '[.fields[] | {label, type, section: .section.label, filled: ((.value // "") != "")}]'
   ```

4. **Look before you write.** List the vault first: the item may exist already, and `op` happily makes a second one with the same title.
5. **Read back what you wrote.** `op` can exit 0 and drop a field. A write is done when the value came back equal.
6. **Use the item ID** in a script, and after the first lookup. Titles repeat, change, and may hold characters that a secret reference does not accept.
7. **Ask the user before you delete an item you did not create.** `op item delete --archive` keeps it in the archive.

## Choose the category

Use the real category: it decides the icon, the fields, autofill, and if the SSH agent can use the item.

| You have | Category | Note |
| --- | --- | --- |
| A website or app login | `Login` | with `--url`, so autofill works |
| An SSH private key | `SSH Key` | never a secure note. See [SSH keys](#ssh-keys) |
| A token or an API key | `API Credential` | put the expiry date and the scopes in it |
| A host and its password | `Server` | address, login, host key fingerprints |
| A database login | `Database` | |
| A passphrase alone | `Password` | |
| A file (a kubeconfig, an encrypted key) | `Document`, or an attachment on the item it belongs to | |

`op item template list` prints all of them, and `op item template get "<category>"` the fields of one.

## Unlock

With the desktop app, `op` asks for Touch ID or the password. The approval lasts 10 minutes after the last use and at most 12 hours, and it belongs to one terminal session, so an agent whose commands each start a new shell may be asked again. `authorization timeout` means that nobody answered for a minute:

- Say what you are about to do before the prompt appears, and ask the user to unlock the app.
- Put the `op` calls of one step into one command, and start it with a cheap one (`op vault get <vault> >/dev/null || exit 1`).
- After two timeouts stop, and tell the user what is ready. Do not loop.

A server or CI has no app: use a service account (`OP_SERVICE_ACCOUNT_TOKEN`) that can read only the vaults it needs.

## Read a secret

```bash
op read "op://Work/$id/password"                          # by item ID
op read "op://Work/db/Admin/port"                         # with a section
op read "op://Work/site/one-time password?attribute=otp"  # the current code
op read --out-file ./cert.pem "op://Work/$id/cert.pem"    # an attachment, mode 0600
```

Pipe the value straight to the program that needs it:

```bash
op read "op://Work/$id/password" | ssh host 'sudo -k -S -p "" whoami'
```

`op read` adds a newline; `-n` leaves it out, which matters for a hash or a token. A reference takes letters, digits, `-`, `_`, `.` and spaces. For a name with another character, use the ID of the item or the field. `references.md` has `op run`, `op inject` and `.env` files.

## Write a secret

Build the JSON in the program that holds the secret, and pipe it in:

```bash
ssh host 'cat /etc/app/token' |
  jq -Rs '{title: "app token", category: "API_CREDENTIAL",
           fields: [{id: "credential", type: "CONCEALED", label: "credential", value: rtrimstr("\n")}]}' |
  op item create --vault Work --format json - | jq -r .id
```

To change one secret, send the whole item back with one value replaced. `$NEW` comes from the environment of `jq`, not from an argument:

```bash
op item get "$id" --vault Work --format json |
  NEW="$(generate-it)" jq '(.fields[] | select(.id == "password")).value = env.NEW' |
  op item edit "$id" --vault Work >/dev/null
```

Do not edit an item with a passkey this way: the JSON does not carry the passkey, and the edit removes it.

Assignments are fine for what is not secret, and they leave the other fields alone:

```bash
op item edit "$id" --vault Work --tags server,work \
  'Server.IPv4[text]=192.0.2.10' 'keys\.age[file]=./keys.age' >/dev/null
```

- The form is `section.field[type]=value`. Escape `.`, `=` and `\` in a name with a backslash, never in the value.
- **A new field without a type becomes a password field.** Write `[text]` for the rest.
- `--tags` replaces all tags. `'field[delete]='` removes a custom field.
- `op` reads JSON from a piped stdin, so `[file]=/dev/stdin` fails. To save a file without writing it to the disk, use `op document create - --title T --file-name F`.

Fill in the item so that the next reader needs nothing else: what it opens, where it is used, who issued it, and when it ends.

## SSH keys

**To make a new key**, let 1Password make it: `op item create --category ssh --title "..." --vault Work >/dev/null`. It is Ed25519, and the private key is never in a file.

**`op` cannot import an existing key.** `op item create` with an `SSH_KEY` template exits 0, prints an ID, and saves an item without the key. Every form fails in the same way: OpenSSH, PKCS#8, and the full JSON of a working item. So the user imports it in the desktop app, which takes a minute:

1. **New Item > SSH Key > Add Private Key**, then paste the key or choose **Import a Key File**. An encrypted key asks for its passphrase once.
2. Give it a title, tags and notes, and save it in the right vault. Give the user these texts, because `op` refuses every later edit of an SSH Key item, also of the title (`SSH Key item editing in the CLI is not yet supported`).

Then check it. Compare `op read "op://Work/$id/fingerprint"` with `ssh-keygen -lf` on the public key where it is used.

The SDKs can import a key by their documentation (not tested here). They need a service account, or **Settings > Developer > Integrate with other apps** in the app. That setting lets any local program ask for access to the whole account, so for a single key the app is the better way, and only the user turns the setting on.

1Password takes Ed25519 and RSA (2048, 3072, 4096 bits). It does not take ECDSA, DSA or hardware-backed keys (`sk-*`): those cannot leave their device, so save only the public key, as a note.

**To read one**: `op read "op://Work/$id/private key?ssh-format=openssh"`, and `public key` or `fingerprint` for the rest. Without `ssh-format` the private key comes as PKCS#8.

**The SSH agent** offers the keys of the default vault (Personal, Private or Employee) until `~/.config/1Password/ssh/agent.toml` exists; then it offers only what the file names, in that order:

```toml
[[ssh-keys]]
vault = "Work"
item = "host SSH key"
```

Most servers stop after six keys (`Too many authentication failures`). Name the keys in this file, and in `~/.ssh/config` point `IdentityFile` at the saved public key with `IdentitiesOnly yes`. An error in the file stops the agent.

## Before you say it is done

- The value came back equal, by hash or fingerprint.
- No copy is left in a temporary file, in the shell history or in the transcript. A secret that was shown is leaked: tell the user, and rotate it.
- The item has the right category, vault and tags, and there is one of it.
- The old place of the secret is named to the user. A copy in 1Password does not make the file on a server safer.
