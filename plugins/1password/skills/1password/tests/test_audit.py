"""Tests of scripts/audit.py against a fake `op`, with made-up items.

Run from any directory: python3 -m unittest discover -s <this directory>

The real `op` cannot be reached: PATH holds only the directory of the fake one.
"""

from __future__ import annotations

import ast
import datetime as dt
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

AUDIT = Path(__file__).resolve().parent.parent / "scripts" / "audit.py"

sys.dont_write_bytecode = True
spec = importlib.util.spec_from_file_location("audit", AUDIT)
assert spec and spec.loader
audit = importlib.util.module_from_spec(spec)
sys.modules["audit"] = audit
spec.loader.exec_module(audit)

FAKE_OP = r"""#!PYTHON
import json, os, sys, time
from pathlib import Path

here = Path(__file__).resolve().parent
world = json.loads((here / "world.json").read_text())
arguments = sys.argv[1:]
step = {"vault list": "vaults", "item list": "items", "item get": "details"}.get(" ".join(arguments[:2]), "?")
stdin = sys.stdin.read() if "-" in arguments else ""
with (here / "calls.jsonl").open("a") as log:
    log.write(json.dumps({"arguments": arguments, "stdin": stdin, "archive": os.environ.get("OP_INCLUDE_ARCHIVE")}) + "\n")
count = sum(json.loads(l)["arguments"][:2] == arguments[:2] for l in (here / "calls.jsonl").read_text().splitlines())
vault = next((a.split("=", 1)[1] for a in arguments if a.startswith("--vault=")), None)

def fail(text):
    sys.stdout.flush()
    print("[ERROR] 2027/01/02 " + text, file=sys.stderr)
    sys.exit(1)

failure = world["fail"].get(step)
if failure and count >= failure.get("from", 1) and vault == failure.get("vault", vault):
    print(failure.get("stdout", ""), end="")
    time.sleep(failure.get("sleep", 0))
    if failure.get("silent"):
        sys.exit(0)
    fail(failure["text"])
if step == "vaults":
    print(json.dumps(world["vaults"]))
elif step == "items":
    keys = ("id", "title", "category", "tags", "vault", "urls", "additional_information", "updated_at")
    print(json.dumps([{k: i[k] for k in keys if k in i} for i in world["items"] if i["vault"]["id"] == vault
                      and ("--include-archive" in arguments or not i.get("archived"))]))
elif step == "details":
    by_id = {i["id"]: i for i in world["items"]}
    found = []
    for wanted in json.loads(stdin):
        if wanted["id"] in world["unreadable"]:
            if world["unreadable"][wanted["id"]] == "abort":
                print("\n".join(json.dumps(i, indent=2) for i in found))
                fail("could not read item " + json.dumps(by_id[wanted["id"]]))
            continue
        found.append(by_id[wanted["id"]])
    print(json.dumps(found) if world["as_list"] else "\n".join(json.dumps(i, indent=2) for i in found))
else:
    fail("the fake op does not know this command")
"""

WORK = {"id": "vaultwork", "name": "Work"}
HOME = {"id": "vaulthome", "name": "Home"}

GOOD = "Vq7-hollow-Lantern-83-quartz"
GITHUB_TOKEN = "ghp_" + "a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8"
OPENSSH_KEY = "-----BEGIN OPENSSH PRIVATE KEY-----\nMADEUPKEYBODYone\n-----END OPENSSH PRIVATE KEY-----"
RANDOM_WORD = "qT7vKz3LmXw9RbN2cYd8HsF4gJp6"
# The example key of the AWS documentation.
AWS_SECRET = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
# In two parts, so that a secret scanner does not take it for a real one.
SLACK_WEBHOOK = (
    "https://hooks.slack" + ".com/services/T00000000/B00000000/abcDEF123ghiJKL456mnoPQR"
)


def value(
    field_id: str,
    text: str,
    kind: str = "STRING",
    label: str = "",
    purpose: str = "",
    section: str = "",
) -> dict[str, Any]:
    made: dict[str, Any] = {
        "id": field_id,
        "type": kind,
        "label": label or field_id,
        "value": text,
    }
    if purpose:
        made["purpose"] = purpose
    if section:
        made["section"] = {"id": "s1", "label": section}
    return made


def user(text: str) -> dict[str, Any]:
    return value("username", text, purpose="USERNAME")


def password(text: str) -> dict[str, Any]:
    return value("password", text, "CONCEALED", purpose="PASSWORD")


def note(text: str) -> dict[str, Any]:
    return value("notesPlain", text, purpose="NOTES")


def days(number: int) -> str:
    return (dt.datetime.now(dt.UTC).date() + dt.timedelta(days=number)).isoformat()


