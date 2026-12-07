"""Unit tests for scripts/sopslib.py of the skill `sops-secrets`, plus the helpers the scripts test imports.

Expected values come from outside the code under test: BIP-173 Bech32 vectors, the age v1.4.0 stanza table
(internal/inspect/inspect.go), the design rule for key groups (element threshold-1 of the ascending group
tiers), sops 3.13.3 behaviour measured on throwaway keys, and stderr recorded from real sops runs
(fixtures/sops-stderr/, HOME shown as <HOME>). Missing tools: skip, but FAIL under SOPS_SECRETS_REQUIRE_TOOLS=1.
Skill dir override: SOPS_SKILL_DIR.
"""
import base64
import contextlib
import dataclasses
import datetime
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
SKILL = Path(os.environ.get("SOPS_SKILL_DIR") or HERE.parent / "_files" / "skills" / "sops-secrets")
SCRIPTS = SKILL / "scripts"
FIXTURES = HERE / "fixtures" / "sops-stderr"
REQUIRE = os.environ.get("SOPS_SECRETS_REQUIRE_TOOLS") == "1"
SENTINEL = "zq-sentinel-7f3a9c-do-not-leak"
sys.path.insert(0, str(SCRIPTS))
import sopslib as L  # noqa: E402


def need(*tools):
    """Skip when a tool is missing, fail when the check requires tools."""
    missing = [t for t in tools if not shutil.which(t)]
    if missing and REQUIRE:
        raise AssertionError(f"required tools missing: {missing}")
    if missing:
        raise unittest.SkipTest(f"tools missing: {missing}")


def leak_forms(secret=SENTINEL):
    """Every form of the secret that must never appear in an output: raw, base64, hex hash prefixes (both cases)."""
    forms = {secret, base64.b64encode(secret.encode()).decode(), base64.urlsafe_b64encode(secret.encode()).decode().rstrip("=")}
    for raw in (secret, json.dumps(secret)):
        for h in (hashlib.sha256, hashlib.sha512):
            d = h(raw.encode()).hexdigest()[:16]
            forms |= {d, d.upper()}
    return forms


