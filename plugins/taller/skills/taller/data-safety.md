# Data safety: an app that edits the person's files and runs git

The rules that keep the three Daftar apps from losing text. Commits are named by repository: `mac`, `linux`, `droid`.

## Writing a file

- **Read the file again before every edit, and refuse when the target is not exactly what the view showed.** The view and the index can be stale; never write from what they remember. A tick once checked only the status, not the text (`mac 66a2dff`).
- **Write each edit as a pure function of the file's current text, never as a patch,** and answer every conflict (a stale hash, a rejected push) by reading again and applying the function again.
- **Find an edit's target by the place recorded at index time, then check the content there;** never by text alone or line number alone. A tap ticked the first of two identical "- [ ] follow up" tasks, not the one tapped (`droid 5112f7f`).
- **"Nothing to change" means only "the file already says this";** a missing target is an error. A queued edit whose task was gone returned null, the queue read that as done, and the edit vanished (`droid bac1684`).
- **Send all writes through one gate that first saves and awaits open editors,** so an editor's older buffer never writes over the edit and the edit sees what was just typed (`mac 5ebb38b`).
- **Write through a temporary file and a rename,** so a crash never leaves a cut file.
- **Keep the file's own line endings and encoding when you rewrite lines.** Splitting on lines and joining with `\n` rewrote a whole CRLF note for one tick (`droid 78b4e81`).
- **Write structured parts (front matter, config) by changing only the touched lines, byte for byte;** if the parser cannot print the input back the same, show raw text instead of a form (`mac 29d6499`).
- **For a move between two files, write the destination first,** and remove from the source only if its lines are exactly what was listed: a failure leaves the item in both, never in neither.
- **Write a whole file over only when the app owns it outright,** make the output deterministic (no "generated at" line), and refuse when the input is absent. With the chosen calendars gone, an export wrote nine empty week notes over their meetings (`droid 623234f`).
- **Never let a pasted or dropped file overwrite a file or leave the managed folder,** and resolve symlinks before path checks (`mac 3b0c668`, `mac dc5e5b1`).
- **Parse numbers from ASCII digits only, and check dates instead of letting the calendar normalise them.** Persian digits in a time crashed the app, and 2026-02-30 became 2 March (`mac 9f019be`).

## The editor's text

- **Take a change on disk into an open editor only when nothing is unsaved,** as the smallest edit, and clear undo: its steps name places in the old text (`mac a80600c`).
- **Anchor a whole-file save on the exact text the editor opened, and refuse when the file changed;** offer Reload and Copy My Text, and never trap the person in the editor.
- **Never throw away unsaved text on close:** keep the editor open when a save failed or was refused, and ask Keep Editing or Close Without Saving (`linux f795721`).
- **Keep an unsaved draft, with the text it was opened from, through a crash.**
- **Format when the person leaves the document, never at the autosave,** and write only if the file still equals the formatted input.
- **Put an edit made offline in a durable queue before the first attempt, and drain it before the pull,** or a `reset --hard` wipes a local copy that is still queued.

## Git from a GUI

- **Run git with `GIT_TERMINAL_PROMPT=0`, `ssh -o BatchMode=yes`, `ConnectTimeout`, `ServerAliveInterval` and a hard time limit,** and respect the person's `GIT_SSH_COMMAND` or `core.sshCommand`. A prompt or a dead host otherwise leaves "syncing" on for ever (`mac 626f0e1`).
- **Never commit automatically on a detached HEAD, a branch with no upstream, an open rebase, merge, cherry-pick or revert, or unmerged files;** stop syncing until the person finishes. A sync committed conflict markers on a detached HEAD and every later pull failed (`mac d555f07`, `linux 7ae5b77`).
- **After `git pull --autostash`, check for unmerged files even when git exits 0;** a stash that does not apply leaves markers with no rebase open (`mac a00b888`).
- **Say "On the remote" and "Your change", never "ours" and "theirs":** in a rebase git's "ours" is the upstream. Run `rebase --continue` in a loop with `GIT_EDITOR=true` after `git add -A`; on abort, keep the person's other edits and put them back (`mac 40017bd`).
- **Parse `git status --porcelain` by bytes, whole and untrimmed, and skip a rename's old path.** Trimming cut the first letter of a path, and a byte slice into a Persian name panicked every sync (`mac d555f07`, `linux 7ae5b77`).
- **Name the refusing hook and show its last line when a hook rejects a commit** (`mac 4e36a42`).
- **Keep a failed sync visible** (a mark on the button, the time, git's whole output, a retry), not a toast that goes (`linux 8daf3be`).
- **A read-only clone only fast-forwards and never resets;** report a pull that would overwrite a local change as diverged.
- **Make a restore from history an ordinary write** that the next sync commits.
- **Ask the remote what a credential may do before you offer writing;** a read-only key looks like a working one until the push.
- **Let cancellation pass through every broad catch, and give blocking git and network calls their own cancel.** A cancelled sync stopped nothing and was logged as a failure (`droid a7c221f`).
- **When the server says when a rate limit lifts, schedule the next sync for then** instead of the generic backoff (`droid 9e7aa6a`).
- **Before you diff from a stored commit, check that the object exists;** `resolve` accepts any 40-character hash (`droid 5a5928e`). Make a sync recover from a stop between steps: find files whose index entry is missing or older, and process them (`droid 8d11520`).

## Never on the person's data

- **Never click, tick or type in the person's real data to test an app that syncs:** one tick writes, commits and pushes. Test on a copy without `.git`, with a test config (`testing.md`).
- **Make a tool that can wipe app data refuse to run without an explicit opt-in.**
- **Download a large optional asset only when asked, at a pinned revision, and check each file's SHA-256.**
- **Guard the error logger itself,** so a failed log write never replaces the error it reports (`droid 0c754cd`).