class AuditCase(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.bin = Path(folder.name)
        fake = self.bin / "op"
        fake.write_text(FAKE_OP.replace("PYTHON", sys.executable, 1))
        fake.chmod(0o755)
        self.world: dict[str, Any] = {
            "vaults": [WORK],
            "items": [],
            "fail": {},
            "unreadable": {},
            "as_list": False,
        }
        self.number = 0

    def add(
        self,
        title: str,
        category: str,
        *fields: dict[str, Any],
        url: str | list[str] = "",
        vault: dict[str, str] = WORK,
        **more: Any,
    ) -> str:
        self.number += 1
        made = {
            "id": f"item{self.number:04d}",
            "title": title,
            "category": category,
            "vault": vault,
            "fields": list(fields),
            **more,
        }
        urls = [url] if isinstance(url, str) else url
        if any(urls):
            made["urls"] = [{"href": href} for href in urls]
        self.world["items"].append(made)
        return made["id"]

    def login(
        self,
        title: str,
        name: str,
        secret: str,
        url: str | list[str] = "",
        **more: Any,
    ) -> str:
        return self.add(
            title,
            "LOGIN",
            user(name),
            password(secret),
            url=url or f"https://{title}.example",
            **more,
        )

    def start(
        self, *arguments: str, **environment: str
    ) -> subprocess.CompletedProcess[str]:
        (self.bin / "world.json").write_text(json.dumps(self.world))
        (self.bin / "calls.jsonl").write_text("")
        return subprocess.run(
            [sys.executable, str(AUDIT), *arguments],
            capture_output=True,
            text=True,
            env={
                "PATH": str(self.bin),
                "HOME": str(self.bin),
                "PYTHONUTF8": "1",
                **environment,
            },
            stdin=subprocess.DEVNULL,
            timeout=60,
            check=False,
        )

    def report(self, *arguments: str, code: int = 0) -> dict[str, Any]:
        done = self.start("--json", *arguments)
        self.assertEqual(done.returncode, code, done.stderr)
        return json.loads(done.stdout)

    def found(self, check: str, *arguments: str) -> list[dict[str, Any]]:
        return [f for f in self.report(*arguments)["findings"] if f["check"] == check]

    def ids(self, check: str) -> set[str]:
        return {f["item"]["id"] for f in self.found(check)}

    def calls(self) -> list[dict[str, Any]]:
        return [
            json.loads(line)
            for line in (self.bin / "calls.jsonl").read_text().splitlines()
        ]


class Checks(AuditCase):
    def test_a_good_account_has_no_findings(self) -> None:
        self.login("shop", "ana", GOOD)
        self.add(
            "deploy token",
            "API_CREDENTIAL",
            value("credential", GITHUB_TOKEN, "CONCEALED"),
            value("expires", days(400), "DATE"),
            note("Used by the app to publish. Issued by the code host."),
        )
        self.add(
            "host key",
            "SSH_KEY",
            value("private_key", OPENSSH_KEY, "SSHKEY", "private key"),
            value(
                "public_key",
                "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIMadeUpMadeUpMadeUpMadeUpMadeUp123",
                label="public key",
            ),
            value("fingerprint", "SHA256:qT7vKz3LmXw9RbN2cYd8HsF4gJp6qT7vKz3LmXw9Rb"),
            note("Opens host."),
        )
        self.assertEqual(self.report()["findings"], [])

    def test_secret_in_metadata(self) -> None:
        bad = {
            self.login("a", "u1", GOOD + "1", tags=[GITHUB_TOKEN]),
            self.login(
                f"app {GITHUB_TOKEN}", "u2", GOOD + "2", url="https://app.example"
            ),
            self.login("c", "u3", GOOD + "3", url="https://bob:Tr0mbone@c.example"),
        }
        self.login(
            "d",
            "u4",
            GOOD + "4",
            tags=["token"],
            url="https://d.example/login?next=/password",
        )
        self.assertEqual(self.ids("secret-in-metadata"), bad)

    def test_secret_in_text(self) -> None:
        in_note = self.add("plan", "SECURE_NOTE", note(f"use {GITHUB_TOKEN} here"))
        self.login("site", "u", GOOD)
        self.world["items"][-1]["fields"].append(
            value("x", "postgres://app:S3cretive@db/app", label="address")
        )
        self.add(
            "docs",
            "SECURE_NOTE",
            note("postgres://app:<password>@db and op://Work/db/password"),
        )
        found = {f["item"]["id"]: f for f in self.found("secret-in-text")}
        self.assertEqual(set(found), {in_note, "item0002"})
        self.assertEqual(found["item0002"]["fields"], ["address"])
        self.assertEqual(found["item0002"]["fixed_by"], "user")
        self.assertEqual(found[in_note]["fixed_by"], "session")

    def test_maybe_secret_in_text(self) -> None:
        bad = {
            self.add("n1", "SECURE_NOTE", note("https://x.example password: hunter22")),
            self.add("n2", "SECURE_NOTE", note(f"the value\n{RANDOM_WORD}")),
            self.add(
                "n3",
                "SERVER",
                value("h", "host"),
                value("t", "abcdefgh", label="Access token"),
            ),
        }
        self.add(
            "n4",
            "SECURE_NOTE",
            note("The password is changed every spring. Token: see the other item."),
        )
        self.add(
            "n5", "SECURE_NOTE", note("commit 3f786850e387550fdab836ed7e6dc881de23001b")
        )
        self.add("n6", "SECURE_NOTE", note("id 123e4567-e89b-12d3-a456-426614174000"))
        self.add("n7", "SERVER", value("c", RANDOM_WORD, label="client id"))
        self.add(
            "n8", "SERVER", value("c", "https://x.example/token", label="access token")
        )
        self.assertEqual(self.ids("maybe-secret-in-text"), bad)

    def test_private_key_misplaced(self) -> None:
        in_note = self.add("old key", "SECURE_NOTE", note(OPENSSH_KEY))
        hidden = self.add(
            "server key",
            "SERVER",
            value("k", OPENSSH_KEY, "CONCEALED", "key"),
            value("h", "host"),
        )
        tls = OPENSSH_KEY.replace("OPENSSH ", "")
        self.add(
            "certificate",
            "SERVER",
            value("k", tls, "CONCEALED", "key"),
            value("h", "host"),
        )
        found = {
            f["item"]["id"]: f["severity"] for f in self.found("private-key-misplaced")
        }
        self.assertEqual(found, {in_note: "high", hidden: "medium"})

    def test_ssh_key_empty(self) -> None:
        item = self.add("host key", "SSH_KEY", note("Opens host."))
        self.assertEqual(self.ids("ssh-key-empty"), {item})

    def test_reused_password(self) -> None:
        bad = {self.login("one", "ana", GOOD), self.login("two", "ana", GOOD)}
        self.login("three", "ana", GOOD + "x")
        self.login("pin-a", "ana", "493817")
        self.login("pin-b", "ana", "493817")
        # one account, saved for two hosts of the same company
        self.login("mail", "ana", GOOD + "y", url="https://mail.firm.example")
        self.login("files", "ana", GOOD + "y", url="https://files.firm.example")
        found = self.found("reused-password")
        self.assertEqual({f["item"]["id"] for f in found}, bad)
        self.assertEqual({f["group"] for f in found}, {1})

    def test_weak_password(self) -> None:
        secrets = [
            "abc12",
            "Password2024!",
            "aaaaaaaaaaaa",
            "1234567890",
            "Garden2024!",
            "ana.smith99",
        ]
        bad = {
            self.login(f"weak{n}", "ana.smith@x.example", s)
            for n, s in enumerate(secrets)
        }
        self.world["items"][4]["title"] = "Garden"
        self.login("fine", "ana", GOOD)
        self.login("symbols", "ana", "$uNken{Harbor}Velvet")
        router = self.add(
            "net", "WIRELESS_ROUTER", value("wireless_password", "abc", "CONCEALED")
        )
        found = {f["item"]["id"]: f["severity"] for f in self.found("weak-password")}
        self.assertEqual(found, {**dict.fromkeys(bad, "high"), router: "low"})

    def test_short_password(self) -> None:
        item = self.login("plain", "ana", "k8Vz2qLw9")
        self.login("with-code", "ana", "m3Xc7rTn5")
        self.world["items"][-1]["fields"].append(
            value("otp", "otpauth://totp/x?secret=ABCDEFGHIJ", "OTP")
        )
        self.assertEqual(self.ids("short-password"), {item})

    def test_expiry(self) -> None:
        past = self.add(
            "t1",
            "API_CREDENTIAL",
            value("credential", "one-made-up", "CONCEALED"),
            value("expires", days(-1), "DATE"),
        )
        seconds = str(int(dt.datetime.now(dt.UTC).timestamp()) + 30 * 86400)
        soon = self.add(
            "t2",
            "API_CREDENTIAL",
            value("credential", "two-made-up", "CONCEALED"),
            value("expires", seconds, "DATE"),
        )
        card = self.add(
            "card",
            "CREDIT_CARD",
            value("expiry", "202001", "MONTH_YEAR", "expiry date"),
        )
        self.add(
            "person", "IDENTITY", value("birthdate", "1990-01-01", "DATE", "birth date")
        )
        self.assertEqual(
            {f["item"]["id"]: f["severity"] for f in self.found("expired")},
            {past: "high", card: "medium"},
        )
        self.assertEqual(self.ids("expires-soon"), {soon})
        self.assertEqual(self.ids("api-no-expiry"), set())

    def test_month_ends_on_its_last_day(self) -> None:
        self.assertEqual(
            audit.parse_date("202612", "MONTH_YEAR"), dt.date(2026, 12, 31)
        )
        self.assertEqual(
            audit.parse_date("2028/02", "MONTH_YEAR"), dt.date(2028, 2, 29)
        )
        self.assertIsNone(audit.parse_date("202613", "MONTH_YEAR"))

    def test_an_unknown_date_is_reported_as_not_checked(self) -> None:
        self.add(
            "t",
            "API_CREDENTIAL",
            value("credential", "made-up", "CONCEALED"),
            value("expires", "next May", "DATE"),
        )
        report = self.report(code=4)
        self.assertEqual(report["not_checked"][0]["what"], "its expiry date")
        self.assertNotIn("next May", json.dumps(report))

    def test_a_date_that_was_never_filled_in(self) -> None:
        token = self.add(
            "t",
            "API_CREDENTIAL",
            value("credential", "made-up", "CONCEALED"),
            value("expires", "43260", "DATE"),
        )
        self.add("c", "CREDIT_CARD", value("expiry", "0", "MONTH_YEAR", "expiry date"))
        report = self.report()
        self.assertEqual(report["not_checked"], [])
        self.assertEqual(self.ids("expired"), set())
        self.assertEqual(self.ids("api-no-expiry"), {token})

    def test_a_link_to_another_item_is_not_a_secret(self) -> None:
        self.add(
            "site",
            "LOGIN",
            value("r1", "abcdefghij2345klmnopqr6789", "REFERENCE", "Recovery Codes"),
        )
        self.assertEqual(self.ids("maybe-secret-in-text"), set())

    def test_api_no_expiry(self) -> None:
        item = self.add(
            "t1",
            "API_CREDENTIAL",
            value("credential", "made-up-1", "CONCEALED"),
            note("For the app."),
        )
        self.add(
            "t2",
            "API_CREDENTIAL",
            value("credential", "made-up-2", "CONCEALED"),
            note("Does not expire."),
        )
        self.assertEqual(self.ids("api-no-expiry"), {item})

    def test_copies(self) -> None:
        self.world["vaults"] = [WORK, HOME]
        twice = {
            self.login("shop", "ana", GOOD),
            self.login("shop again", "ana", GOOD, url="https://www.shop.example/in"),
        }
        vaults = {
            self.login("bank", "ana", GOOD + "b"),
            self.login("bank", "ana", GOOD + "b", vault=HOME),
        }
        differ = {
            self.login("forum", "ana", GOOD + "1"),
            self.login("forum 2", "ana", GOOD + "2", url="https://forum.example"),
        }
        self.login("forum 3", "bob", GOOD + "3", url="https://forum.example")
        self.assertEqual(self.ids("duplicate-item"), twice)
        self.assertEqual(self.ids("copy-in-vaults"), vaults)
        self.assertEqual(self.ids("same-login-different-password"), differ)
        self.assertEqual(self.ids("reused-password"), set())

    def test_copies_of_tokens_keys_and_notes(self) -> None:
        ids = set()
        for name in ("a", "b"):
            ids.add(
                self.add(
                    name + "1",
                    "API_CREDENTIAL",
                    value("credential", GITHUB_TOKEN, "CONCEALED"),
                )
            )
            ids.add(
                self.add(name + "2", "SSH_KEY", value("fingerprint", "SHA256:madeup"))
            )
            ids.add(self.add("same", "SECURE_NOTE", note("the same text")))
        self.assertEqual(self.ids("duplicate-item"), ids)
        self.assertEqual(self.ids("repeated-title"), set())

    def test_http_website(self) -> None:
        item = self.login("old", "ana", GOOD, url="http://old.example")
        for number, host in enumerate(
            ("192.168.1.1", "localhost:8080", "printer", "nas.local", "[fe80::1]")
        ):
            self.login(f"l{number}", "ana", f"{GOOD}{number}", url=f"http://{host}/")
        self.assertEqual(self.ids("http-website"), {item})

    def test_token_in_login(self) -> None:
        item = self.add("code host", "PASSWORD", password(GITHUB_TOKEN))
        self.assertEqual(self.ids("token-in-login"), {item})

    def test_key_file_attached(self) -> None:
        item = self.add(
            "host",
            "SERVER",
            value("h", "host"),
            files=[{"id": "f1", "name": "id_ed25519", "size": 400}],
        )
        self.add(
            "host 2",
            "SERVER",
            value("h", "host"),
            files=[{"id": "f2", "name": "id_ed25519.pub", "size": 90}],
        )
        self.assertEqual(self.ids("key-file-attached"), {item})

    def test_empty_and_partial_logins(self) -> None:
        empty = self.add("nothing", "LOGIN", user(""), password(""))
        no_password = self.add("passkey", "LOGIN", user("ana"), url="https://a.example")
        no_username = self.add("gate", "LOGIN", password(GOOD), url="https://b.example")
        no_website = self.add("app", "LOGIN", user("ana"), password(GOOD + "1"))
        self.add("file", "DOCUMENT")
        self.assertEqual(self.ids("empty-item"), {empty})
        self.assertEqual(self.ids("login-no-password"), {no_password})
        self.assertEqual(self.ids("login-no-username"), {no_username})
        self.assertEqual(self.ids("login-no-website"), {empty, no_website})

    def test_no_context(self) -> None:
        item = self.add("box", "SERVER", user("root"), password(GOOD))
        self.add(
            "box 2",
            "SERVER",
            user("root"),
            password(GOOD + "2"),
            value("url", "192.0.2.1", label="URL"),
        )
        self.assertEqual(self.ids("no-context"), {item})

    def test_titles(self) -> None:
        generic = {
            self.add("SSH  Key", "SECURE_NOTE", note("a")),
            self.add("Secure Note", "SECURE_NOTE", note("b")),
        }
        same = {
            self.add("Router", "SECURE_NOTE", note("c")),
            self.add("router", "SECURE_NOTE", note("d")),
        }
        self.assertEqual(self.ids("generic-title"), generic)
        self.assertEqual(self.ids("repeated-title"), same)

    def test_tag_variant(self) -> None:
        self.add("a", "SECURE_NOTE", note("a"), tags=["work"])
        self.add("b", "SECURE_NOTE", note("b"), tags=["work", "server"])
        item = self.add("c", "SECURE_NOTE", note("c"), tags=["Works"])
        self.add("d", "SECURE_NOTE", note("d"))
        self.assertEqual(self.ids("tag-variant"), {item})
        self.assertEqual(self.report()["vaults"][0]["untagged"], 1)

    def test_ssh_key_items_are_for_the_user(self) -> None:
        self.add("ssh key", "SSH_KEY", value("private_key", OPENSSH_KEY, "SSHKEY"))
        self.assertEqual({f["fixed_by"] for f in self.report()["findings"]}, {"user"})

    def test_a_named_value_in_a_title_or_tag_is_only_a_maybe(self) -> None:
        maybe = {
            self.add("Token: app-production", "SECURE_NOTE", note("a")),
            self.add("b", "SECURE_NOTE", note("b"), tags=["token:ci-deploy"]),
        }
        sure = self.add(f"token: {GITHUB_TOKEN}", "SECURE_NOTE", note("c"))
        found = {
            f["item"]["id"]: f["severity"] for f in self.found("secret-in-metadata")
        }
        self.assertEqual(found, {**dict.fromkeys(maybe, "medium"), sure: "high"})

    def test_more_secrets_in_text(self) -> None:
        maybe = {
            self.add(
                "n1", "SECURE_NOTE", note(f"aws_secret_access_key = {AWS_SECRET}")
            ),
            self.add(
                "n2",
                "SERVER",
                value("h", "host"),
                value("s", AWS_SECRET, label="secret access key"),
            ),
            self.add("n3", "SECURE_NOTE", note("DB_PASS=Gh7kd82m")),
            self.add("n4", "SECURE_NOTE", note("pw: hunter22")),
            self.add(
                "n5", "SECURE_NOTE", note("Recovery codes:\n4f8k-29dj\n8d2m-77qp")
            ),
        }
        sure = self.add("n6", "SECURE_NOTE", note(f"post to {SLACK_WEBHOOK}"))
        self.add("n7", "SECURE_NOTE", note("The recovery codes are in the safe."))
        self.add("n8", "SECURE_NOTE", note("Compass: north-3, bypass=level-42"))
        self.assertEqual(self.ids("maybe-secret-in-text"), maybe)
        self.assertEqual(self.ids("secret-in-text"), {sure})

    def test_a_public_certificate_is_not_a_secret(self) -> None:
        line = (RANDOM_WORD * 3)[:64]
        block = (
            f"-----BEGIN CERTIFICATE-----\n{line}\n{line}\n-----END CERTIFICATE-----"
        )
        self.add("public", "SECURE_NOTE", note(block))
        both = self.add("both", "SECURE_NOTE", note(f"{block}\n{RANDOM_WORD}"))
        self.assertEqual(self.ids("maybe-secret-in-text"), {both})

    def test_reuse_compares_all_websites(self) -> None:
        pair = {
            self.login(
                "a", "ana", GOOD, url=["https://one.example", "https://two.example"]
            ),
            self.login("b", "ana", GOOD, url="https://two.example"),
        }
        self.assertEqual(self.ids("reused-password"), set())
        self.assertEqual(self.ids("duplicate-item"), pair)

    def test_a_copy_with_less_information_is_a_copy(self) -> None:
        self.world["vaults"] = [WORK, HOME]
        twice = {
            self.login("Shop", "ana", GOOD, url="https://shop.example"),
            self.login("Shop old", "", GOOD, url="https://shop.example"),
        }
        vaults = {
            self.add("Wiki", "LOGIN", password(GOOD + "w"), url="https://wiki.example"),
            self.add("Wiki", "PASSWORD", password(GOOD + "w"), vault=HOME),
        }
        self.assertEqual(self.ids("reused-password"), set())
        self.assertEqual(self.ids("duplicate-item"), twice)
        self.assertEqual(self.ids("copy-in-vaults"), vaults)

    def test_an_empty_username_does_not_join_two_people(self) -> None:
        ids = {
            self.login(f"shop {name}", name, GOOD, url="https://shop.example")
            for name in ("ana", "", "bob")
        }
        self.assertEqual(self.ids("reused-password"), ids)
        self.assertEqual(self.ids("duplicate-item"), set())

    def test_reuse_below_a_shared_suffix(self) -> None:
        hosts = (
            ("tax.gob.es", "health.gob.es"),
            ("blog-a.herokuapp.com", "store-b.herokuapp.com"),
        )
        ids = {
            self.login(host, "ana", f"{GOOD}{n}", url=f"https://{host}")
            for n, pair in enumerate(hosts)
            for host in pair
        }
        self.assertEqual(self.ids("reused-password"), ids)

    def test_overlapping_copies_are_one_group(self) -> None:
        one, two = "https://ova.example", "https://ovb.example"
        ids = {
            self.login("a", "ana", GOOD, url=[one, two]),
            self.login("b", "ana", GOOD, url=one),
            self.login("c", "ana", GOOD, url=two),
        }
        found = self.found("duplicate-item")
        self.assertEqual({f["item"]["id"] for f in found}, ids)
        self.assertEqual(len(found), 3)
        self.assertEqual({f["group"] for f in found}, {1})

    def test_the_same_card_twice(self) -> None:
        ids = {
            self.add("Visa", "CREDIT_CARD", value("ccnum", "4000000000000002")),
            self.add("Visa card", "CREDIT_CARD", value("ccnum", "4000 0000 0000 0002")),
        }
        self.assertEqual(self.ids("duplicate-item"), ids)

    def test_a_login_without_a_password_has_no_other_password(self) -> None:
        self.login("forum", "ana", GOOD)
        self.add("forum passkey", "LOGIN", user("ana"), url="https://forum.example")
        self.assertEqual(self.ids("same-login-different-password"), set())

    def test_two_devices_at_one_private_address(self) -> None:
        url = "http://192.168.1.1"
        self.login("Router flat", "admin", GOOD + "1", url=url)
        self.login("Router office", "admin", GOOD + "2", url=url)
        self.assertEqual(self.ids("same-login-different-password"), set())
        same = {
            self.login("Switch", "root", GOOD + "3", url=url),
            self.login("Switch", "root", GOOD + "4", url=url),
        }
        self.assertEqual(self.ids("same-login-different-password"), same)

    def test_an_archived_item_is_not_a_duplicate(self) -> None:
        self.login("shop", "ana", GOOD)
        old = self.login("shop", "ana", GOOD, archived=True)
        weak = self.login("old", "ana", "abc", archived=True)
        report = self.report("--include-archive")
        found = {f["check"] for f in report["findings"]}
        self.assertFalse(found & {"duplicate-item", "repeated-title"})
        self.assertEqual(
            {f["item"]["id"]: f["item"]["archived"] for f in report["findings"]},
            {weak: True},
        )
        self.assertIn(
            f"{weak}  Work / old (Login, archived)",
            self.start("--include-archive").stdout,
        )
        self.assertNotIn(old, json.dumps(report))

    def test_guessable_passwords(self) -> None:
        secrets = (
            "123123123123",
            "passwordpassword",
            "Password1234567",
            "12345678910",
            "xxxxxxxx",
        )
        bad = {self.login(f"g{n}", "ana", s) for n, s in enumerate(secrets)}
        self.login("reference", "ana", "op://Work/app/password")
        self.login("long", "ana", "password-83!91#07$42%66&18")
        self.assertEqual(self.ids("weak-password"), bad)

    def test_a_password_that_starts_like_a_variable(self) -> None:
        ids = {self.login(f"v{n}", "ana", "$sunkenharborvelvet") for n in range(2)}
        self.assertEqual(self.ids("reused-password"), ids)

    def test_a_password_field_that_the_user_added(self) -> None:
        item = self.add(
            "box",
            "SERVER",
            value("h", "host"),
            value("k3j4", "abc", "CONCEALED", "admin password"),
            value("k3j5", "12345", "OTP", "one-time password"),
        )
        found = self.found("weak-password")
        self.assertEqual([f["item"]["id"] for f in found], [item])
        self.assertEqual(found[0]["fields"], ["admin password"])

    def test_expiry_in_a_text_field(self) -> None:
        def token(title: str, expires: str) -> str:
            return self.add(
                title,
                "API_CREDENTIAL",
                value("credential", f"made-up-{title}", "CONCEALED"),
                value("x", expires, label="expires"),
            )

        past = token("t1", "2020-01-01")
        token("t2", "never")
        token("t3", "2020-01-01 to some day")
        report = self.report()
        self.assertEqual(
            {f["item"]["id"] for f in report["findings"] if f["check"] == "expired"},
            {past},
        )
        self.assertEqual(self.ids("api-no-expiry"), set())

    def test_api_credential_empty(self) -> None:
        item = self.add(
            "token of app",
            "API_CREDENTIAL",
            user("ana"),
            value("credential", "", "CONCEALED"),
            value("expires", days(400), "DATE"),
            note("For the app."),
        )
        self.assertEqual(self.ids("api-credential-empty"), {item})

    def test_different_tags_are_not_spellings(self) -> None:
        for number, tag in enumerate(("c", "c#", "c++", "new", "news")):
            self.add(f"n{number}", "SECURE_NOTE", note(str(number)), tags=[tag])
        self.assertEqual(self.ids("tag-variant"), set())
        self.add("x", "SECURE_NOTE", note("x"), tags=["web site"])
        self.add("y", "SECURE_NOTE", note("y"), tags=["Web-Sites"])
        self.assertEqual(len(self.ids("tag-variant")), 1)

    def test_ipv6_website(self) -> None:
        self.login("local", "ana", GOOD, url="http://[::1]:8080/")
        public = self.login("far", "ana", GOOD + "1", url="http://[2606:4700::1]:8080/")
        self.assertEqual(self.ids("http-website"), {public})

    def test_every_check_has_a_test(self) -> None:
        source = Path(__file__).read_text()
        for check in audit.CHECKS:
            self.assertRegex(source, rf'(ids|found)\("{check}"')


class NoLeak(AuditCase):
    def plant(self) -> list[str]:
        """Fill every place with a secret, and return the words that may not appear."""
        self.world["vaults"] = [WORK, HOME]
        title_secret = "Zx9#mQ2!vL7p"
        secrets = [
            GITHUB_TOKEN,
            "MADEUPKEYBODYone",
            RANDOM_WORD,
            title_secret,
            "Plum-Orchard-77-dusk",
            "planted-note-text",
            "planted-text-value",
            "planted-history",
            "planted-formats",
            "planted-error-text",
            "planted-user",
            "planted-host",
            "JBSWY3DPEHPK3PXP",
            "glasshouse42",
            "Tr0mbone",
            "marigold",
            "plantedtag",
        ]
        self.login(
            "Plum-Orchard-77-dusk",
            "planted-user",
            "Plum-Orchard-77-dusk",
            url="http://planted-host.example",
        )
        self.login(
            "other",
            "planted-user",
            "Plum-Orchard-77-dusk",
            url="https://bob:Tr0mbone@planted-host.example",
        )
        self.login(
            "other",
            "planted-user",
            "glasshouse42",
            url="https://planted-host.example",
            vault=HOME,
        )
        self.login("marigold", "x", "marigold", tags=["plantedtag", "PlantedTag"])
        self.login(f"shared {title_secret}", "y", "abc", tags=[GITHUB_TOKEN])
        self.add(
            "app",
            "API_CREDENTIAL",
            value("credential", RANDOM_WORD, "CONCEALED"),
            value(
                "one", "planted-text-value", label=GITHUB_TOKEN, section=GITHUB_TOKEN
            ),
            value("two", "password: glasshouse42", label="glasshouse42"),
            value("otp", "otpauth://totp/x?secret=JBSWY3DPEHPK3PXP", "OTP"),
            value("three", "otpauth://totp/x?secret=JBSWY3DPEHPK3PXP", label="seed"),
            value("expires", "planted-text-value", "DATE"),
            note(f"planted-note-text {GITHUB_TOKEN}"),
            password_details={"history": ["planted-history"]},
        )
        self.add(
            "key",
            "SECURE_NOTE",
            note(f"planted-note-text {OPENSSH_KEY}"),
            files=[{"name": "id_rsa"}],
        )
        ssh = value("private_key", OPENSSH_KEY, "SSHKEY")
        ssh["ssh_formats"] = {"openssh": {"value": "planted-formats"}}
        self.add("host", "SSH_KEY", ssh)
        broken = self.add("broken", "LOGIN")
        self.world["items"][-1]["fields"] = "planted-text-value"
        self.assertTrue(broken)
        return secrets

    def check_output(
        self, done: subprocess.CompletedProcess[str], secrets: list[str]
    ) -> None:
        output = (done.stdout + done.stderr).casefold()
        for secret in secrets:
            self.assertNotIn(secret.casefold(), output)
        self.assertNotIn("traceback", output)

    def test_no_secret_in_any_mode(self) -> None:
        secrets = self.plant()
        for arguments in (
            [],
            ["--json"],
            ["--include-archive"],
            ["--checks", "weak-password"],
            ["--vault", "Home"],
        ):
            with self.subTest(arguments):
                done = self.start(*arguments, OP_DEBUG="true", PYTHONDEVMODE="1")
                self.assertIn(done.returncode, (0, 4), done.stderr)
                self.check_output(done, secrets)

    def test_no_known_form_in_metadata_mode(self) -> None:
        # Without the values of the fields, a title can be judged by its form only.
        self.plant()
        done = self.start("--metadata-only")
        self.check_output(
            done,
            [
                GITHUB_TOKEN,
                "Zx9#mQ2!vL7p",
                "Tr0mbone",
                "planted-user",
                "planted-host",
                "plantedtag",
            ],
        )

    def test_no_secret_on_failures(self) -> None:
        # When the fields were not read, a title that is an ordinary word cannot be known as a password.
        titles = {"Plum-Orchard-77-dusk", "marigold"}
        secrets = [secret for secret in self.plant() if secret not in titles]
        half = json.dumps(self.world["items"][5])[:-40]
        for step in ("vaults", "items", "details"):
            for text in (
                "planted-error-text",
                "authorization timeout planted-error-text",
                "429 planted-error-text",
            ):
                for arguments in ([], ["--json"]):
                    with self.subTest(step=step, text=text, arguments=arguments):
                        self.world["fail"] = {step: {"text": text, "stdout": half}}
                        done = self.start(*arguments)
                        self.assertIn(done.returncode, (3, 4))
                        self.check_output(done, secrets)

    def check_hidden(self, *words: str) -> None:
        for arguments in ([], ["--json"]):
            done = self.start(*arguments)
            self.assertEqual(done.returncode, 0, done.stderr)
            self.check_output(done, list(words))
            self.assertIn(audit.REDACTED, done.stdout)

    def test_a_title_that_repeats_the_password_in_another_form(self) -> None:
        for title, secret in (
            ("hunter-Falls", "hunter-Falls\n"),
            ("hunter-Falls", "hunter-Falls "),
            ("hunter\nFalls", "hunter\nFalls"),
            ("sen\u0303ori\u0301tafalls", "se\u00f1or\u00edtafalls"),
            ("correct-horse-battery", "correct-horse-battery-staple"),
            ("door 739", "739"),
        ):
            with self.subTest(title):
                self.world["items"] = []
                self.add(title, "LOGIN", password(secret))
                self.check_hidden(title, title.replace("\n", " "))

    def test_a_short_password_in_other_names(self) -> None:
        self.world["vaults"] = [WORK, {"id": "vaulttwo", "name": "hunter2"}]
        self.add("b", "LOGIN", password("hunter2"))
        self.add("old hunter2 login", "LOGIN")
        self.add("c", "LOGIN", vault={"id": "vaulttwo", "name": "hunter2"})
        self.add("d", "SECURE_NOTE", value("x", GITHUB_TOKEN, label="hunter2"))
        self.check_hidden("hunter2")

    def test_a_short_password_hides_only_whole_words_elsewhere(self) -> None:
        self.add("b", "LOGIN", password("lamp"))
        self.add("lampshade", "LOGIN")
        self.assertIn("lampshade", self.start().stdout)

    def test_a_title_that_repeats_a_secret_from_a_text_field(self) -> None:
        for title, field, word in (
            ("site bluefalls9", note("password: bluefalls9"), "bluefalls9"),
            ("site bluehorse", note("password: bluehorse"), "bluehorse"),
            (
                "app Sunny-horse",
                value("p", "Sunny-horse", label="password"),
                "sunny-horse",
            ),
            (
                "visa 4111111111111111",
                value("ccnum", "4111111111111111", "CREDIT_CARD_NUMBER"),
                "4111111111111111",
            ),
            (
                "JBSWYDPEHPKPXPAA",
                value("o", "otpauth://totp/a?secret=JBSWYDPEHPKPXPAA", "OTP"),
                "JBSWYDPEHPKPXPAA",
            ),
            (
                "jbsw y3dp ehpk 3pxp",
                value("o", "otpauth://totp/a?secret=JBSWY3DPEHPK3PXP", "OTP"),
                "jbsw y3dp",
            ),
        ):
            with self.subTest(title):
                self.world["items"] = []
                self.add(title, "SERVER", field)
                self.add(title, "SERVER", field)
                self.check_hidden(word)

    def test_names_of_a_service_stay_visible(self) -> None:
        self.add(
            "Shop.example",
            "LOGIN",
            value(
                "o", "otpauth://totp/Shop.example:ana?secret=JBSWY3DPEHPK3PXP", "OTP"
            ),
        )
        self.add("old private key", "SECURE_NOTE", note(OPENSSH_KEY))
        self.add("private key", "SSH_KEY", value("private_key", OPENSSH_KEY, "SSHKEY"))
        output = self.start().stdout
        for title in ("Shop.example", "old private key", "/ private key"):
            self.assertIn(title, output)

    def test_titles_that_name_a_secret_are_hidden(self) -> None:
        for title in (
            "wifi password: correcthorse",
            "router password: bluehorse",
            "token: abcdefghijklmnop",
            "api_key=abcdefgh",
            "pass: Hunter2024",
            "pw=bluefalls9",
            "secret bluefalls9",
            "PIN 4711",
            "https://x.example/?key=Ab12cd34ef",
            "https://x.example/?sig=abcdefabcdefabcdefab",
            "https://u:pw@h.example",
            "https://bluefalls9@h.example",
            f"aws {AWS_SECRET}",
            "visa 4111 1111 1111 1111",
        ):
            self.assertTrue(audit.unsafe_to_show(title), title)
        for title in (
            "app - deploy token",
            "SSH key host01",
            "Wifi password",
            "https://shop.example/login",
            "Pinterest 2024",
            "Passport 2031",
        ):
            self.assertFalse(audit.unsafe_to_show(title), title)

    def test_the_order_does_not_tell_a_hidden_title(self) -> None:
        first = self.add("huntera", "LOGIN")
        hidden = self.add("hunterb", "LOGIN", password("hunterb"))
        last = self.add("hunterc", "LOGIN")
        order = [f["item"]["id"] for f in self.found("login-no-website")]
        self.assertEqual(order, [hidden, first, last])

    def test_a_closed_pipe(self) -> None:
        for number in range(1500):
            self.add(f"n{number}", "LOGIN")
        self.start("--metadata-only")
        for arguments in ([], ["--json"]):
            with subprocess.Popen(
                [sys.executable, str(AUDIT), "--metadata-only", *arguments],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                env={"PATH": str(self.bin), "HOME": str(self.bin)},
            ) as process:
                assert process.stdout and process.stderr
                process.stdout.close()
                self.assertEqual(process.stderr.read(), b"reading vault 1 of 1\n")
            self.assertEqual(process.returncode, 141)

    def test_a_long_note_is_fast(self) -> None:
        for text in (
            "a",
            "Ab3",
            "otpauth://",
            "-eyJabcdefghijk",
            "-----BEGIN CERTIFICATE-----",
        ):
            self.add(text[:3], "SECURE_NOTE", note(text * (80_000 // len(text))))
        start = time.monotonic()
        self.assertEqual(self.start().returncode, 0)
        self.assertLess(time.monotonic() - start, 5)

    def test_a_bug_prints_no_value(self) -> None:
        with (
            mock.patch.object(
                audit, "main", side_effect=ValueError("planted-error-text")
            ),
            mock.patch("sys.stderr") as stderr,
        ):
            self.assertEqual(audit.safe_main(), 5)
        printed = "".join(str(call.args) for call in stderr.write.call_args_list)
        self.assertIn("ValueError", printed)
        self.assertNotIn("planted", printed)

    def test_a_check_that_breaks_names_only_the_item(self) -> None:
        review = audit.Audit(set(audit.CHECKS), dt.date(2027, 1, 2))
        item = audit.Item(
            "item1", audit.Vault("v", "Work"), "shop", "LOGIN", [], [], []
        )
        review.items = [item]
        with mock.patch.object(
            audit.Audit, "check_texts", side_effect=ValueError("planted-error-text")
        ):
            item.fields = [
                audit.Field(
                    "password", "password", "CONCEALED", "PASSWORD", "glasshouse42", ""
                )
            ]
            review.run()
        report = json.dumps(audit.build_report(review, [item.vault], True))
        self.assertIn("unexpected form", report)
        self.assertNotIn("planted", report)
        self.assertNotIn("glasshouse42", report + repr(item) + repr(item.fields))

    def test_a_title_cannot_control_the_terminal(self) -> None:
        self.login("a\x1b[2J\nHIGH", "ana", GOOD, url="https://a.example", tags=[])
        self.world["items"][0]["urls"] = []
        done = self.start()
        self.assertNotIn("\x1b", done.stdout)
        self.assertNotIn("\nHIGH", done.stdout)


class Reading(AuditCase):
    def fill(self, count: int, vault: dict[str, str] = WORK) -> list[str]:
        return [
            self.login(
                f"{vault['name']}{n}",
                "ana",
                f"{GOOD}-{vault['name']}{n}",
                url=f"https://s{n}.{vault['name']}.example",
                vault=vault,
            )
            for n in range(count)
        ]

    def test_two_calls_for_each_vault(self) -> None:
        self.world["vaults"] = [WORK, HOME]
        self.fill(30)
        self.fill(3, HOME)
        for self.world["as_list"] in (False, True):
            report = self.report()
            self.assertEqual([v["read_in_full"] for v in report["vaults"]], [30, 3])
            self.assertEqual(len(self.calls()), 5)

    def test_metadata_mode_never_reads_an_item(self) -> None:
        self.fill(3)
        for arguments in (
            ["--metadata-only"],
            ["--checks", "generic-title,tag-variant"],
        ):
            report = self.report(*arguments)
            self.assertFalse(report["details_read"])
            self.assertEqual(
                [c["arguments"][:2] for c in self.calls()],
                [["vault", "list"], ["item", "list"]],
            )

    def test_locked_app(self) -> None:
        self.fill(2)
        for text in (
            "authorization timeout",
            "You are not currently signed in.",
            "authorization prompt dismissed",
        ):
            self.world["fail"] = {"vaults": {"text": text}}
            done = self.start()
            self.assertEqual(done.returncode, 3)
            self.assertIn("unlock the app", done.stderr)
            self.assertEqual(done.stdout, "")
            self.assertEqual(len(self.calls()), 1)

    def test_lock_in_the_middle_stops_and_names_what_is_missing(self) -> None:
        self.world["vaults"] = [WORK, HOME]
        ids = self.fill(2)
        self.fill(2, HOME)
        self.world["fail"] = {"details": {"text": "authorization timeout"}}
        report = self.report(code=4)
        self.assertFalse(report["complete"])
        self.assertEqual(
            {e["item"]["id"] for e in report["not_checked"] if e["item"]}, set(ids)
        )
        self.assertIn(
            ("Home", None), [(e["vault"], e["item"]) for e in report["not_checked"]]
        )
        self.assertEqual(len(self.calls()), 3)
        done = self.start()
        self.assertIn("INCOMPLETE", done.stdout)
        self.assertIn(ids[0], done.stdout.split("Not checked")[-1])

    def test_rate_limit_stops_at_once(self) -> None:
        self.fill(4)
        self.world["fail"] = {
            "details": {"text": "(429) Too Many Requests: retry in 59 minutes"}
        }
        self.assertIn("rate limit", self.report(code=4)["not_checked"][0]["reason"])
        self.assertEqual(len(self.calls()), 3)

    def test_one_unreadable_item_does_not_hide_the_others(self) -> None:
        ids = self.fill(40)
        for kind in ("abort", "skip"):
            self.world["unreadable"] = {ids[17]: kind}
            report = self.report(code=4)
            self.assertEqual(
                [e["item"]["id"] for e in report["not_checked"]], [ids[17]]
            )
            self.assertEqual(report["vaults"][0]["read_in_full"], 39)

    def test_reads_are_limited_when_nothing_works(self) -> None:
        ids = self.fill(60)
        self.world["unreadable"] = dict.fromkeys(ids, "abort")
        report = self.report(code=4)
        self.assertEqual(len(report["not_checked"]), 60)
        self.assertLessEqual(len(self.calls()), 2 + audit.READS_PER_VAULT)

    def test_a_vault_that_cannot_be_listed(self) -> None:
        self.world["vaults"] = [WORK, HOME]
        self.fill(1)
        self.world["fail"] = {"items": {"text": "no permission", "vault": HOME["id"]}}
        report = self.report(code=4)
        self.assertEqual(report["not_checked"][0]["vault"], "Home")
        self.assertEqual(report["vaults"][0]["read_in_full"], 1)

    def test_timeout(self) -> None:
        self.fill(1)
        self.world["fail"] = {"details": {"text": "x", "sleep": 20}}
        self.assertIn(
            "--timeout",
            self.report("--timeout", "3", code=4)["not_checked"][0]["reason"],
        )

    def test_output_that_is_not_json(self) -> None:
        self.world["vaults"] = "glasshouse42"
        self.assertEqual(self.start().returncode, 3)

    def test_an_empty_answer_is_not_an_empty_vault(self) -> None:
        self.login("shop", "ana", "abc")
        self.world["fail"] = {"items": {"text": "", "silent": True}}
        self.assertEqual(self.start().returncode, 3)
        self.world["fail"] = {}
        self.world["items"] = []
        self.assertEqual(self.start().returncode, 0)

    def test_an_item_has_what_a_plan_needs(self) -> None:
        self.add("a", "LOGIN", updated_at="2026-12-30T10:20:30Z")
        self.add("b", "LOGIN", updated_at="glasshouse42")
        found = {f["item"]["title"]: f["item"] for f in self.found("login-no-website")}
        self.assertEqual(found["a"]["updated_at"], "2026-12-30T10:20:30Z")
        self.assertEqual(found["a"]["vault_id"], WORK["id"])
        self.assertEqual(found["b"]["updated_at"], "")

    def test_no_op(self) -> None:
        (self.bin / "world.json").write_text("{}")
        done = subprocess.run(
            [sys.executable, str(AUDIT)],
            capture_output=True,
            text=True,
            env={"PATH": "/nonexistent"},
            check=False,
        )
        self.assertEqual(done.returncode, 3)
        self.assertIn("not found", done.stderr)

    def test_choose_vaults(self) -> None:
        self.world["vaults"] = [
            WORK,
            HOME,
            {"id": "vaulttwo", "name": "Two"},
            {"id": "vaultzwei", "name": "Two"},
        ]
        self.fill(1)
        self.fill(1, HOME)
        self.assertEqual(
            [v["vault"] for v in self.report("--vault", "home")["vaults"]], ["Home"]
        )
        self.assertEqual(
            len(self.report("--vault", "Work", "--vault", HOME["id"])["vaults"]), 2
        )
        for name in ("Nowhere", "Two"):
            self.assertEqual(self.start("--vault", name).returncode, 2)

    def test_archived_items_only_when_asked(self) -> None:
        self.fill(1)
        self.login("old", "ana", GOOD, archived=True)
        done = self.start("--json", OP_INCLUDE_ARCHIVE="true")
        self.assertEqual(json.loads(done.stdout)["vaults"][0]["items"], 1)
        self.assertEqual({c["archive"] for c in self.calls()}, {None})
        self.assertEqual(self.report("--include-archive")["vaults"][0]["items"], 2)

    def test_select_checks(self) -> None:
        self.add("token", "LOGIN", password("abc"))
        self.assertEqual(
            {f["check"] for f in self.report("--checks", "weak-password")["findings"]},
            {"weak-password"},
        )
        skipped = {
            f["check"]
            for f in self.report("--skip", "weak-password,generic-title")["findings"]
        }
        self.assertEqual(skipped, {"login-no-username", "login-no-website"})
        self.assertEqual(self.start("--checks", "no-such-check").returncode, 2)
        listed = self.start("--list-checks")
        self.assertEqual(len(listed.stdout.splitlines()), len(audit.CHECKS))
        self.assertEqual(self.calls(), [])


class ReadOnly(AuditCase):
    def test_only_read_commands_and_no_secret_in_arguments(self) -> None:
        self.world["vaults"] = [WORK, HOME]
        self.login("shop", "ana", "abc")
        self.login("shop", "ana", "abc", vault=HOME)
        allowed = {("vault", "list"), ("item", "list"), ("item", "get")}
        for arguments in (
            [],
            ["--include-archive"],
            ["--metadata-only"],
            ["--json", "--vault", "Work"],
        ):
            self.start(*arguments)
            for call in self.calls():
                self.assertIn(tuple(call["arguments"][:2]), allowed)
                for extra in call["arguments"][2:]:
                    self.assertRegex(
                        extra, r"^(-|--format=json|--include-archive|--vault=\w+)$"
                    )
                self.assertNotIn("abc", call["stdin"])

    def test_the_table_of_commands_is_fixed(self) -> None:
        self.assertEqual(
            audit.READS,
            {
                "vaults": ("vault", "list"),
                "items": ("item", "list"),
                "details": ("item", "get", "-"),
            },
        )

    def test_another_command_never_starts(self) -> None:
        with (
            mock.patch.object(audit.subprocess, "run") as run,
            mock.patch.dict(os.environ, {"PATH": str(self.bin)}),
        ):
            for name in ("item edit", "delete", "item"):
                with self.assertRaises(KeyError):
                    audit.run_op(name)
            for vault in ("--reveal", "a b", "x;y"):
                with self.assertRaises(audit.OpError):
                    audit.run_op("items", vault=vault)
        run.assert_not_called()

    def test_one_function_starts_programs_and_nothing_writes(self) -> None:
        tree = ast.parse(AUDIT.read_text())
        runner = next(
            n
            for n in tree.body
            if isinstance(n, ast.FunctionDef) and n.name == "run_op"
        )
        inside = {id(n) for n in ast.walk(runner)}
        banned = {
            "open",
            "write",
            "write_text",
            "write_bytes",
            "system",
            "popen",
            "Popen",
            "eval",
            "exec",
            "socket",
        }
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == "subprocess":
                self.assertIn(id(node), inside)
            if isinstance(node, ast.Call):
                name = getattr(node.func, "id", getattr(node.func, "attr", ""))
                self.assertNotIn(name, banned)
        modules = {
            a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names
        }
        self.assertFalse(
            modules
            & {
                "socket",
                "urllib.request",
                "http.client",
                "tempfile",
                "logging",
                "pickle",
            }
        )


if __name__ == "__main__":
    unittest.main()