class Sandbox:
    """Throwaway repo, HOME, TMPDIR and age keys. Children get a minimal environment: PATH to the tools, HOME,
    TMPDIR, git identity. No SOPS_* variable: identities sit in sops' default key file below HOME."""

    def __init__(self, git=True):
        self.tmp = Path(tempfile.mkdtemp(prefix="sopstest-")).resolve()
        self.repo, self.home, self.tdir = self.tmp / "repo", self.tmp / "home", self.tmp / "tmp"
        for d in (self.repo, self.home, self.tdir):
            d.mkdir()
        self.keyfile = self.home / ("Library/Application Support" if sys.platform == "darwin" else ".config") / "sops/age/keys.txt"
        self.keyfile.parent.mkdir(parents=True)
        self.n = 0
        if git:
            self.git("init", "-q", "-b", "main")

    def cleanup(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def env(self, **extra):
        dirs = [os.path.dirname(p) for p in (shutil.which(t) for t in ("sops", "age-keygen", "git", "ssh-keygen")) if p]
        e = {"PATH": ":".join(dict.fromkeys(dirs)) + ":/usr/bin:/bin", "HOME": str(self.home), "TMPDIR": str(self.tdir),
             "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_TERMINAL_PROMPT": "0",
             "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
        e.update(extra)
        return e

    def run(self, argv, stdin=None, check=True, cwd=None, **kw):
        p = subprocess.run([str(a) for a in argv], input=stdin, capture_output=True, text=True, env=self.env(**kw), cwd=cwd or self.repo,
                           timeout=180, stdin=None if stdin is not None else subprocess.DEVNULL)
        if check and p.returncode:
            raise AssertionError(f"{argv[:3]} failed with {p.returncode}")  # stderr withheld on purpose
        return p

    def git(self, *a, **kw):
        return self.run(["git", *a], **kw)

    def commit(self, msg="c"):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD").stdout.strip()

    def keygen(self, pq=False):
        """New identity appended to the default key file; returns the public recipient string."""
        self.n += 1
        kf = self.tmp / f"key{self.n}.txt"
        self.run(["age-keygen", *(["-pq"] if pq else []), "-o", kf])
        with open(self.keyfile, "a") as f:
            f.write(kf.read_text())
        return self.run(["age-keygen", "-y", kf]).stdout.strip()

    def config(self, groups, regex=r".*\.enc\.yaml$", threshold=None, extra_rules=""):
        """Write .sops.yaml: one rule; one group = `age: R,R`, several groups = key_groups."""
        t = [f"creation_rules:\n{extra_rules}  - path_regex: {regex}"]
        if len(groups) == 1 and not threshold:
            t.append("    age: " + ",".join(groups[0]))
        else:
            t.append("    key_groups:")
            for g in groups:
                t.append("      - age:" + "".join(f"\n          - {r}" for r in g))
            t.append(f"    shamir_threshold: {threshold or len(groups)}")
        (self.repo / ".sops.yaml").write_text("\n".join(t) + "\n")

    def encrypt(self, rel, data):
        """Create a sops file from a plain dict, per the current .sops.yaml."""
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        out = self.run(["sops", "encrypt", "--filename-override", rel], stdin=json.dumps(data)).stdout
        p.write_text(out)
        return p

    def sops(self, *args, **kw):
        return self.run(["sops", *args], **kw)

    def decrypt(self, rel):
        return json.loads(self.sops("decrypt", "--output-type", "json", rel).stdout)


# ---- Bech32 encoder written from BIP-173, independent of sopslib
_CH = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_G = [0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3]


def _pm(vals):
    chk = 1
    for v in vals:
        top = chk >> 25
        chk = (chk & 0x1FFFFFF) << 5 ^ v
        for i in range(5):
            chk ^= _G[i] if (top >> i) & 1 else 0
    return chk


def b32enc(hrp, data):
    five, acc, bits = [], 0, 0
    for b in data:
        acc, bits = (acc << 8) | b, bits + 8
        while bits >= 5:
            bits -= 5
            five.append((acc >> bits) & 31)
    if bits:
        five.append((acc << (5 - bits)) & 31)
    chk = _pm([ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp] + five + [0] * 6) ^ 1
    return hrp + "1" + "".join(_CH[x] for x in five + [(chk >> 5 * (5 - i)) & 31 for i in range(6)])


def fake(hrp, n):
    return b32enc(hrp, bytes((i * 7 + 3) % 256 for i in range(n)))


def ssh_blob(typ, *parts):
    def s(b):
        return len(b).to_bytes(4, "big") + b
    return typ + " " + base64.b64encode(s(typ.encode()) + b"".join(s(p) for p in parts)).decode()


def rsa(bits):
    return ssh_blob("ssh-rsa", b"\x01\x00\x01", ((1 << (bits - 1)) | 1).to_bytes((bits + 8) // 8, "big"))


ED = ssh_blob("ssh-ed25519", bytes(32))
X25519, PQ, TAGPQ = fake("age", 32), fake("age1pq", 1216), fake("age1tagpq", 1249)


def armor_age(*types):
    raw = b"age-encryption.org/v1\n" + b"".join(b"-> %s a\nAAAA\n" % t.encode() for t in types) + b"--- AAAA\nxx"
    b = base64.b64encode(raw).decode()
    return "-----BEGIN AGE ENCRYPTED FILE-----\n" + "\n".join(b[i:i + 64] for i in range(0, len(b), 64)) + "\n-----END AGE ENCRYPTED FILE-----\n"


def sops_yaml(recipients, extra_leaf="b: plain-value-" + SENTINEL):
    """A minimal sops file text: recipients are (string, stanza types) pairs."""
    ents = ""
    for r, types in recipients:
        arm = armor_age(*types).replace("\n", "\n            ")
        ents += f"        - recipient: {r}\n          enc: |\n            {arm.rstrip()}\n"
    enc = "ENC[AES256_GCM,data:AA==,iv:BB==,tag:CC==,type:str]"
    return f"a: {enc}\n{extra_leaf}\nsops:\n    age:\n{ents}    lastmodified: \"2026-12-06T00:00:00Z\"\n    mac: {enc}\n    version: 3.13.3\n"


def pkesk_armor(algo, bits):
    body = bytes([3]) + bytes(range(1, 9)) + bytes([algo]) + bits.to_bytes(2, "big") + bytes((bits + 7) // 8)
    n = len(body)
    ln = bytes([n]) if n < 192 else bytes([192 + ((n - 192) >> 8), (n - 192) & 255])
    b = base64.b64encode(bytes([0xC1]) + ln + body).decode()
    return "-----BEGIN PGP MESSAGE-----\n\n" + b + "\n=abcd\n-----END PGP MESSAGE-----\n"


def R(tier, kind="age-x25519", ident="x", auth=False):
    return L.Recipient(kind, ident, tier, auth, "")


W, I, P, U = R(L.Tier.WEAK), R(L.Tier.INTERIM, "ssh-rsa"), R(L.Tier.PQ_HYBRID, "age-pq"), R(L.Tier.UNKNOWN, "unknown")
K = R(None, "aws-kms", auth=True)


class Bech32Tests(unittest.TestCase):
    def test_valid_vectors_of_bip173(self):  # BIP-173 "Test vectors", valid checksums
        for s, hrp in (("A12UEL5L", "a"), ("a12uel5l", "a"), ("abcdef1qpzry9x8gf2tvdw0s3jn54khce6mua7lmqqqxw", "abcdef"),
                       ("split1checkupstagehandshakeupstreamerranterredcaperred2y9e3w", "split")):
            with self.subTest(s=s):
                self.assertEqual(L.bech32_decode(s)[0], hrp)

    def test_invalid_vectors_of_bip173_and_messages_do_not_quote_input(self):
        for s in ("pzry9x0s0muk", "1pzry9x0s0muk", "x1b4n0q5v", "li1dgmt3", "A1G7SGD8", "A12uEL5L"):
            with self.subTest(s=s):
                with self.assertRaises(ValueError) as cm:
                    L.bech32_decode(s)
                self.assertNotIn(s, str(cm.exception))

    def test_roundtrip_with_independent_encoder(self):
        data = bytes(range(0, 250, 3))
        self.assertEqual(L.bech32_decode(b32enc("age", data)), ("age", data))
        self.assertEqual(L.bech32_decode(b32enc("h1" * 40, b"")), ("h1" * 40, b""))


class RecipientTests(unittest.TestCase):
    def tier(self, s):
        return L.classify_recipient_string(s).tier

    def test_age_forms(self):  # design 2: recipient forms and tiers
        for s, kind, tier in ((X25519, "age-x25519", L.Tier.WEAK), (PQ, "age-pq", L.Tier.PQ_HYBRID),
                              (TAGPQ, "age-plugin", L.Tier.PQ_HYBRID), (fake("age1tag", 33), "age-plugin", L.Tier.WEAK),
                              (fake("age1se", 33), "age-plugin", L.Tier.WEAK), (fake("age1yubikey", 33), "age-plugin", L.Tier.WEAK),
                              (fake("age1foo", 20), "age-plugin", L.Tier.UNKNOWN)):
            with self.subTest(s=s[:12]):
                r = L.classify_recipient_string(s)
                self.assertEqual((r.kind, r.tier, r.auth_dependent), (kind, tier, False))

    def test_wrong_payload_length_checksum_and_garbage_are_unknown(self):
        bad_sum = X25519[:-1] + ("q" if X25519[-1] != "q" else "p")
        for s in (fake("age1pq", 1215), fake("age1tagpq", 1250), fake("age", 31), bad_sum, "age1garbage", "", "hello", "AGE-SECRET-KEY-1ABC"):
            with self.subTest(s=s[:12]):
                self.assertEqual(self.tier(s), L.Tier.UNKNOWN)

    def test_ssh_forms(self):
        self.assertEqual(self.tier(ED), L.Tier.WEAK)
        for bits, tier in ((4096, L.Tier.INTERIM), (8192, L.Tier.INTERIM), (4095, L.Tier.WEAK), (3072, L.Tier.WEAK), (2048, L.Tier.WEAK)):
            with self.subTest(bits=bits):
                self.assertEqual(self.tier(rsa(bits)), tier)
        self.assertIn("4096", L.classify_recipient_string(rsa(4096)).detail)
        for s in (ssh_blob("ecdsa-sha2-nistp384", b"nistp384", bytes(97)), "ssh-ed25519 !!!notbase64", "ssh-ed25519",
                  "ssh-rsa " + base64.b64encode(b"\x00\x00\x00\x07ssh-dss").decode()):
            with self.subTest(s=s[:20]):
                self.assertEqual(self.tier(s), L.Tier.UNKNOWN)

    def test_short_forms_never_carry_the_full_string(self):
        for s in (X25519, PQ, TAGPQ, ED, rsa(4096)):
            r = L.classify_recipient_string(s)
            self.assertLess(len(r.short()), 60, r.kind)
            self.assertNotIn(s, r.short())
        self.assertRegex(L.classify_recipient_string(X25519).short(), r"^age1[a-z0-9]{8}…[a-z0-9]{8}$")
        self.assertTrue(L.classify_recipient_string(PQ).short().startswith("age1pq1"))
        self.assertEqual(L.classify_recipient_string("garbage-" + SENTINEL).short(), f"unknown({len('garbage-' + SENTINEL)})")


class StanzaTests(unittest.TestCase):
    """Table from age v1.4.0 internal/inspect/inspect.go (read 2026-12-06)."""

    def test_table(self):
        for t in ("X25519", "ssh-ed25519", "p256tag", "p256tagv2", "piv-p256", "tpm-ecc", "tlock", "ledger-k256"):
            self.assertEqual(L.stanza_tier([t]), L.Tier.WEAK, t)
        for t in ("mlkem768x25519", "mlkem768p256tag", "mlkem768p256tagv2", "sntrup761x25519"):
            self.assertEqual(L.stanza_tier([t]), L.Tier.PQ_HYBRID, t)
        for t in ("gpg-v1", "resign-pkesk-v1", "never-heard-of-it"):
            self.assertEqual(L.stanza_tier([t]), L.Tier.UNKNOWN, t)

    def test_grease_is_ignored_and_two_real_stanzas_are_unknown(self):
        self.assertEqual(L.age_stanza_types(armor_age("mlkem768x25519", "x-grease")), ["mlkem768x25519"])
        self.assertEqual(L.stanza_tier(L.age_stanza_types(armor_age("mlkem768x25519", "zz-grease"))), L.Tier.PQ_HYBRID)
        two = L.age_stanza_types(armor_age("X25519", "mlkem768x25519"))
        self.assertEqual(two, ["X25519", "mlkem768x25519"])
        self.assertEqual(L.stanza_tier(two), L.Tier.UNKNOWN)
        self.assertEqual(L.stanza_tier([]), L.Tier.UNKNOWN)

    def parse(self, *recips):
        return L.parse_sops_text(sops_yaml(recips), "yaml").meta.groups[0].recipients

    def test_string_and_stanza_agree(self):
        (r,) = self.parse((PQ, ["mlkem768x25519"]))
        self.assertEqual((r.tier, r.stanza), (L.Tier.PQ_HYBRID, "mlkem768x25519"))

    def test_pq_string_with_classical_stanza_is_unknown_not_pq(self):  # defence in depth, design 0.4
        (r,) = self.parse((PQ, ["X25519"]))
        self.assertEqual(r.tier, L.Tier.UNKNOWN)
        self.assertIn("does not match", r.detail)



class PgpTests(unittest.TestCase):
    def pk(self, algo, bits):
        return L.classify_pgp("AB" * 20, pkesk_armor(algo, bits)).tier

    def test_pkesk_algorithms(self):  # RFC 4880 / 9580 algorithm ids; PQ ids unconfirmed -> UNKNOWN, never PQ
        self.assertEqual(self.pk(1, 4096), L.Tier.INTERIM)
        self.assertEqual(self.pk(1, 2048), L.Tier.WEAK)
        self.assertEqual(self.pk(18, 771), L.Tier.INTERIM)
        self.assertEqual(self.pk(18, 519), L.Tier.WEAK)
        self.assertEqual(self.pk(16, 3072), L.Tier.WEAK)
        self.assertEqual(self.pk(25, 263), L.Tier.WEAK)
        self.assertEqual(self.pk(26, 8), L.Tier.INTERIM)
        for algo in (35, 36, 37, 99):
            self.assertEqual(self.pk(algo, 8), L.Tier.UNKNOWN, algo)



class VerdictTests(unittest.TestCase):
    """Design 0.1: group tier = its weakest recipient; file tier = element threshold-1 of the ascending group tiers."""

    def v(self, groups, thr=1):
        return L.verdict([L.KeyGroup(g) for g in groups], thr)

    def test_single_group_is_its_weakest_recipient(self):
        self.assertEqual(self.v([[P]]).tier, L.Tier.PQ_HYBRID)
        self.assertTrue(self.v([[P]]).is_pq())
        self.assertEqual(self.v([[P, I]]).tier, L.Tier.INTERIM)
        v = self.v([[P, W, I]])
        self.assertEqual((v.tier, v.weakest, v.mixed), (L.Tier.WEAK, [W], True))
        self.assertIn("mixed", " ".join(v.notes))
        self.assertEqual(self.v([[P, U]]).tier, L.Tier.UNKNOWN)

    def test_key_groups_and_threshold(self):
        self.assertEqual(self.v([[W], [P]], 1).tier, L.Tier.WEAK)
        self.assertEqual(self.v([[W], [P]], 2).tier, L.Tier.PQ_HYBRID)
        self.assertEqual(self.v([[W], [W, P]], 2).tier, L.Tier.WEAK)
        self.assertEqual(self.v([[W], [I], [P]], 2).tier, L.Tier.INTERIM)
        self.assertEqual(self.v([[P], [P, I]], 2).tier, L.Tier.PQ_HYBRID)  # both groups needed: the stronger one decides

    def test_mixed_flag_is_per_deciding_group(self):
        # Source: references/recipient-classes.md sections 4 and 5 (weakest link per group; a mixed group the attacker
        # uses keeps its weakest tier and gets the flag). Regression test: the flag was computed over all groups at once.
        v = self.v([[W], [P]], 2)  # section 4, Example 2
        self.assertEqual((v.tier, v.mixed), (L.Tier.PQ_HYBRID, False))
        self.assertNotIn("mixed", " ".join(v.notes))
        v = self.v([[W], [W, P]], 2)  # section 4, Example 1: the mixed group decides
        self.assertEqual((v.tier, v.mixed), (L.Tier.WEAK, True))
        v = self.v([[W, P], [P]], 2)  # the mixed group is opened classically, the PQ group still decides
        self.assertEqual((v.tier, v.mixed), (L.Tier.PQ_HYBRID, False))
        v = self.v([[W], [W, P]], 1)  # tie: either weak group can be the one used
        self.assertEqual((v.tier, v.mixed), (L.Tier.WEAK, True))
        v = self.v([[P, I]])  # section 5: weakest-link tier kept, flag added
        self.assertEqual((v.tier, v.mixed), (L.Tier.INTERIM, True))

    def test_symmetric_services_set_a_flag(self):
        v = self.v([[P, K]])
        self.assertEqual((v.tier, v.auth_dependent, v.is_pq()), (L.Tier.PQ_HYBRID, True, False))
        v = self.v([[K]])
        self.assertEqual((v.tier, v.auth_dependent, v.is_pq()), (None, True, False))
        self.assertIsNone(self.v([[K], [P]], 1).tier)
        self.assertEqual(self.v([[K], [P]], 2).tier, L.Tier.PQ_HYBRID)

    def test_comparable_needs_both_flags_clear(self):
        self.assertTrue(self.v([[P]]).comparable(self.v([[W]])))
        self.assertFalse(self.v([[P]]).comparable(self.v([[K]])))
        self.assertFalse(self.v([[K]]).comparable(self.v([[P]])))

    def test_no_recipients_is_unknown(self):
        self.assertEqual(self.v([[]]).tier, L.Tier.UNKNOWN)
        self.assertEqual(L.verdict([], 1).tier, L.Tier.UNKNOWN)

    def test_diff_and_new_readers_compare_by_identity_over_all_groups(self):
        a, b = R(L.Tier.WEAK, ident="a"), R(L.Tier.WEAK, ident="b")
        add, rem = L.diff_recipients([L.KeyGroup([a])], [L.KeyGroup([b])])
        self.assertEqual((add, rem), ([a], [b]))
        src = L.SopsMeta([L.KeyGroup([a])], 1)
        dst = L.SopsMeta([L.KeyGroup([a]), L.KeyGroup([b])], 2)
        self.assertEqual(L.new_readers(src, dst), [b])
        self.assertEqual(L.new_readers(dst, src), [])


class ParserTests(unittest.TestCase):
    def test_yaml_subset(self):
        doc = L.parse_yaml('a:\n  b: "x y"\n  c: [1, two, "3"]\nl:\n  - k: v\n    m: n\n  - plain # comment\ntxt: |\n  line1\n  line2\nq: \'it\'\'s\'\n')
        self.assertEqual(doc, {"a": {"b": "x y", "c": ["1", "two", "3"]}, "l": [{"k": "v", "m": "n"}, "plain"], "txt": "line1\nline2\n", "q": "it's"})

    def test_unsupported_input_names_line_and_reason_but_never_text(self):
        for text, why in (("a: &x 1\n", "anchor"), ("a: !!str 1\n", "tag"), ("a: 1\na: 2\n", "duplicate"), ("---\na: 1\n---\nb: 2\n", "multi-document"),
                          ("a:\n\tb: 1\n", "tab"), ("a: 'open " + SENTINEL + "\n", "quoted"), ("? k\n: v\n", "complex")):
            with self.subTest(why=why):
                with self.assertRaises(L.UnsupportedInput) as cm:
                    L.parse_yaml(text)
                self.assertIn(why, cm.exception.reason + str(cm.exception))
                self.assertNotIn(SENTINEL, str(cm.exception))
                self.assertGreaterEqual(cm.exception.line, 1)

    def test_plaintext_values_are_discarded_only_paths_stay(self):
        doc = L.parse_sops_text(sops_yaml([(PQ, ["mlkem768x25519"])]), "yaml")
        self.assertNotIn(SENTINEL, repr(doc) + json.dumps(dataclasses.asdict(doc), default=str))
        self.assertEqual([(lf.path, lf.encrypted) for lf in doc.leaves], [(("a",), True), (("b",), False)])
        self.assertEqual(doc.plaintext_paths(), ["b"])
        self.assertIsNone(doc.leaves[1].enc)



class ConfigAndRecordTests(unittest.TestCase):
    def write_cfg(self, d, text):
        p = Path(d) / ".sops.yaml"
        p.write_text(text)
        return p

    def test_rules_groups_and_match(self):
        with tempfile.TemporaryDirectory() as d:
            p = self.write_cfg(d, f"creation_rules:\n  - path_regex: ^a/.*\\.yaml$\n    age: >-\n      {PQ},\n      {X25519}\n"
                                  f"  - path_regex: ^b/\n    key_groups:\n      - age:\n          - {X25519}\n      - age:\n          - {PQ}\n    shamir_threshold: 2\n"
                                  f"  - age: {PQ}\n")
            rules = L.load_sops_config(p)
            self.assertEqual([len(r.groups) for r in rules], [1, 2, 1])
            self.assertEqual([len(rules[0].groups[0].recipients), rules[1].threshold, rules[2].threshold], [2, 2, 1])
            self.assertEqual([L.match_rule(rules, x).index for x in ("a/x.yaml", "b/secret.json", "other.yaml", "a/x.json")], [0, 1, 2, 2])
            self.assertIsNone(L.match_rule(rules[:2], "zzz.yaml"))
            self.assertEqual(L.verdict(rules[1].groups, rules[1].threshold).tier, L.Tier.PQ_HYBRID)

    def test_marker_discovery_zero_one_two_files_and_fences(self):
        need("git")
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        m = "<!-- sops-ledger:begin -->"
        (sb.repo / "a.md").write_text("no marker here\n")
        (sb.repo / "f.md").write_text(f"```\n{m}\n```\n")
        sb.git("add", "-A")
        self.assertIsNone(L.find_marker_file(sb.repo, m))
        (sb.repo / "b.md").write_text(f"x\n{m}\n| h |\n")
        sb.git("add", "-A")
        self.assertEqual(L.find_marker_file(sb.repo, m), sb.repo / "b.md")
        (sb.repo / "c.md").write_text(f"{m}\n")
        sb.git("add", "-A")
        with self.assertRaises(L.Refused) as cm:
            L.find_marker_file(sb.repo, m)
        self.assertEqual(cm.exception.code, L.EXIT_USAGE)

    def test_record_tables(self):
        def tbl(name, *rows):
            return f"<!-- {name}:begin -->\n" + "\n".join("| " + " | ".join(r) + " |" for r in rows[:1] + (("---",) * len(rows[0]),) + rows[1:]) + f"\n<!-- {name}:end -->\n"
        today = datetime.date.today().isoformat()
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "r.md"
            p.write_text(tbl("sops-plain-keys", ("Recipient", "Where", "Key file"), ("age1abcdefgh…12345678", "host", "`/k`"), ("-", "", ""))
                         + tbl("sops-clearance", ("File", "Key path", "Cleared on", "Note"), ("s/a.enc.yaml", "db/pw", today, "n"), ("s/a.enc.yaml", "x", "tomorrow", "n"), ("s/b.enc.yaml", "y", "", "n"))
                         + tbl("sops-ledger", ("File", "Key path", "Commit", "Date", "Note"), ("s/a.enc.yaml", "db/pw", "abc1234", "2027-01-02", "-")))
            self.assertEqual(L.load_plain_keys(p), {"age1abcdefgh…12345678"})
            self.assertEqual(L.load_clearances(p), [("s/a.enc.yaml", "db/pw", datetime.date.today())])
            (row,) = L.load_ledger(p)
            self.assertEqual((row.file, row.key_path, row.commit, row.date), ("s/a.enc.yaml", "db/pw", "abc1234", "2027-01-02"))


class KeyPathAndTreeTests(unittest.TestCase):
    def test_keypath_refusals(self):
        self.assertEqual(L.parse_keypath("a/b"), ("a", "b"))
        for s in ("", "/a", "a/", "a//b", 'a"b', "a\\b", "a\nb", "a\x7fb", "a/0", "a/12/b"):
            with self.subTest(s=repr(s)):
                with self.assertRaises(L.Refused) as cm:
                    L.parse_keypath(s)
                self.assertEqual(cm.exception.code, L.EXIT_USAGE)
        with self.assertRaises(L.Refused) as cm:
            L.parse_keypath('x"' + SENTINEL)
        self.assertNotIn(SENTINEL, str(cm.exception))
        self.assertEqual((L.sops_index(("a", "b")), L.sops_index(("a", 2)), L.format_keypath(("a", 2))), ('["a"]["b"]', '["a"][2]', "a/2"))

    def test_without_leaf_keeps_empty_parent_maps(self):  # sops unset leaves empty parents (sops-cli 5)
        t = {"a": {"b": {"c": 1}, "d": 2}, "z": 3}
        out = L.without_leaf(t, ("a", "b", "c"))
        self.assertEqual(out, {"a": {"b": {}, "d": 2}, "z": 3})
        self.assertEqual(t["a"]["b"], {"c": 1})
        for bad in ((), ("a", 0)):
            with self.assertRaises(L.Refused):
                L.without_leaf(t, bad)
        with self.assertRaises(KeyError):
            L.without_leaf(t, ("a", "nope"))
        with self.assertRaises(KeyError):
            L.get_in(t, ("a", "x", "y"))



class DataKeyStateTests(unittest.TestCase):
    """Real sops 3.13.3 on throwaway keys: updatekeys keeps the data key, rotate keeps IVs and changes the data key."""

    def setUp(self):
        need("sops", "age-keygen")
        self.sb = Sandbox(git=False)
        self.addCleanup(self.sb.cleanup)
        self.k1, self.k2 = self.sb.keygen(), self.sb.keygen(pq=True)
        self.sb.config([[self.k1]])
        self.f = self.sb.encrypt("f.enc.yaml", {"a": "v1", "b": "v2"})
        self.before = L.parse_sops_file(self.f)

    def test_updatekeys_only_is_carried(self):
        self.sb.config([[self.k1, self.k2]])
        self.sb.sops("updatekeys", "-y", "f.enc.yaml")
        self.assertEqual(L.boundary_state(self.before, L.parse_sops_file(self.f)), L.KeyState.CARRIED)

    def test_rotate_is_rotated(self):
        self.sb.sops("rotate", "-i", "f.enc.yaml")
        after = L.parse_sops_file(self.f)
        self.assertFalse(self.before.enc_strings() & after.enc_strings())
        self.assertEqual(L.boundary_state(self.before, after), L.KeyState.ROTATED)

    def test_full_rewrite_is_undeterminable(self):
        plain = self.sb.sops("decrypt", "--output-type", "json", "f.enc.yaml").stdout
        self.f.write_text(self.sb.run(["sops", "encrypt", "--filename-override", "f.enc.yaml"], stdin=plain).stdout)
        self.assertEqual(L.boundary_state(self.before, L.parse_sops_file(self.f)), L.KeyState.UNDETERMINABLE)

    def test_set_of_one_leaf_keeps_the_others_carried(self):  # measured: `set` reuses the data key
        self.sb.sops("set", "--value-stdin", "f.enc.yaml", '["a"]', stdin=json.dumps("changed"))
        self.assertEqual(L.boundary_state(self.before, L.parse_sops_file(self.f)), L.KeyState.CARRIED)

    def test_real_file_classification(self):
        d = L.parse_sops_file(self.f)
        self.assertEqual((L.verdict(d.meta.groups).tier, d.keypaths(), d.meta.version), (L.Tier.WEAK, ["a", "b"], "3.13.3"))
        self.sb.config([[self.k2]])
        self.sb.sops("updatekeys", "-y", "f.enc.yaml")
        d = L.parse_sops_file(self.f)
        self.assertTrue(L.verdict(d.meta.groups).is_pq())
        self.assertEqual(d.meta.groups[0].recipients[0].stanza, "mlkem768x25519")

    def test_history_states_on_a_git_repo(self):
        need("git")
        sb = Sandbox()
        self.addCleanup(sb.cleanup)
        k1, k2 = sb.keygen(), sb.keygen(pq=True)
        sb.config([[k1]])
        sb.encrypt("f.enc.yaml", {"a": "v"})
        c1 = sb.commit("classical")
        self.assertEqual(L.file_key_state(sb.repo, "f.enc.yaml", "HEAD"), (L.KeyState.FRESH, True))
        sb.config([[k2]])
        sb.sops("updatekeys", "-y", "f.enc.yaml")
        sb.commit("pq recipients only")
        self.assertEqual(L.file_key_state(sb.repo, "f.enc.yaml", "HEAD"), (L.KeyState.CARRIED, True))
        sb.sops("rotate", "-i", "f.enc.yaml")
        self.assertEqual(L.file_key_state(sb.repo, "f.enc.yaml", "WORKTREE"), (L.KeyState.ROTATED, False))
        self.assertEqual(L.file_key_state(sb.repo, "f.enc.yaml", "HEAD"), (L.KeyState.CARRIED, True))
        sb.commit("rotated")
        self.assertEqual(L.file_key_state(sb.repo, "f.enc.yaml", "HEAD"), (L.KeyState.ROTATED, False))
        self.assertEqual(L.file_key_state(sb.repo, "f.enc.yaml", c1), (L.KeyState.FRESH, True))
        self.assertEqual(L.file_key_state(sb.repo, "nope.enc.yaml", "HEAD"), (L.KeyState.NO_HISTORY, False))



def fixture(name):
    """Recorded stderr with the placeholders replaced by plausible paths (the sanitizer reduces paths to base names)."""
    return (FIXTURES / name).read_text().replace("<HOME>", "/tmp/home").replace("<WORK>", "/tmp/work").encode()


class SanitizerTests(unittest.TestCase):
    def san(self, text, rc=1):
        return L.sanitize_stderr(text if isinstance(text, bytes) else text.encode(), rc)

    def test_recorded_fixtures(self):
        cases = {
            "uk_add.txt": (0, ["syncing keys for f.yaml", "f.yaml: synced with new keys"]),
            "uk_remove.txt": (0, ["syncing keys for f.yaml", "f.yaml: synced with new keys"]),
            "uk_uptodate.txt": (0, ["syncing keys for f.yaml", "f.yaml: already up to date"]),
            "norule.txt": (1, ["error loading config: no matching creation rules found"]),
            "set_badjson.txt": (1, ["Value for --set is not valid JSON"]),
            "unset_missing.txt": (1, ["Key not found: nope"]),
            "nooverride.txt": (1, ["Error: must specify --filename-override when reading from stdin"]),
            "missingfile.txt": (1, ["file not found: nofile.yaml"]),
            "notsops.txt": (1, ["syncing keys for c1.yaml", "sops metadata not found"]),
            "badrecip.txt": (1, ["malformed age recipient (text withheld)"]),
            "mac.txt": (51, ["MAC mismatch (details withheld)"]),
            "noplugin.txt": (1, ["age plugin tagpq not found on PATH (needed to encrypt to this recipient)"]),
        }
        for name, (rc, want) in cases.items():
            with self.subTest(name):
                self.assertEqual(self.san(fixture(name), rc), want)

    def test_rotate_succeeds_silently(self):
        self.assertEqual(self.san(fixture("rotate.txt"), 0), [])

    def test_updatekeys_diff_lines_are_shortened(self):
        for name, sign in (("uk_add.stdout.txt", "+++ "), ("uk_remove.stdout.txt", "--- ")):
            out = self.san(fixture(name), 0)
            self.assertTrue(any(ln.startswith(sign + "age1pq1") and "…" in ln for ln in out), out)
            self.assertFalse(any(len(ln) > 60 for ln in out), out)
            self.assertFalse(any("withheld" in ln for ln in out), out)

    def test_failed_decrypt_multiline_shape_is_kept_and_recipient_shortened(self):
        for name in ("decrypt_noident.txt", "decrypt_wrongkey.txt"):
            out = self.san(fixture(name), 2)
            self.assertIn("Group 0: FAILED", out)
            self.assertTrue(any(ln.endswith(": FAILED") and "…" in ln for ln in out), out)
            self.assertIn("but none were.", out)
            self.assertTrue(any(ln.startswith("  ") and "SOPS_AGE_KEY" in ln for ln in out), out)
            self.assertFalse(any("withheld" in ln for ln in out), out)
            self.assertFalse(any(len(w) > 40 and w.startswith("age1") for ln in out for w in ln.split()), out)

    def test_unknown_lines_are_withheld_and_counted(self):
        raw = f"[SOPS] ERRO {SENTINEL}\nKey not found: nope {SENTINEL}\nValue for --set is not valid JSON {SENTINEL}\n    - | the value is {SENTINEL}\n      | more {SENTINEL}\n"
        out = self.san(raw)
        self.assertEqual(out, ["(5 further sops message line(s) withheld)"])

    def test_plugin_messages_are_forwarded_and_cut(self):
        out = self.san("age: tagpq plugin: " + "x" * 300)
        self.assertEqual(out, ["age plugin tagpq: " + "x" * 160])

    def test_full_recipients_and_fingerprints_never_survive(self):
        text = f"stat /w/{X25519}: no such file or directory\nGroup 0: FAILED\n  {X25519}: FAILED\n  {'AB' * 20}: FAILED\n"
        joined = "\n".join(self.san(text))
        self.assertNotIn(X25519, joined)
        self.assertNotIn("AB" * 20, joined)

    def test_run_sops_hides_foreign_stderr_and_exit_text(self):
        with tempfile.TemporaryDirectory() as d:
            fk = Path(d) / "sops"
            fk.write_text(f"#!/bin/sh\necho '[SOPS] ERRO {SENTINEL}' >&2\nexit 1\n")
            fk.chmod(0o755)
            with mock.patch.object(tempfile, "tempdir", d), mock.patch.object(L, "TEST_SOPS_BIN", str(fk)):
                with self.assertRaises(L.SopsError) as cm:
                    L.run_sops(["decrypt", "x"], config="/dev/null", cwd=d)
        self.assertNotIn(SENTINEL, str(cm.exception) + repr(cm.exception.lines))
        self.assertEqual(cm.exception.rc, 1)


class RunnerTests(unittest.TestCase):
    def test_plan_only_allows_version_and_the_empty_encryption_probe(self):
        self.assertTrue(L._plan_allowed(["--version"], None))
        self.assertTrue(L._plan_allowed(["encrypt", "--age", "x", "--filename-override", "p.yaml"], b"{}\n"))
        for args, stdin in ((["decrypt", "f"], None), (["set", "f"], b"{}"), (["updatekeys", "f"], None), (["encrypt", "--filename-override", "p"], b'{"a":"b"}'),
                            (["encrypt", "--age", "x"], b"{}"), ([], None)):
            self.assertFalse(L._plan_allowed(args, stdin), args)
        with mock.patch.object(L, "PLAN_ONLY", True):
            with self.assertRaises(L.Refused):
                L.run_sops(["decrypt", "f"], config="/dev/null", cwd=".")

    def test_mutating_call_without_backup_is_refused(self):
        with self.assertRaises(L.Refused):
            L.run_sops(["set", "f"], config="/dev/null", cwd=".", mutating=True)

    def test_child_env_drops_python_variables(self):
        with mock.patch.dict(os.environ, {"PYTHONPATH": "/x", "PYTHONSTARTUP": "/y", "KEEP": "1"}):
            e = L.child_env()
        self.assertEqual((e.get("KEEP"), "PYTHONPATH" in e, "PYTHONSTARTUP" in e), ("1", False, False))

    def test_apply_command_drops_test_flags_and_adds_apply(self):
        c = L.apply_command(["/s/x.py", "f.yaml", "a/b", "--test-sops-bin", "/t/fake", "--apply", "--json", "--x=1", "--test-sops-bin=/t/y"], cwd="/r p")
        self.assertTrue(c.startswith("cd '/r p' && uv run --frozen /s/x.py f.yaml a/b"), c)
        self.assertTrue(c.endswith("--apply") and c.count("--apply") == 1, c)
        self.assertNotIn("test-sops-bin", c)
        # Source: SKILL.md, the user runs the line in a new terminal window; a pipe must feed the script, not the cd.
        self.assertTrue(L.apply_command(["/s/x.py", "f"], cwd="/r", pipe="pbpaste").startswith("cd /r && pbpaste | uv run "))



class ValueChannelTests(unittest.TestCase):
    def read(self, data, chomp, tty=False):
        stdin = mock.Mock()
        stdin.isatty.return_value = tty
        stdin.buffer = io.BytesIO(data)
        with mock.patch.object(sys, "stdin", stdin):
            return L.read_value(use_stdin=True, chomp=chomp)

    def test_stdin_chomp_removes_exactly_one_newline(self):
        self.assertEqual((self.read(b"v\n\n", True), self.read(b"v\n\n", False)), ("v\n", "v\n\n"))

    def test_stdin_failures_carry_no_value(self):
        for data, tty in ((b"", False), (b"\xff" + SENTINEL.encode(), False), (SENTINEL.encode(), True)):
            with self.assertRaises(L.ChannelError) as cm:
                self.read(data, True, tty)
            self.assertNotIn(SENTINEL, str(cm.exception))



class BackupTests(unittest.TestCase):
    def test_backup_run_lifecycle(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(tempfile, "tempdir", d):
            f = Path(d) / "orig.yaml"
            f.write_text("ciphertext-v1\n")
            f.chmod(0o640)
            self.assertEqual(L.leftover_backup_runs(), [])
            br = L.BackupRun("test script")
            br.save(f)
            self.assertEqual(stat.S_IMODE(br.dir.stat().st_mode), 0o700)
            manifest = (br.dir / "manifest.tsv").read_text()
            self.assertIn(hashlib.sha256(b"ciphertext-v1\n").hexdigest(), manifest)
            self.assertNotIn("ciphertext-v1", manifest)
            f.write_text("damaged\n")
            br.restore(f)
            self.assertEqual((f.read_text(), stat.S_IMODE(f.stat().st_mode)), ("ciphertext-v1\n", 0o640))
            text = br.keep()
            self.assertIn("cp -p --", text)
            self.assertTrue((br.dir / "RECOVERY.txt").is_file())
            self.assertEqual(L.leftover_backup_runs(), [br.dir])
            with self.assertRaises(KeyError):
                br.restore(Path(d) / "other")
            br.commit_success()
            self.assertEqual(L.leftover_backup_runs(), [])



class HygieneClassifierTests(unittest.TestCase):
    """classify_key_file lives in sops-audit.py, which re-execs itself unless run isolated: load it in `python -I`."""

    PROG = ("import importlib.util, json, sys\nsys.path.insert(0, sys.argv[1])\nsp = importlib.util.spec_from_file_location('audit', sys.argv[1] + '/sops-audit.py')\n"
            "m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m)\nprint(json.dumps(m.classify_key_file(sys.argv[2])))\n")

    def classify(self, path, timeout=30):
        p = subprocess.run([sys.executable, "-I", "-c", self.PROG, str(SCRIPTS), str(path)], capture_output=True, text=True, timeout=timeout)
        self.assertEqual(p.returncode, 0, p.stderr[-200:])
        self.assertNotIn(SENTINEL, p.stdout + p.stderr)  # the body bytes after the decisive prefix never leave
        return json.loads(p.stdout)

    def test_classes_from_prefixes_with_sentinel_bodies(self):
        osh = lambda cipher: base64.b64encode(b"openssh-key-v1\0" + len(cipher).to_bytes(4, "big") + cipher + b"\0\0\0\x04none" + b"\0\0\0\0" + SENTINEL.encode() * 3).decode()
        enc = lambda c: f"-----BEGIN OPENSSH PRIVATE KEY-----\n{osh(c)}\n-----END OPENSSH PRIVATE KEY-----\n"
        cases = {
            "AGE-SECRET-KEY-1" + SENTINEL.upper() + "\n": "age-plain",
            "# created: x\n# public key: age1abc\nAGE-SECRET-KEY-1" + SENTINEL.upper() + "\n": "age-plain",
            "AGE-SECRET-KEY-PQ-1" + SENTINEL.upper() + "\n": "age-pq-plain",
            "AGE-PLUGIN-SE-1" + SENTINEL.upper() + "\n": "age-plugin-handle",
            "age-encryption.org/v1\n-> scrypt " + SENTINEL + "\n": "age-passphrase-wrapped",
            "-----BEGIN AGE ENCRYPTED FILE-----\n" + SENTINEL + "\n": "age-passphrase-wrapped",
            enc(b"none"): "openssh-plain", enc(b"aes256-ctr"): "openssh-encrypted",
            "-----BEGIN RSA PRIVATE KEY-----\n" + SENTINEL + "\n": "pem",
            "just some text " + SENTINEL + "\n": "unknown", "": "unknown",
        }
        with tempfile.TemporaryDirectory() as d:
            for i, (text, want) in enumerate(cases.items()):
                p = Path(d) / f"k{i}"
                p.write_text(text)
                with self.subTest(want=want, i=i):
                    self.assertEqual(self.classify(p), want)
            self.assertEqual(self.classify(Path(d) / "absent"), "unreadable")

    def test_reads_no_further_than_the_deciding_bytes(self):
        """A FIFO whose writer sends only the prefix and then waits: a classifier that read on would hang."""
        for prefix, want in ((b"AGE-SECRET-KEY-1", "age-plain"), (b"AGE-SECRET-KEY-PQ-1", "age-pq-plain")):
            with tempfile.TemporaryDirectory() as d:
                fifo = Path(d) / "fifo"
                os.mkfifo(fifo)
                proc = subprocess.Popen([sys.executable, "-I", "-c", self.PROG, str(SCRIPTS), str(fifo)], stdout=subprocess.PIPE, text=True)
                try:
                    fd = os.open(fifo, os.O_WRONLY)
                    os.write(fd, prefix)
                    out, _ = proc.communicate(timeout=20)
                    os.close(fd)
                finally:
                    proc.kill()
                self.assertEqual(json.loads(out), want)


if __name__ == "__main__":
    unittest.main()
