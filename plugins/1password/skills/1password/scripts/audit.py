#!/usr/bin/env python3
"""Review the items of a 1Password account and report what to improve.

Read-only. The script can start three `op` commands and no other: `op vault list`, `op item list` and `op item get -`.

Secrets stay in memory. The report holds item IDs, vaults, titles, categories, field labels, check IDs and group
numbers. It never prints a field value, its length or its hash, and an `op` message is never repeated, because it may
quote an item.

Titles, labels and vault names are printed, and people write secrets there too. Such a name is printed as redacted when
it looks like a secret, when it names one (`password: ...`), or when it holds a secret that the script has read: any
secret of its own item, and a secret of another item that has 4 characters or more and is not very common. Two limits: a name that
looks like ordinary words is shown when the fields of its item were not read, and a name that holds only a part of a
secret is shown unless the whole name is that part and has 8 characters or more.

Exit codes:
  0  everything in scope was checked (findings do not change the code)
  2  wrong arguments, or a vault that does not exist
  3  nothing was checked: `op` is missing, locked, rate-limited or failed
  4  the report is incomplete: it lists what was not checked
  5  a bug in this script (only the type of the error and the line are printed)
  130  interrupted
  141  the reader of the output closed it, as `head` does
"""

from __future__ import annotations

import argparse
import datetime as dt
import ipaddress
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlsplit

SEVERITIES = ("high", "medium", "low")
REDACTED = "[redacted: looks like a secret]"


# --- the checks -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Check:
    """One check. `details` is true when it needs the whole item, and so its secrets."""

    id: str
    severity: str
    fixer: str
    details: bool
    text: str


CHECKS = {
    check.id: check
    for check in (
        Check(
            "secret-in-metadata",
            "high",
            "session",
            False,
            "The title, a tag or a website holds what looks like a secret. `op item list` and the app show these openly.",
        ),
        Check(
            "secret-in-text",
            "high",
            "session",
            True,
            "A note or a text field holds a token, a one-time password seed or an address with a password. Move it to a hidden field.",
        ),
        Check(
            "private-key-misplaced",
            "high",
            "user",
            True,
            "A private key is in a note or a field that is not an SSH Key item. An Ed25519 or RSA key for SSH belongs in an SSH Key item, which only the app can import.",
        ),
        Check(
            "ssh-key-empty",
            "high",
            "user",
            True,
            "The SSH Key item has no private key, as after a failed import with `op`. Find the key before its other copy is gone.",
        ),
        Check(
            "api-credential-empty",
            "medium",
            "user",
            True,
            "The API Credential has no secret. Find the token before its other copy is gone, or make a new one at the issuer.",
        ),
        Check(
            "reused-password",
            "high",
            "user",
            True,
            "The items of this group have the same password and are different accounts. Change it at each site, the most important account first.",
        ),
        Check(
            "weak-password",
            "high",
            "user",
            True,
            "The password is shorter than 8 characters, or very common, or repeats the title, username or website of the item. Accept it when it is a PIN.",
        ),
        Check(
            "expired",
            "high",
            "user",
            True,
            "An expiry date has passed. Renew it at the issuer, or archive the item when nothing uses it.",
        ),
        Check(
            "maybe-secret-in-text",
            "medium",
            "session",
            True,
            "A note or a text field may hold a password or a token in the clear. Look at it, and move it to a hidden field when it is one.",
        ),
        Check(
            "short-password",
            "medium",
            "user",
            True,
            "The password has 8 to 11 characters and the item has no one-time password.",
        ),
        Check("expires-soon", "medium", "user", True, "An expiry date comes soon."),
        Check(
            "duplicate-item",
            "medium",
            "session",
            True,
            "The items of this group are the same account with the same secret, at least two of them in one vault. Compare them, keep one and archive the rest.",
        ),
        Check(
            "copy-in-vaults",
            "medium",
            "session",
            True,
            "The items of this group are copies in different vaults. 1Password does not keep copies in step, so ask which vault owns it.",
        ),
        Check(
            "same-login-different-password",
            "medium",
            "user",
            True,
            "The items of this group have the same website and username but not the same password, so one is probably old. Only a sign-in shows which.",
        ),
        Check(
            "http-website",
            "medium",
            "session",
            False,
            "A website starts with http:// and is not on a private network. Use https:// when the site has it.",
        ),
        Check(
            "token-in-login",
            "low",
            "session",
            True,
            "The password is an API token. An API Credential item has room for its expiry date and scopes.",
        ),
        Check(
            "api-no-expiry",
            "low",
            "session",
            True,
            "The API Credential has no expiry date. Write the date, or write in the notes that it does not expire.",
        ),
        Check(
            "key-file-attached",
            "low",
            "user",
            True,
            "An attachment has the name of an SSH private key. Its content was not read.",
        ),
        Check(
            "empty-item",
            "low",
            "user",
            True,
            "Nothing is filled in. `op` does not show a passkey, so open the item in the app before you archive it.",
        ),
        Check(
            "login-no-password",
            "low",
            "user",
            True,
            "No password is visible in this Login. It may use a passkey, which `op` does not show, or another sign-in.",
        ),
        Check(
            "login-no-username",
            "low",
            "session",
            True,
            "The Login has a password and no username.",
        ),
        Check(
            "login-no-website",
            "low",
            "session",
            False,
            "The Login has no website, so autofill cannot offer it. Ask for the address, do not guess it.",
        ),
        Check(
            "no-context",
            "low",
            "session",
            True,
            "There is no note, website or text field that says what this opens or where it is used.",
        ),
        Check(
            "generic-title",
            "low",
            "session",
            False,
            "The title is empty or does not say what the item is for.",
        ),
        Check(
            "repeated-title",
            "low",
            "session",
            False,
            "The items of this group have the same title in one vault, so a reference by title cannot tell them apart.",
        ),
        Check(
            "tag-variant",
            "low",
            "session",
            False,
            "A tag of this item is another spelling of a tag that is used more. Use one spelling.",
        ),
    )
}

NOT_COVERED = (
    "breached passwords and websites, and sites that offer two-factor sign-in: see Watchtower in the app",
    "passkeys: `op` does not show if an item has one",
    "the content of attachments and documents",
    "secrets in notes and text fields that have no known form and no name such as `password:` before them",
    "every shared domain: two customers of a hosting service that the script does not know look like one site",
    "who can open each vault, and active share links",
    "if an account, key or token still works",
)


# --- errors that are safe to print ----------------------------------------------------------------

REASONS = {
    "missing": "the `op` program was not found",
    "locked": "1Password did not authorize the request: unlock the app, approve the prompt (it ends after about a minute) and run again",
    "rate-limited": "1Password refused more requests for now (rate limit): wait, and do not retry in a loop",
    "timeout": "`op` did not finish in time: run one vault at a time, or give a longer --timeout",
    "failed": "`op` failed for another reason",
    "no-json": "`op` printed something that is not the expected JSON",
    "not-returned": "`op` did not return this item",
    "gave-up": "too many reads failed in this vault",
    "shape": "the item has an unexpected form",
    "date": "the expiry date could not be understood",
}
STOP = {"missing", "locked", "rate-limited", "timeout"}


