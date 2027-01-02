---
name: 1password
description: Use when a secret must be stored in, read from, updated in or shared through 1Password, when an `op` command is written or fails, when an SSH key, an API token, a server login or a recovery file is saved, when a script, a `.env` or a config file needs a secret, or when the 1Password SSH agent offers the wrong key. Also use to review, audit, clean up or organise 1Password items, and to find duplicates, weak or reused passwords. Teaches the `op` CLI - the right category for each thing, secrets that never reach a command line, a transcript or a file, importing an existing SSH key (which `op` silently fails to do), secret references, `op run` and `op inject`, a read-only audit script, and a check of every write.
---

# 1Password

Tested with `op` 2.44.0 on macOS in January 2027. Run `op <command> --help` when a flag here does not work: the CLI changes often.

Read the page that fits, before you start:

- `${CLAUDE_SKILL_DIR}/review.md`: to review, clean up or reorganise items, or to change more than two or three of them. It starts with `${CLAUDE_SKILL_DIR}/scripts/audit.py`, which reads the items and prints findings without any secret.
- `${CLAUDE_SKILL_DIR}/ssh.md`: to save, make or read an SSH key, or when the SSH agent offers the wrong one. `op` cannot import an existing key: it exits 0 and drops it.
- `${CLAUDE_SKILL_DIR}/references.md`: to give a secret to a program, a script, a `.env` or a config file.

## Rules