class OpError(Exception):
    """A failed read. It holds a key of REASONS and nothing that `op` printed."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class UsageError(Exception):
    pass


LOCKED = re.compile(
    r"authorization (timeout|prompt|denied|request)|not (currently )?signed in|no accounts? configured"
    r"|session expired|sign ?in to|connect\w* to (the )?(1password )?desktop app|app is locked|user cancel|dismissed",
    re.IGNORECASE,
)
RATE_LIMITED = re.compile(r"\b429\b|too many requests|rate[- ]limit", re.IGNORECASE)


# --- the only place that starts a program ---------------------------------------------------------

READS = {
    "vaults": ("vault", "list"),
    "items": ("item", "list"),
    "details": ("item", "get", "-"),
}


def run_op(
    read: str,
    *,
    vault: str = "",
    archive: bool = False,
    stdin: bytes | None = None,
    timeout: float = 600,
) -> tuple[str, str]:
    """Run one of READS and return its stdout and a reason ("" when it worked).

    A caller picks a name and cannot pass an argument, so nothing here can change an item.
    """
    command = READS[read]
    if vault and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", vault):
        raise OpError("no-json")
    program = shutil.which("op")
    if program is None:
        raise OpError("missing")
    arguments = [program, *command, "--format=json"]
    if vault:
        arguments.append(f"--vault={vault}")
    if archive:
        arguments.append("--include-archive")
    # A variable of the user must not widen the scope or turn on debug output.
    environment = {
        k: v
        for k, v in os.environ.items()
        if k not in {"OP_INCLUDE_ARCHIVE", "OP_DEBUG", "OP_FORMAT"}
    }
    source: dict[str, Any] = (
        {"stdin": subprocess.DEVNULL} if stdin is None else {"input": stdin}
    )
    try:
        done = subprocess.run(
            arguments,
            capture_output=True,
            env=environment,
            timeout=timeout,
            check=False,
            shell=False,
            **source,
        )
    except subprocess.TimeoutExpired:
        # The exception carries the output, so it must not travel further.
        raise OpError("timeout") from None
    except OSError:
        raise OpError("missing") from None
    output = done.stdout.decode("utf-8", "replace")
    if done.returncode == 0:
        return output, ""
    message = done.stderr.decode("utf-8", "replace")
    if RATE_LIMITED.search(message):
        return output, "rate-limited"
    if LOCKED.search(message):
        return output, "locked"
    return output, "failed"


def parse_objects(text: str) -> tuple[list[dict[str, Any]], bool]:
    """Read JSON objects that follow each other, or a list of them. False when the text ends in the middle."""
    decoder = json.JSONDecoder()
    objects: list[dict[str, Any]] = []
    position = 0
    while True:
        while position < len(text) and text[position].isspace():
            position += 1
        if position >= len(text):
            return objects, True
        try:
            value, position = decoder.raw_decode(text, position)
        except (ValueError, RecursionError):
            return objects, False
        values = value if isinstance(value, list) else [value]
        objects.extend(entry for entry in values if isinstance(entry, dict))


def read_list(read: str, **options: Any) -> list[dict[str, Any]]:
    output, reason = run_op(read, **options)
    if reason:
        raise OpError(reason)
    objects, complete = parse_objects(output)
    # An empty list is `[]`. No output at all means that something went wrong.
    if not complete or not output.strip():
        raise OpError("no-json")
    return objects


# --- the items ------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Vault:
    id: str
    name: str


@dataclass(repr=False)
class Field:
    id: str
    label: str
    type: str
    purpose: str
    value: str
    section: str

    @property
    def hidden(self) -> bool:
        return self.type in {"CONCEALED", "OTP", "SSHKEY"}

    @property
    def is_password(self) -> bool:
        return self.purpose == "PASSWORD" or (
            self.hidden and re.search(r"(^|_)password$", self.id) is not None
        )

    @property
    def holds_password(self) -> bool:
        """Also a hidden field that the user added, such as "admin password"."""
        return self.is_password or (
            self.type == "CONCEALED" and self.label.casefold().endswith("password")
        )

    @property
    def is_username(self) -> bool:
        return self.purpose == "USERNAME" or self.id == "username"

    @property
    def is_note(self) -> bool:
        return self.purpose == "NOTES" or self.id == "notesPlain"


@dataclass(repr=False)
class Item:
    id: str
    vault: Vault
    title: str
    category: str
    tags: list[str]
    websites: list[str]
    fields: list[Field] | None = None
    files: list[str] = field(default_factory=list)
    updated_at: str = ""
    archived: bool = False

    def first(self, test: Callable[[Field], bool]) -> str:
        return next((f.value for f in self.fields or [] if f.value and test(f)), "")

    @property
    def username(self) -> str:
        return self.first(lambda f: f.is_username)

    @property
    def password(self) -> str:
        return self.first(lambda f: f.is_password)

    @property
    def note(self) -> str:
        return self.first(lambda f: f.is_note)


def text_of(value: object) -> str:
    if isinstance(value, str):
        return value
    return (
        str(value)
        if isinstance(value, int | float) and not isinstance(value, bool)
        else ""
    )


def dicts(value: object) -> list[dict[str, Any]]:
    return (
        [entry for entry in value if isinstance(entry, dict)]
        if isinstance(value, list)
        else []
    )


def parse_item(raw: dict[str, Any], vault: Vault) -> Item:
    tags = raw.get("tags")
    return Item(
        id=text_of(raw.get("id")),
        vault=vault,
        title=text_of(raw.get("title")),
        category=text_of(raw.get("category")).upper().replace(" ", "_"),
        tags=[t for t in tags if isinstance(t, str)] if isinstance(tags, list) else [],
        websites=[
            href for url in dicts(raw.get("urls")) if (href := text_of(url.get("href")))
        ],
        updated_at=text_of(raw.get("updated_at")),
    )


def is_empty_date(value: str, kind: str) -> bool:
    """`op` gives a date that was never filled in as 0, or as a time on 1 January 1970."""
    if not re.fullmatch(r"\d{1,5}", value):
        return False
    return (
        kind == "MONTH_YEAR"
        and int(value) == 0
        or kind == "DATE"
        and int(value) < 86400
    )


def add_details(item: Item, raw: dict[str, Any]) -> None:
    fields = raw.get("fields")
    if fields is not None and not isinstance(fields, list):
        raise OpError("shape")
    parsed = []
    for entry in dicts(fields):
        section = entry.get("section")
        kind = text_of(entry.get("type")).upper()
        value = text_of(entry.get("value"))
        # The value of a link to another item is the ID of that item.
        if kind == "REFERENCE" or is_empty_date(value, kind):
            value = ""
        parsed.append(
            Field(
                id=text_of(entry.get("id")),
                label=text_of(entry.get("label")) or text_of(entry.get("id")),
                type=kind,
                purpose=text_of(entry.get("purpose")).upper(),
                value=value,
                section=text_of(section.get("label"))
                if isinstance(section, dict)
                else "",
            )
        )
    item.fields = parsed
    item.files = [text_of(entry.get("name")) for entry in dicts(raw.get("files"))]


# --- what looks like a secret ---------------------------------------------------------------------

PRIVATE_KEY = re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----")
SSH_PRIVATE_KEY = re.compile(r"-----BEGIN OPENSSH PRIVATE KEY-----")
TOKEN = re.compile(
    r"(?<![A-Za-z0-9])(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{30,}|glpat-[\w-]{18,}|xox[abeprs]-[\w-]{20,}"
    r"|sk-[A-Za-z0-9_-]{20,}|[sr]k_(?:live|test)_[A-Za-z0-9]{16,}|AIza[\w-]{35}|npm_[A-Za-z0-9]{30,}"
    r"|pypi-[\w-]{40,}|hf_[A-Za-z0-9]{30,}|do[opr]_v1_[0-9a-f]{40,}|hv[sb]\.[\w-]{20,}|ops_[\w-]{40,}"
    r"|hooks\.slack\.com/services/T\w{6,}/B\w{6,}/\w{16,}"
    r"|SG\.[\w-]{16,}\.[\w-]{16,}|AGE-SECRET-KEY-1[A-Z0-9]{40,}|eyJ[\w-]{10,1000}\.eyJ[\w-]{10,}\.[\w-]{10,})"
)
# The limits in these patterns keep a long note without spaces from taking minutes.
OTP_SEED = re.compile(r"otpauth://\S{0,500}?secret=([A-Z2-7]{8,})", re.IGNORECASE)
URL_PASSWORD = re.compile(
    r"(?<![a-z0-9+.-])[a-z][a-z0-9+.-]{0,20}://[^\s/:@]*:([^\s/@]{3,})@",
    re.IGNORECASE,
)
NAMED_SECRET = re.compile(
    r"(?:password|passwort|passwd|pwd|passphrase|passcode|contraseña|mot de passe|secret|token|api[ _-]?key"
    r"|secret[ _-]?access[ _-]?key|(?<![a-z])(?:pass|pw))"
    r"(?:\s*[:=]\s*|\s+is\s+)[\"'`]?(\S{6,})",
    re.IGNORECASE,
)
RECOVERY_CODE = re.compile(
    r"(?:recovery|backup) codes?[\s:*=-]{1,10}((?=[\w-]*\d)[\w-]{6,})", re.IGNORECASE
)
SECRET_LABEL = re.compile(
    r"(?:^|[\s_-])(?:password|passphrase|passcode|secret|token|api[ _-]?key|private[ _-]?key|recovery (?:key|codes?)"
    r"|secret[ _-]?access[ _-]?key|backup codes?)$",
    re.IGNORECASE,
)
PUBLIC_BLOCK = re.compile(
    r"-----BEGIN (?:[A-Z0-9]+ )*(?:CERTIFICATE|PUBLIC KEY)(?: BLOCK| REQUEST)?-----[^-]*"
)
PUBLIC_LABEL = re.compile(
    r"public|fingerprint|client[ _-]?id|key[ _-]?id|account|serial|checksum|commit|hash",
    re.IGNORECASE,
)
PLACEHOLDER = re.compile(
    r"^(?:op://\S*|https?://\S*|<[^>]*>|\{\{.*\}\}|\$\{\w+\}|\$[A-Z_]+|x+|\*+|\.+|-+|n/?a|none|null|todo)$",
    re.IGNORECASE,
)
# What may stand in a password field instead of the password. The other placeholders may be the real password.
REFERENCE = re.compile(r"^(?:op://\S*|\{\{.*\}\}|\$\{\w+\})$")
UUID = re.compile(r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$", re.IGNORECASE)


def has_known_secret(text: str) -> bool:
    """Forms that are a secret and nothing else."""
    if TOKEN.search(text) or OTP_SEED.search(text):
        return True
    return any(not PLACEHOLDER.match(match[1]) for match in URL_PASSWORD.finditer(text))


def is_random(word: str) -> bool:
    """A long word that no person would write. Hex is left out: it is mostly hashes and IDs."""
    if len(word) < 24 or UUID.match(word) or re.fullmatch(r"[0-9a-fA-F:]+", word):
        return False
    if (
        word.startswith(("AAAA", "SHA256:", "MD5:"))
        or "://" in word
        or re.search(r"[/\\.@]\w+[/\\.@]", word)
    ):
        return False
    if not (
        re.search(r"[a-z]", word)
        and re.search(r"[A-Z]", word)
        and re.search(r"\d", word)
    ):
        return False
    counts = Counter(word).values()
    return -sum(n / len(word) * math.log2(n / len(word)) for n in counts) >= 3.8


def named_values(text: str) -> list[str]:
    """What stands behind a name such as `password:`."""
    values = [m[1].strip("\"'`.,;:!?()") for m in NAMED_SECRET.finditer(text)]
    return [v for v in values if len(v) >= 6 and not PLACEHOLDER.match(v)]


def has_named_secret(text: str) -> bool:
    return any(not value.isalpha() for value in named_values(text))


def may_hold_secret(text: str) -> bool:
    text = PUBLIC_BLOCK.sub(" ", text)
    return (
        has_named_secret(text)
        or RECOVERY_CODE.search(text) is not None
        or any(is_random(word) for word in text.split())
    )


SECRET_NAME = r"(?:pass(?:word|wort|wd|phrase|code)?|pwd?|pin|secret|token|contraseña|mot de passe)"
NAMED_IN_NAME = re.compile(
    rf"(?:{SECRET_NAME}|key)(?:\s*[:=]|\s+is\s)\s*\S|(?<![^\W_]){SECRET_NAME}\s+(?=\S*\d)\S{{4,}}",
    re.IGNORECASE,
)
ADDRESS_WITH_MORE = re.compile(r"://\S{0,500}?[@?]")
LONG_NUMBER = re.compile(r"(?:\d[ -]?){12}")


def unsafe_to_show(text: str) -> bool:
    """Wider than the checks, because a title that is hidden by mistake costs little."""
    if PRIVATE_KEY.search(text) or has_known_secret(text) or may_hold_secret(text):
        return True
    if (
        NAMED_IN_NAME.search(text)
        or ADDRESS_WITH_MORE.search(text)
        or LONG_NUMBER.search(text)
    ):
        return True
    if any(
        len(word) >= 30 and all(re.search(p, word) for p in ("[a-z]", "[A-Z]", r"\d"))
        for word in text.split()
    ):
        return True
    for word in re.split(r"[\s/\\:,;=()]+", text):
        kinds = sum(
            re.search(p, word) is not None
            for p in (r"[a-z]", r"[A-Z]", r"\d", r"[^\w.@-]")
        )
        if len(word) >= 8 and kinds == 4:
            return True
        for part in re.split(r"[-_.@]+", word):
            if (
                len(part) >= 16
                and len(re.findall(r"\d", part)) >= 2
                and re.search(r"[A-Za-z]", part)
            ):
                return True
    return False


COMMON_LABELS = {
    "access key", "api key", "credential", "database", "expires", "fingerprint", "hostname", "key type", "note",
    "notes", "notesplain", "one-time password", "passphrase", "password", "pin", "port", "private key", "public key",
    "secret", "server", "tags", "title", "token", "type", "url", "user", "username", "valid from", "website",
}  # fmt: skip


CARD_AND_BANK_FIELDS = {"ccnum", "accountNo", "iban"}


def normal(text: str) -> str:
    """One form for names and secrets, so that an accent, a line break or a capital does not hide that they match."""
    text = unicodedata.normalize("NFKC", text).casefold()
    text = unicodedata.normalize("NFKC", text)
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())


def compact(text: str) -> str:
    return re.sub(r"[\s-]+", "", text)


def holds(text: str, secret: str, whole_word: bool) -> bool:
    if secret not in text:
        return False
    word = rf"(?<![^\W_]){re.escape(secret)}(?![^\W_])"
    return not whole_word or re.search(word, text) is not None


def secrets_of(item: Item) -> tuple[set[str], set[str]]:
    """The secrets of an item, and ordinary words of its notes that may be one ("the password is ...")."""
    found: list[str] = []
    for f in item.fields or []:
        if f.type == "OTP":
            # The address also names the service, which may be in the title.
            seed = re.search(r"secret=([^&\s]+)", f.value, re.IGNORECASE)
            found.append(seed[1] if seed else f.value)
        elif (
            f.hidden
            or (SECRET_LABEL.search(f.label) and not PLACEHOLDER.match(f.value))
            or f.type == "CREDIT_CARD_NUMBER"
            or f.id in CARD_AND_BANK_FIELDS
        ):
            found.append(re.sub(r"-----[^-]+-----", " ", f.value))
        else:
            found += named_values(f.value)
            for pattern in (OTP_SEED, URL_PASSWORD, RECOVERY_CODE):
                found += [m[1] for m in pattern.finditer(f.value)]
            found += [m[0] for m in TOKEN.finditer(f.value)]
    words = {
        normal(value)
        for f in item.fields or []
        if not f.hidden
        for value in named_values(f.value)
        if value.isalpha()
    }
    return {normal(value) for value in found} - words - {""}, words


class Shown:
    """Turns names into text that is safe to print. A name that holds a known secret is hidden."""

    def __init__(self, items: Iterable[Item]) -> None:
        self.own: dict[int, set[str]] = {}
        everywhere: set[str] = set()
        for item in items:
            secrets, words = secrets_of(item)
            self.own[id(item)] = secrets | words
            everywhere |= {
                s for s in secrets if len(s) >= 4 and s not in COMMON_PASSWORDS
            }
        self.everywhere = {(s, compact(s)) for s in everywhere}

    def repeats_secret(self, name: str, item: Item | None) -> bool:
        name, short = normal(name), compact(normal(name))
        for secret in self.own.get(id(item), set()) if item else set():
            joined = compact(secret)
            if (
                holds(name, secret, len(secret) < 4)
                or (len(joined) >= 8 and joined in short)
                or (len(short) >= 8 and short in joined)
            ):
                return True
        return any(
            holds(name, secret, len(secret) < 8)
            or (len(joined) >= 8 and joined in short)
            for secret, joined in self.everywhere
        )

    def text(self, value: str, item: Item | None = None) -> str:
        value = "".join(c if c.isprintable() else " " for c in value).strip()
        if unsafe_to_show(value) or self.repeats_secret(value, item):
            return REDACTED
        return value[:100]

    def label(self, value: str, item: Item) -> str:
        # To hide the label "password" would tell that the password is "password".
        return value if value.casefold() in COMMON_LABELS else self.text(value, item)


def shown_id(value: str) -> str:
    return value if re.fullmatch(r"[a-z0-9]{1,32}", value) else "[unexpected ID]"


# --- helpers of the checks ------------------------------------------------------------------------


def split_website(href: str) -> tuple[str, str]:
    """The scheme and the host with its port. Empty when the address makes no sense."""
    try:
        parts = urlsplit(href if "://" in href else f"//{href}")
        host, port = (parts.hostname or "").rstrip("."), parts.port
    except ValueError:
        return "", ""
    if ":" in host:
        host = f"[{host}]"
    default = {"http": 80, "https": 443}.get(parts.scheme)
    return parts.scheme, host.removeprefix("www.") + (
        f":{port}" if port and port != default else ""
    )


def without_port(host: str) -> str:
    return host[1:].split("]")[0] if host.startswith("[") else host.split(":")[0]


def is_private(host: str) -> bool:
    name = without_port(host)
    try:
        return not ipaddress.ip_address(name).is_global
    except ValueError:
        suffixes = (
            ".local",
            ".localhost",
            ".internal",
            ".intranet",
            ".lan",
            ".home",
            ".corp",
            ".home.arpa",
            ".test",
        )
        return "." not in name or name.endswith(suffixes)


# Not complete: the full public suffix list is long and changes often.
SECOND_LEVELS = {
    "ac", "co", "com", "edu", "go", "gob", "gouv", "gov", "ne", "net", "nom", "or", "org",
}  # fmt: skip
HOSTING = {
    "azurewebsites.net", "github.io", "herokuapp.com", "myshopify.com", "netlify.app", "vercel.app",
}  # fmt: skip


def site(host: str) -> str:
    """The part of the host that one company usually owns."""
    name = without_port(host)
    labels = name.split(".")
    if ":" in name or len(labels) < 3 or name.replace(".", "").isdigit():
        return name
    shared = ".".join(labels[-2:]) in HOSTING or (
        len(labels[-1]) == 2 and labels[-2] in SECOND_LEVELS
    )
    return ".".join(labels[-3:] if shared else labels[-2:])


def hosts_of(item: Item) -> set[str]:
    return {host for href in item.websites if (host := split_website(href)[1])}


def split_accounts(
    items: Iterable[Item], places: Callable[[Item], set[str]], by_title: bool
) -> list[list[Item]]:
    """Group items with the same password by account: the same user at a common place.

    An empty username fits every user. The title counts when an item has no place, and always with `by_title`.
    """
    known = [
        (i, places(i), normal(i.title), i.username.strip().casefold()) for i in items
    ]
    groups = []
    while known:
        group = [known.pop()]
        for _, where, title, user in group:
            rest = []
            for other in known:
                same_user = not user or not other[3] or user == other[3]
                same_title = title == other[2] and (
                    by_title or not where or not other[1]
                )
                near = same_user and (same_title or where & other[1])
                (group if near else rest).append(other)
            known = rest
        if len({entry[3] for entry in group} - {""}) > 1:
            # An item without a username joined two users, and nobody can tell whose it is.
            named = [entry[0] for entry in group if entry[3]]
            groups += split_accounts(named, places, by_title)
        else:
            groups.append([entry[0] for entry in group])
    return groups


COMMON_PASSWORDS = {
    "1q2w3e", "1q2w3e4r", "1q2w3e4r5t", "1qaz2wsx", "abc123", "abcd1234", "admin", "administrator",
    "asdfgh", "asdfghjkl", "azerty", "baseball", "batman", "changeit", "changeme", "default",
    "demo", "dragon", "example", "football", "freedom", "guest", "hello", "iloveyou", "letmein",
    "login", "master", "michael", "monkey", "mysql", "oracle", "p@ssw0rd", "p@ssword", "pass",
    "passw0rd", "password", "passwort", "pokemon", "postgres", "princess", "qwerty", "qwerty123",
    "qwertyuiop", "raspberry", "root", "sample", "secret", "shadow", "starwars", "sunshine",
    "superman", "temp", "test", "testing", "toor", "trustno1", "ubuntu", "user", "welcome",
    "whatever", "zxcvbnm",
}  # fmt: skip


def is_pin(value: str) -> bool:
    return value.isdigit() and len(value) <= 8


def once(text: str) -> str:
    """The part that a text repeats, or the text itself."""
    return text[: (text + text).find(text, 1)] if text else text


def is_weak(item: Item, value: str) -> bool:
    folded = value.casefold()
    if len(value) < 8 or folded in COMMON_PASSWORDS or len(set(folded)) <= 2:
        return True
    if value.isdigit() and (
        len(value) < 16
        or value in "01234567890123456789"
        or value in "98765432109876543210"
    ):
        return True
    hosts = [split_website(href)[1] for href in item.websites]
    names = {
        item.title,
        item.username,
        item.username.split("@")[0],
        *hosts,
        *(site(h).split(".")[0] for h in hosts),
    }
    known = {name.casefold() for name in names if len(name) >= 3}
    guessable = COMMON_PASSWORDS | known
    stem = re.sub(r"[\W\d_]+$", "", folded)
    return once(folded) in guessable or (
        once(stem) in guessable and len(folded) - len(stem) < 12
    )


def parse_date(value: str, kind: str) -> dt.date | None:
    """The last day on which the thing is valid."""
    value = value.strip()
    try:
        # Six or eight digits that start like a year are a date, not seconds since 1970.
        if match := re.fullmatch(
            r"((?:19|20)\d\d)[/-]?(\d\d)[/-]?(\d\d)(?:[T ]\d.*)?", value
        ):
            return dt.date(int(match[1]), int(match[2]), int(match[3]))
        if match := re.fullmatch(r"((?:19|20)\d\d)[/-]?(\d\d)", value):
            year, month = int(match[1]), int(match[2])
            first_of_next = dt.date(year + month // 12, month % 12 + 1, 1)
            return first_of_next - dt.timedelta(days=1) if 1 <= month <= 12 else None
        if kind == "DATE" and re.fullmatch(r"-?\d{1,11}", value):
            return dt.datetime.fromtimestamp(int(value), dt.UTC).date()
    except (ValueError, OverflowError, OSError):
        return None
    return None


EXPIRY_LABEL = re.compile(
    r"expir|valid (?:until|to|thru|through)|validto|renew(?:al| by| before)",
    re.IGNORECASE,
)
NOTICE_DAYS = {"API_CREDENTIAL": 90, "PASSPORT": 300}
GENERIC_TITLES = {
    "account", "admin", "api", "api key", "api token", "apikey", "credential", "credentials",
    "database", "item", "key", "keys", "login", "logins", "new item", "note", "notes", "password",
    "passwords", "private key", "root", "secret", "secrets", "server", "ssh", "ssh key", "ssh keys",
    "ssh-key", "test", "token", "tokens", "untitled", "user", "website", "wifi",
}  # fmt: skip


def tag_key(tag: str) -> str:
    parts = [re.sub(r"[\s_.-]+", "", part) for part in tag.casefold().split("/")]
    return "/".join(p.removesuffix("s") if len(p) > 4 else p for p in parts)


# --- the audit ------------------------------------------------------------------------------------


@dataclass(repr=False)
class Finding:
    check: Check
    item: Item
    severity: str
    fixer: str
    labels: list[str]
    group: int | None


@dataclass(repr=False)
class Skipped:
    vault: Vault
    item: Item | None
    reason: str
    missing: str


class Audit:
    def __init__(self, selected: set[str], today: dt.date) -> None:
        self.selected = selected
        self.today = today
        self.items: list[Item] = []
        self.findings: list[Finding] = []
        self.skipped: list[Skipped] = []
        self.groups = 0

    def report(
        self,
        check_id: str,
        item: Item,
        *labels: str,
        severity: str = "",
        fixer: str = "",
        group: int | None = None,
    ) -> None:
        if check_id not in self.selected:
            return
        check = CHECKS[check_id]
        # `op` refuses every edit of an SSH Key item.
        owner = "user" if item.category == "SSH_KEY" else fixer or check.fixer
        unique = list(dict.fromkeys(labels))
        self.findings.append(
            Finding(check, item, severity or check.severity, owner, unique, group)
        )

    def report_group(self, check_id: str, items: Sequence[Item], *labels: str) -> None:
        if check_id not in self.selected:
            return
        self.groups += 1
        for item in items:
            self.report(check_id, item, *labels, group=self.groups)

    def run(self) -> None:
        for check in (self.check_metadata, self.check_details):
            for item in self.items:
                if check == self.check_details and item.fields is None:
                    continue
                before = len(self.findings)
                try:
                    check(item)
                except Exception:  # noqa: BLE001 - its message may hold a value, so only the item is named
                    del self.findings[before:]
                    missing = (
                        "its title, tags and website"
                        if check == self.check_metadata
                        else "its fields"
                    )
                    self.skipped.append(Skipped(item.vault, item, "shape", missing))
        self.check_tags()
        detailed = [item for item in self.items if item.fields is not None]
        # An archived copy is a duplicate that somebody has already dealt with.
        same = self.check_copies([item for item in detailed if not item.archived])
        self.check_reuse(detailed)
        self.check_repeated_titles(same)

    def check_metadata(self, item: Item) -> None:
        def exposed(text: str) -> bool:
            return PRIVATE_KEY.search(text) is not None or has_known_secret(text)

        places = [
            ("title", [item.title]),
            ("tags", item.tags),
            ("website", item.websites),
        ]
        sure = [label for label, texts in places if any(map(exposed, texts))]
        named = [label for label, texts in places if any(map(has_named_secret, texts))]
        if sure or named:
            # `token: app-production` may be an ordinary title. In an address it is a parameter with a value.
            self.report(
                "secret-in-metadata",
                item,
                *sure,
                *named,
                severity="high" if sure or "website" in named else "medium",
            )

        plain = [
            host
            for href in item.websites
            for scheme, host in [split_website(href)]
            if scheme == "http"
        ]
        if any(host and not is_private(host) for host in plain):
            # `--url` is for one website: with more, its effect is not documented.
            self.report(
                "http-website",
                item,
                "website",
                fixer="session" if len(item.websites) == 1 else "user",
            )
        if item.category == "LOGIN" and not item.websites:
            self.report("login-no-website", item)
        title = " ".join(item.title.casefold().split())
        if title in GENERIC_TITLES or title in {
            "",
            item.category.casefold().replace("_", " "),
        }:
            self.report("generic-title", item, "title")

    def check_details(self, item: Item) -> None:
        fields = [f for f in item.fields or [] if f.value.strip()]
        if (
            not fields
            and not item.files
            and not item.websites
            and item.category not in {"DOCUMENT", "SSH_KEY"}
        ):
            self.report("empty-item", item)
            return
        self.check_texts(item, fields)
        self.check_keys(item, fields)
        self.check_expiry(item, fields)
        self.check_passwords(item, fields)

        names = [
            name
            for name in item.files
            if re.fullmatch(
                r"id_(rsa|dsa|ecdsa|ed25519)(_sk)?|.*\.ppk", name, re.IGNORECASE
            )
        ]
        if names:
            self.report("key-file-attached", item, *names)

        if item.category == "LOGIN":
            if not item.password:
                self.report("login-no-password", item)
            elif not item.username:
                self.report("login-no-username", item)
        if item.category == "API_CREDENTIAL" and not any(
            f.hidden or f.id == "credential" for f in fields
        ):
            self.report("api-credential-empty", item)
        if item.category in {"API_CREDENTIAL", "DATABASE", "SERVER", "SSH_KEY"}:
            builtin = {
                "username",
                "type",
                "database_type",
                "public_key",
                "fingerprint",
                "key_type",
                "expires",
                "validFrom",
            }
            told = [f for f in fields if not f.hidden and f.id not in builtin]
            if not told and not item.websites:
                self.report("no-context", item, fixer="session")

    def check_texts(self, item: Item, fields: list[Field]) -> None:
        sure, maybe = [], []
        for f in fields:
            if has_known_secret(f.label) or has_known_secret(f.section):
                sure.append(f.label)
            if f.hidden or PRIVATE_KEY.search(f.value):
                continue
            value = f.value.strip()
            if has_known_secret(value):
                sure.append(f.label)
            elif (
                f.id in {"public_key", "fingerprint"}
                or PUBLIC_LABEL.search(f.label)
                or PLACEHOLDER.match(value)
            ):
                continue
            elif (
                SECRET_LABEL.search(f.label) and " " not in value and len(value) >= 6
            ) or may_hold_secret(value):
                maybe.append(f.label)
        # The note of a Login can only be changed beside a passkey that `op` does not show, so the user moves it.
        fixer = "user" if item.category == "LOGIN" else "session"
        if sure:
            self.report("secret-in-text", item, *sure, fixer=fixer)
        if maybe:
            self.report("maybe-secret-in-text", item, *maybe, fixer=fixer)

    def check_keys(self, item: Item, fields: list[Field]) -> None:
        if item.category == "SSH_KEY":
            if not any(f.type == "SSHKEY" or f.id == "private_key" for f in fields):
                self.report("ssh-key-empty", item)
            return
        shown = [
            f.label for f in fields if not f.hidden and PRIVATE_KEY.search(f.value)
        ]
        hidden = [
            f.label for f in fields if f.hidden and SSH_PRIVATE_KEY.search(f.value)
        ]
        if shown or hidden:
            self.report(
                "private-key-misplaced",
                item,
                *shown,
                *hidden,
                severity="high" if shown else "medium",
            )

    def check_expiry(self, item: Item, fields: list[Field]) -> None:
        past, soon, found = [], [], False
        for f in fields:
            if f.hidden or not EXPIRY_LABEL.search(f"{f.id} {f.label}"):
                continue
            found = True
            end = parse_date(f.value, f.type)
            if end is None:
                # A text field may say "never" or anything else.
                if (
                    f.type in {"DATE", "MONTH_YEAR"}
                    and {"expired", "expires-soon"} & self.selected
                ):
                    self.skipped.append(
                        Skipped(item.vault, item, "date", "its expiry date")
                    )
            elif end < self.today:
                past.append(f.label)
            elif (end - self.today).days <= NOTICE_DAYS.get(item.category, 60):
                soon.append(f.label)
        if past:
            self.report(
                "expired",
                item,
                *past,
                severity="high" if item.category == "API_CREDENTIAL" else "medium",
            )
        if soon:
            self.report("expires-soon", item, *soon)
        told = any(
            not f.hidden and re.search(r"expir", f.value, re.IGNORECASE) for f in fields
        )
        if item.category == "API_CREDENTIAL" and not found and not told:
            self.report("api-no-expiry", item)

    def check_passwords(self, item: Item, fields: list[Field]) -> None:
        if item.category not in PASSWORD_CATEGORIES:
            return
        one_time = any(f.type == "OTP" for f in fields)
        router = item.category == "WIRELESS_ROUTER"
        weak, short = [], []
        for f in fields:
            if not f.holds_password or REFERENCE.match(f.value):
                continue
            if PRIVATE_KEY.search(f.value):
                continue
            if is_weak(item, f.value):
                weak.append(f.label)
            elif len(f.value) < 12 and not one_time:
                short.append(f.label)
            if (
                f.is_password
                and item.category in {"LOGIN", "PASSWORD"}
                and TOKEN.search(f.value)
            ):
                fixer = "user" if item.category == "LOGIN" else "session"
                self.report("token-in-login", item, f.label, fixer=fixer)
        if weak:
            self.report(
                "weak-password", item, *weak, severity="low" if router else "high"
            )
        if short:
            self.report(
                "short-password", item, *short, severity="low" if router else "medium"
            )

    def check_reuse(self, items: list[Item]) -> None:
        users: dict[str, dict[str, Item]] = defaultdict(dict)
        for item in items:
            if item.category in PASSWORD_CATEGORIES:
                for f in item.fields or []:
                    if (
                        f.holds_password
                        and f.value
                        and not is_pin(f.value)
                        and not REFERENCE.match(f.value)
                    ):
                        users[f.value][item.id] = item
        for group in users.values():
            accounts = split_accounts(
                group.values(),
                lambda i: {site(host) for host in hosts_of(i)},
                by_title=False,
            )
            if len(accounts) > 1:
                self.report_group("reused-password", list(group.values()), "password")

    def check_copies(self, items: list[Item]) -> set[frozenset[str]]:
        """Duplicates and near duplicates. Returns the groups that were reported."""
        same: dict[tuple[str, ...], list[Item]] = defaultdict(list)
        logins: dict[tuple[str, ...], dict[str, Item]] = defaultdict(dict)
        for item in items:
            title, user = normal(item.title), item.username.casefold()
            if item.category == "API_CREDENTIAL":
                key = ("token", item.first(lambda f: f.id == "credential"))
            elif item.category == "SSH_KEY":
                key = (
                    "key",
                    item.first(lambda f: f.id in {"fingerprint", "public_key"}),
                )
            elif item.category == "SECURE_NOTE":
                key = ("note", title, item.note)
            elif item.category == "CREDIT_CARD":
                number = item.first(lambda f: f.id == "ccnum")
                key = ("card", re.sub(r"\D", "", number))
            else:
                # One account is often saved as a Login and as a Password.
                kind = "LOGIN" if item.category == "PASSWORD" else item.category
                key = ("password", kind, item.password)
            if key[-1]:
                same[key].append(item)
            if item.category == "LOGIN" and user and item.password:
                for host in hosts_of(item):
                    # Routers in different places share an address.
                    device = title if is_private(host) else ""
                    logins[host, user, device][item.id] = item

        reported: set[frozenset[str]] = set()
        for key, members in same.items():
            groups = (
                split_accounts(members, hosts_of, by_title=True)
                if key[0] == "password"
                else [members]
            )
            for group in groups:
                check = (
                    "duplicate-item"
                    if len({i.vault.id for i in group}) < len(group)
                    else "copy-in-vaults"
                )
                if len(group) > 1 and check in self.selected:
                    reported.add(frozenset(i.id for i in group))
                    self.report_group(check, group)
        different = {
            frozenset(group): group
            for group in logins.values()
            if len({i.password for i in group.values()}) > 1
        }
        for ids, members in different.items():
            if "same-login-different-password" in self.selected:
                reported.add(ids)
                self.report_group(
                    "same-login-different-password", list(members.values())
                )
        return reported

    def check_repeated_titles(self, known: set[frozenset[str]]) -> None:
        titles: dict[tuple[str, str], list[Item]] = defaultdict(list)
        for item in self.items:
            # `op` finds an archived item only when asked.
            if not item.archived and (title := " ".join(item.title.casefold().split())):
                titles[item.vault.id, title].append(item)
        generic = {id(f.item) for f in self.findings if f.check.id == "generic-title"}
        for group in titles.values():
            ids = frozenset(item.id for item in group)
            if (
                len(group) > 1
                and id(group[0]) not in generic
                and not any(ids <= other for other in known)
            ):
                self.report_group("repeated-title", group, "title")

    def check_tags(self) -> None:
        spellings: dict[str, Counter[str]] = defaultdict(Counter)
        for item in self.items:
            for tag in set(item.tags):
                spellings[tag_key(tag)][tag] += 1
        for key, counts in spellings.items():
            if key and len(counts) > 1:
                usual = min(counts, key=lambda tag: (-counts[tag], tag))
                self.report_group(
                    "tag-variant",
                    [
                        i
                        for i in self.items
                        if {t for t in i.tags if t in counts} - {usual}
                    ],
                    "tags",
                )


PASSWORD_CATEGORIES = {
    "DATABASE",
    "EMAIL_ACCOUNT",
    "LOGIN",
    "PASSWORD",
    "SERVER",
    "WIRELESS_ROUTER",
}


# --- reading --------------------------------------------------------------------------------------

READS_PER_VAULT = 40


def read_details(
    audit: Audit, vault: Vault, items: list[Item], archive: bool, timeout: float
) -> str:
    """Fill in the fields with one `op` call. When items are missing, ask again for smaller groups to find them.

    Returns the reason to stop the whole run, or "".
    """
    waiting = [items]
    reads = 0
    while waiting:
        batch = waiting.pop()
        by_id = {item.id: item for item in batch}
        objects: list[dict[str, Any]] = []
        reason = "gave-up"
        if reads < READS_PER_VAULT:
            reads += 1
            request = [{"id": item.id, "vault": {"id": vault.id}} for item in batch]
            try:
                output, reason = run_op(
                    "details",
                    archive=archive,
                    stdin=json.dumps(request).encode(),
                    timeout=timeout,
                )
                objects, complete = parse_objects(output)
                reason = reason or ("" if complete else "no-json")
            except OpError as error:
                reason = error.reason
        for raw in objects:
            item = by_id.pop(text_of(raw.get("id")), None)
            if item is None:
                continue
            try:
                add_details(item, raw)
            except OpError as error:
                audit.skipped.append(Skipped(vault, item, error.reason, "its fields"))
        missing = list(by_id.values())
        if not missing:
            # All items came back, so a failure at the end matters only when it concerns the next calls too.
            continue
        if reason in STOP:
            missing += [item for group in waiting for item in group]
            audit.skipped += [
                Skipped(vault, item, reason, "its fields") for item in missing
            ]
            return reason
        if len(batch) == 1 or reason == "gave-up":
            audit.skipped += [
                Skipped(vault, item, reason or "not-returned", "its fields")
                for item in missing
            ]
        elif len(missing) < len(batch):
            waiting.append(missing)
        else:
            middle = len(missing) // 2
            waiting += [missing[middle:], missing[:middle]]
    return ""


def choose_vaults(names: Sequence[str], timeout: float) -> list[Vault]:
    vaults = [
        Vault(text_of(raw.get("id")), text_of(raw.get("name")))
        for raw in read_list("vaults", timeout=timeout)
    ]
    vaults = [vault for vault in vaults if vault.id]
    if not names:
        return vaults
    chosen: dict[str, Vault] = {}
    for name in names:
        found = [v for v in vaults if name in (v.id, v.name)]
        found = found or [v for v in vaults if v.name.casefold() == name.casefold()]
        if len(found) != 1:
            problem = (
                "is the name of several vaults: give the ID"
                if found
                else "is not a vault that `op` can read"
            )
            raise UsageError(f"--vault number {names.index(name) + 1} {problem}")
        chosen[found[0].id] = found[0]
    return list(chosen.values())


def collect(
    audit: Audit, vaults: list[Vault], details: bool, archive: bool, timeout: float
) -> None:
    stop = ""
    for number, vault in enumerate(vaults, 1):
        if stop:
            audit.skipped.append(Skipped(vault, None, stop, "the whole vault"))
            continue
        print(f"reading vault {number} of {len(vaults)}", file=sys.stderr, flush=True)
        try:
            raws = read_list("items", vault=vault.id, timeout=timeout)
            active = {text_of(raw.get("id")) for raw in raws}
            if archive:
                raws = read_list("items", vault=vault.id, archive=True, timeout=timeout)
        except OpError as error:
            audit.skipped.append(Skipped(vault, None, error.reason, "the whole vault"))
            stop = error.reason if error.reason in STOP else ""
            continue
        items = {item.id: item for raw in raws if (item := parse_item(raw, vault)).id}
        if len(items) < len(raws):
            audit.skipped.append(
                Skipped(vault, None, "shape", "some items of the list")
            )
        for item in items.values():
            item.archived = item.id not in active
        audit.items += items.values()
        if details and items:
            stop = read_details(audit, vault, list(items.values()), archive, timeout)


# --- the report -----------------------------------------------------------------------------------


def build_report(audit: Audit, vaults: list[Vault], details: bool) -> dict[str, Any]:
    shown = Shown(audit.items)
    titles = {id(item): shown.text(item.title, item) for item in audit.items}

    def describe(item: Item) -> dict[str, Any]:
        known = re.fullmatch(r"[A-Z_]{1,40}", item.category)
        return {
            "id": shown_id(item.id),
            "vault": names[item.vault.id],
            "vault_id": shown_id(item.vault.id),
            "title": titles[id(item)] or "[no title]",
            "category": item.category.replace("_", " ")
            .title()
            .replace("Api", "API")
            .replace("Ssh", "SSH")
            if known
            else "Other",
            "updated_at": item.updated_at
            if re.fullmatch(r"[\dT:.+Z-]{10,40}", item.updated_at)
            else "",
            "archived": item.archived,
        }

    names = {vault.id: shown.text(vault.name) or shown_id(vault.id) for vault in vaults}
    order = list(CHECKS)
    findings = sorted(
        audit.findings,
        key=lambda f: (
            SEVERITIES.index(f.severity),
            order.index(f.check.id),
            f.group or 0,
            # Not the real title: the place in the list would tell how a hidden one begins.
            titles[id(f.item)].casefold(),
            f.item.id,
        ),
    )
    numbers: dict[int, int] = {}
    for f in findings:
        if f.group is not None:
            numbers.setdefault(f.group, len(numbers) + 1)
    summary = []
    for vault in vaults:
        mine = [item for item in audit.items if item.vault.id == vault.id]
        counts = Counter(f.severity for f in findings if f.item.vault.id == vault.id)
        summary.append(
            {
                "vault": names[vault.id],
                "id": shown_id(vault.id),
                "items": len(mine),
                "read_in_full": sum(item.fields is not None for item in mine),
                "untagged": sum(not item.tags for item in mine),
                **{severity: counts[severity] for severity in SEVERITIES},
            }
        )
    return {
        "complete": not audit.skipped,
        "details_read": details,
        "checks": [check for check in CHECKS if check in audit.selected],
        "vaults": summary,
        "findings": [
            {
                "check": f.check.id,
                "severity": f.severity,
                "fixed_by": f.fixer,
                "explanation": f.check.text,
                "item": describe(f.item),
                "fields": [shown.label(label, f.item) for label in f.labels],
                "group": None if f.group is None else numbers[f.group],
            }
            for f in findings
        ],
        "not_checked": [
            {
                "vault": names[s.vault.id],
                "item": describe(s.item) if s.item else None,
                "what": s.missing,
                "reason": REASONS[s.reason],
            }
            for s in audit.skipped
        ],
        "not_covered": list(NOT_COVERED),
    }


def print_text(report: dict[str, Any]) -> None:
    def name(item: dict[str, Any]) -> str:
        kind = item["category"] + (", archived" if item["archived"] else "")
        return f"{item['id']}  {item['vault']} / {item['title']} ({kind})"

    if not report["complete"]:
        print(
            f"INCOMPLETE: {len(report['not_checked'])} entries under 'Not checked' below.\n"
        )
    for severity in SEVERITIES:
        findings = [f for f in report["findings"] if f["severity"] == severity]
        if not findings:
            continue
        print(f"{severity.upper()} ({len(findings)})")
        for check in dict.fromkeys(f["check"] for f in findings):
            print(f"\n  {check}: {CHECKS[check].text}")
            for f in (f for f in findings if f["check"] == check):
                group = f"group {f['group']}  " if f["group"] else ""
                fields = f"  fields: {', '.join(f['fields'])}" if f["fields"] else ""
                print(f"    {group}{name(f['item'])}{fields}  [{f['fixed_by']}]")
        print()
    if not report["findings"]:
        print("No findings.\n")
    print("Vaults")
    for v in report["vaults"]:
        counts = ", ".join(f"{v[severity]} {severity}" for severity in SEVERITIES)
        print(
            f"  {v['vault']}: {v['items']} items, {v['read_in_full']} read in full, {v['untagged']} untagged; {counts}"
        )
    if not report["details_read"]:
        print("  Only titles, tags, websites and categories were read.")
    if report["not_checked"]:
        print("\nNot checked")
        for entry in report["not_checked"]:
            what = name(entry["item"]) if entry["item"] else entry["vault"]
            print(f"  {what}: {entry['what']}. Reason: {entry['reason']}")
    print("\nNot covered by this script")
    for line in report["not_covered"]:
        print(f"  {line}")
    print(
        "\n[session] a session can do it after the user approves; [user] only the user can, in the app or at the site."
    )


# --- the command line -----------------------------------------------------------------------------


def check_ids(value: str) -> set[str]:
    ids = {part.strip() for part in value.split(",") if part.strip()}
    if not ids or ids - set(CHECKS):
        raise argparse.ArgumentTypeError("unknown check, see --list-checks")
    return ids


def parse_arguments(arguments: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Review 1Password items. Read-only, and no secret is ever printed.",
        epilog="Exit codes: 0 complete, 2 wrong arguments, 3 nothing was checked, 4 incomplete, 5 a bug, 141 output closed.",
    )
    parser.add_argument(
        "--vault",
        action="append",
        default=[],
        metavar="NAME",
        help="name or ID, repeatable (default: all)",
    )
    parser.add_argument(
        "--checks", type=check_ids, metavar="A,B", help="run only these checks"
    )
    parser.add_argument(
        "--skip",
        type=check_ids,
        default=set(),
        metavar="A,B",
        help="leave these checks out",
    )
    parser.add_argument(
        "--list-checks",
        action="store_true",
        help="print the checks and stop, without op",
    )
    parser.add_argument(
        "--metadata-only",
        action="store_true",
        help="only checks that read no secret (titles, tags, websites)",
    )
    parser.add_argument(
        "--include-archive", action="store_true", help="also review archived items"
    )
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument(
        "--timeout",
        type=float,
        default=600,
        metavar="SECONDS",
        help="limit for one op call (default 600)",
    )
    options = parser.parse_args(arguments)
    options.selected = (options.checks or set(CHECKS)) - options.skip
    if options.metadata_only:
        options.selected = {
            check for check in options.selected if not CHECKS[check].details
        }
    if not options.selected:
        parser.error("no check is left to run")
    return options


def main(arguments: Sequence[str] | None = None) -> int:
    options = parse_arguments(arguments)
    if options.list_checks:
        for check in CHECKS.values():
            reads = "reads the whole item" if check.details else "metadata only"
            print(
                f"{check.id} ({check.severity}, {check.fixer}, {reads}): {check.text}"
            )
        return 0
    audit = Audit(options.selected, dt.datetime.now(dt.UTC).date())
    details = any(CHECKS[check].details for check in options.selected)
    try:
        vaults = choose_vaults(options.vault, options.timeout)
    except UsageError as error:
        print(f"audit: {error}", file=sys.stderr)
        return 2
    except OpError as error:
        print(f"audit: nothing was checked: {REASONS[error.reason]}", file=sys.stderr)
        return 3
    if not vaults:
        print("audit: nothing was checked: `op` shows no vault", file=sys.stderr)
        return 3
    collect(audit, vaults, details, options.include_archive, options.timeout)
    audit.run()
    report = build_report(audit, vaults, details)
    if options.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_text(report)
    if report["complete"]:
        return 0
    if not audit.items:
        print(
            "audit: nothing was checked, see the reasons in the report", file=sys.stderr
        )
        return 3
    print("audit: the report is incomplete, see what was not checked", file=sys.stderr)
    return 4


CLOSED = 141


def safe_main() -> int:
    """No traceback: it can show a line of data."""
    try:
        code = main()
        sys.stdout.flush()
        return code
    except BrokenPipeError:
        return CLOSED
    except KeyboardInterrupt:
        print("audit: interrupted", file=sys.stderr)
        return 130
    except Exception as error:  # noqa: BLE001
        trace = error.__traceback__
        while trace and trace.tb_next:
            trace = trace.tb_next
        line = trace.tb_lineno if trace else 0
        print(
            f"audit: internal error: {type(error).__name__} at line {line}",
            file=sys.stderr,
        )
        return 5


if __name__ == "__main__":
    result = safe_main()
    if result == CLOSED:
        # A normal exit would write to the closed output again, and complain.
        os._exit(result)
    sys.exit(result)