1. **A secret is never in an argument.** `op item edit X password=...` puts it in the process list and the shell history. Pipe JSON into `op` instead ([Write](#write-a-secret)).
2. **A secret is never in your output, and never in the chat.** Everything you print is in the transcript. Do not ask the user to paste a secret. Compare two secrets inside the command and print only `equal` or `different`: a printed hash of a short password can be guessed. The fingerprint of an SSH key is public and may be shown.
3. **`--format json` shows every secret, also without `--reveal`.** Only the human-readable output hides them. This is true for `op item get`, and for what `op item create` and `op item edit` print. Filter with `jq` or send the output to `/dev/null`. Notes and text fields can hold a secret too, so print labels, not values:

   ```bash
   op item get "$id" --vault Work --format json |
     jq '[.fields[]? | {id, label, type, section: .section.label, filled: ((.value // "") != "")}]'
   ```

4. **Look before you write.** List the vault first: the item may exist already, and `op` happily makes a second one with the same title. `op item list --format json` can hold a secret: `additional_information` is the username of a login, but the first line of a secure note, which may be a recovery code. So pick what you print: `jq -r '.[] | [.id, .title, .category] | @tsv'`.
5. **Read back what you wrote.** `op` can exit 0 and drop a field. A write is done when the value came back equal.
6. **Use the item ID** in a script, and after the first lookup. Titles repeat, change, and may hold characters that a secret reference does not accept. An ID changes only when the item moves to another vault.
7. **Never send full JSON to a Login that may have a passkey.** The JSON does not show that a passkey exists, and the edit removes it without a word. Only the user can see it, in the app. To repair it, the user restores an earlier version of the item there.
8. **Ask the user before you archive or change an item you did not create.** Archive with `op item delete --archive`. Without the flag the item is deleted, and can be restored for 30 days only.

## Choose the category

Use the real category: it decides the icon, the fields, autofill, and if the SSH agent can use the item. It cannot be changed later.

| You have | Category | Note |
| --- | --- | --- |
| A website or app login | `Login` | with `--url`, so autofill works |
| An SSH private key | `SSH Key` | never a secure note. See `ssh.md` |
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
op read "op://Work/$id/password" | ssh host 'sudo -k -S -p "" whoami'
```

These print the secret, so run one only with a pipe or a variable behind it, as in the last line. `op read` adds a newline; `-n` leaves it out, which matters for a hash or a token. A reference takes letters, digits, `-`, `_`, `.` and spaces. For a name with another character, use the ID of the item or the field.

`op read --out-file "$dir/cert.pem" "op://Work/$id/cert.pem"` saves an attachment with mode 0600. Make the folder with `dir=$(mktemp -d)` and remove it after use: a secret in the current folder is easily committed.

## Write a secret

Build the JSON in the program that holds the secret, stop when it is empty, and pipe it in. Without the check, a source that fails (no connection, no such file) saves an empty secret and everything exits 0:

```bash
set -o pipefail
item=$(ssh host 'cat /etc/app/token' | jq -Rse 'rtrimstr("\n") |
    if length == 0 then error("empty secret") else
    {title: "app - deploy token", category: "API_CREDENTIAL",
     fields: [{id: "credential", type: "CONCEALED", label: "credential", value: .}]} end') &&
  id=$(printf '%s' "$item" | op item create --vault Work --tags app --format json - \
    'expires[date]=2027-06-30' 'notesPlain=Used by app on host. Issued at example.com, scope: read.' | jq -r .id)
unset item
```

**A token that is only on a web page** does not go through the chat. The user copies it, and you take it from the clipboard: `pbpaste | jq -Rse '...'` in place of `ssh`. Clear the clipboard after it (`pbcopy </dev/null`). Or the user puts it into the item in the app.

Then compare it with the source, without printing it:

```bash
a=$(ssh host 'cat /etc/app/token'); b=$(op read "op://Work/$id/credential")
if [ -n "$a" ] && [ "$a" = "$b" ]; then echo equal; else echo different; fi; unset a b
```

**To change one secret**, send the whole item back with one value replaced (not for a Login, see rule 7). The new value reaches `jq` through its environment. The ID of the field is `password` in many categories, `credential` in an API Credential and random in a custom field, so stop when it does not match exactly one field:

```bash
NEW=$(generate-it) && [ -n "$NEW" ] &&
  item=$(op item get "$id" --vault Work --format json | NEW="$NEW" jq -e --arg f credential '
    if ([.fields[]? | select(.id == $f)] | length) != 1 then error("no such field") else
    (.fields[] | select(.id == $f)).value = env.NEW end') &&
  printf '%s' "$item" | op item edit "$id" --vault Work >/dev/null
unset NEW item
```

**Assignments are for what is not secret**, and they leave the other fields alone:

```bash
op item edit "$id" --vault Work --tags server,work \
  'Server.IPv4[text]=192.0.2.10' 'keys\.age[file]=./keys.age' </dev/null >/dev/null
```

- The form is `section.field[type]=value`, always in quotes. Escape `.`, `=` and `\` in a name with a backslash, never in the value.
- **A new field without a type becomes a password field.** Write `[text]` for the rest.
- `--tags` replaces all tags, so send the old ones too. `'field[delete]'` removes a custom field, and `'username='` empties a built-in one.
- **`op` reads a piped stdin as JSON.** `invalid JSON provided` means that something else was on stdin, and in a `while read` loop `op` eats the rest of the list. `</dev/null` prevents both. `[file]=/dev/stdin` fails for the same reason: to save a file without writing it to the disk, use `op document create - --title T --file-name F`.
- A `409` conflict writes nothing: the item changed at the same time in the app. Ask the user to close it there, read it again, and try once more.
- After a timeout, list the vault before you repeat a create, or there are two.

Fill in the item so that the next reader needs nothing else: what it opens, where it is used, who issued it, and when it ends.

## Share

`op item share "$id" --vault Work --emails ana@example.com --expires-in 1d --view-once` prints a link to a copy of the item. Ask the user first. Without these flags the link lasts 7 days and anyone who has it can open it, so treat the link as a secret. Attachments and documents cannot be shared this way.

## Before you say it is done

- The value came back equal.
- No copy is left in a temporary file, in the shell history or in the transcript. A secret that was shown is leaked: tell the user, and rotate it.
- The item has the right category, vault and tags, and there is one of it.
- The old place of the secret is named to the user. A copy in 1Password does not make the file on a server safer.
