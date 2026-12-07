"""sopslib: shared library of the sops-secrets skill (imported by the scripts, not run).

Python >= 3.10, stdlib only. No function puts a secret value into a message, exception text or log.
Classification and parsing read only public sops metadata. run_sops is the only way to start sops
(--config first, no stdin unless asked, SIGINT/SIGHUP ignored in the child, PLAN_ONLY guard,
sanitised stderr). Sources: age v1.4.0 internal/inspect/inspect.go (stanza classes, grease),
age v1.3.1 plugin/tui.go (plugin prompts use /dev/tty), sops 3.13.3 measured 2026-12-06.
"""
from __future__ import annotations

import base64
import binascii
import contextlib
import copy
import dataclasses
import datetime
import enum
import hashlib
import hmac
import json
import os
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import termios
from pathlib import Path
from typing import Callable, Iterator

EXIT_OK, EXIT_FINDINGS, EXIT_USAGE, EXIT_CHANNEL, EXIT_REFUSED, EXIT_VERIFY, EXIT_TOOL = 0, 1, 2, 3, 4, 5, 6
EXIT_SIGINT, EXIT_SIGTERM = 130, 143
PLAN_ONLY: bool = False  # set by sops-plan.py: run_sops then refuses decrypt and mutation
TEST_SOPS_BIN: str | None = None  # set by the hidden --test-sops-bin flag; only under the temp dir
MIN_SOPS = (3, 12, 1)  # first sops with age1pq1 (age.ParseHybridRecipient), design 0.4


class UnsupportedInput(Exception):
	"""Input outside the supported subset. Never carries input text."""

	def __init__(self, line: int, reason: str):
		super().__init__(f"line {line}: {reason}")
		self.line, self.reason = line, reason


class SopsError(Exception):
	def __init__(self, msg: str, rc: int = EXIT_FINDINGS, lines: list[str] | None = None):
		super().__init__(msg)
		self.rc, self.lines = rc, lines or []


class ToolMissing(SopsError):
	def __init__(self, msg: str):
		super().__init__(msg, EXIT_TOOL)


class ChannelError(Exception):
	pass


class Refused(Exception):
	def __init__(self, msg: str, code: int = EXIT_REFUSED):
		super().__init__(msg)
		self.code = code


# -- tiers and recipients
class Tier(enum.IntEnum):
	"""Asymmetric chain only. Symmetric key services set Recipient.auth_dependent instead."""

	UNKNOWN = 0
	WEAK = 1
	INTERIM = 2
	PQ_HYBRID = 3

	def label(self) -> str:
		return {0: "unknown", 1: "weak", 2: "interim", 3: "pq-hybrid"}[int(self)]


@dataclasses.dataclass(frozen=True)
class Recipient:
	kind: str  # age-x25519 age-pq age-plugin ssh-ed25519 ssh-rsa pgp aws-kms gcp-kms azure-kv hc-vault hckms unknown
	ident: str
	tier: Tier | None  # None for symmetric services
	auth_dependent: bool
	detail: str
	plugin: str | None = None
	stanza: str | None = None

	def short(self) -> str:
		s = self.ident
		if self.kind.startswith("age") and s.startswith("age1"):
			p = s.rfind("1")
			return s[: p + 1 + 8] + "…" + s[-8:] if len(s) - p > 20 else s[:24]
		if self.kind.startswith("ssh-"):
			parts = s.split()
			return f"{parts[0]} …{parts[-1][-12:]}"
		if self.kind == "pgp":
			return s[-16:]
		if self.kind == "unknown":
			return f"unknown({len(s)})"  # an unknown string may be anything: never echo it
		return f"{self.kind} …{s[-12:]}"


# -- bech32 and classification
_B32 = "qpzry9x8gf2tvdw0s3jn54khce6mua7l"
_GEN = (0x3B6A57B2, 0x26508E6D, 0x1EA119FA, 0x3D4233DD, 0x2A1462B3)


def _polymod(values: list[int]) -> int:
	chk = 1
	for v in values:
		top = chk >> 25
		chk = (chk & 0x1FFFFFF) << 5 ^ v
		for i in range(5):
			if (top >> i) & 1:
				chk ^= _GEN[i]
	return chk


def bech32_decode(s: str) -> tuple[str, bytes]:
	"""Bech32 (constant 1, no length limit, as age uses it). ValueError texts never quote the input."""
	if s != s.lower() and s != s.upper():
		raise ValueError("mixed case")
	s = s.lower()
	p = s.rfind("1")
	if p < 1 or len(s) - p - 1 < 6:
		raise ValueError("no separator or checksum")
	hrp = s[:p]
	data = [_B32.find(c) for c in s[p + 1 :]]
	if min(data) < 0:
		raise ValueError("invalid character")
	if _polymod([ord(c) >> 5 for c in hrp] + [0] + [ord(c) & 31 for c in hrp] + data) != 1:
		raise ValueError("checksum mismatch")
	acc = bits = 0
	out = bytearray()
	for v in data[:-6]:
		acc, bits = (acc << 5) | v, bits + 5
		while bits >= 8:
			bits -= 8
			out.append((acc >> bits) & 255)
	if bits >= 5 or (acc & ((1 << bits) - 1)):
		raise ValueError("bad padding")
	return hrp, bytes(out)


# payload sizes measured 2026-12-06 with age 1.3.2 keys and a tagpq recipient from age's own HPKE code
_AGE_PAYLOAD = {"age": 32, "age1pq": 1216, "age1tagpq": 1249}
_CLASSIC_PLUGINS = {"tag": "P-256", "se": "P-256 (Secure Enclave, classic)", "yubikey": "P-256 (YubiKey, classic)"}


def classify_age_recipient(s: str) -> Recipient:
	try:
		hrp, data = bech32_decode(s)
	except ValueError as e:
		return Recipient("unknown", s, Tier.UNKNOWN, False, f"bech32: {e}")
	want = _AGE_PAYLOAD.get(hrp)
	if want is not None and len(data) != want:
		return Recipient("unknown", s, Tier.UNKNOWN, False, "unexpected payload length")
	if hrp == "age":
		return Recipient("age-x25519", s, Tier.WEAK, False, "X25519 (classical)")
	if hrp == "age1pq":
		return Recipient("age-pq", s, Tier.PQ_HYBRID, False, "ML-KEM-768 + X25519")
	if hrp.startswith("age1") and len(hrp) > 4:
		name = hrp[4:]
		if name == "tagpq":
			return Recipient("age-plugin", s, Tier.PQ_HYBRID, False, "ML-KEM-768 + P-256 (plugin tagpq)", plugin=name)
		if name in _CLASSIC_PLUGINS:
			return Recipient("age-plugin", s, Tier.WEAK, False, f"{_CLASSIC_PLUGINS[name]} (plugin {name})", plugin=name)
		return Recipient("age-plugin", s, Tier.UNKNOWN, False, "unclassified plugin", plugin=name)
	return Recipient("unknown", s, Tier.UNKNOWN, False, "unknown age HRP")


def _ssh_strings(blob: bytes) -> list[bytes]:
	out, i = [], 0
	while i + 4 <= len(blob):
		n = int.from_bytes(blob[i : i + 4], "big")
		if i + 4 + n > len(blob):
			raise ValueError("truncated")
		out.append(blob[i + 4 : i + 4 + n])
		i += 4 + n
	return out


def classify_ssh_recipient(s: str) -> Recipient:
	parts = s.split()
	if len(parts) < 2:
		return Recipient("unknown", s, Tier.UNKNOWN, False, "malformed ssh recipient")
	typ, b64 = parts[0], parts[1]
	ident = f"{typ} {b64}"
	try:
		blob = base64.b64decode(b64, validate=True)
		strs = _ssh_strings(blob)
	except (binascii.Error, ValueError):
		return Recipient("unknown", s, Tier.UNKNOWN, False, "undecodable ssh key blob")
	if not strs or strs[0].decode("ascii", "replace") != typ:
		return Recipient("unknown", ident, Tier.UNKNOWN, False, "ssh blob type mismatch")
	if typ == "ssh-ed25519":
		return Recipient("ssh-ed25519", ident, Tier.WEAK, False, "Ed25519 (age converts to X25519)")
	if typ == "ssh-rsa" and len(strs) >= 3:
		bits = int.from_bytes(strs[2], "big").bit_length()
		return Recipient("ssh-rsa", ident, Tier.INTERIM if bits >= 4096 else Tier.WEAK, False, f"RSA {bits} bit")
	return Recipient("unknown", ident, Tier.UNKNOWN, False, "unsupported ssh key type")


def classify_kms(kind: str, ident: str) -> Recipient:
	return Recipient(kind, ident, None, True, "symmetric key service; authentication path unknown")


def classify_recipient_string(s: str) -> Recipient:
	s = s.strip()
	if s.startswith("age1"):
		return classify_age_recipient(s)
	if s.startswith("ssh-"):
		return classify_ssh_recipient(s)
	return Recipient("unknown", s, Tier.UNKNOWN, False, "unrecognised recipient form")


# Stanza classes from age v1.4.0 internal/inspect/inspect.go (tag v1.4.0, commit 27282b6f, read 2026-12-06):
# classicStanzas and postquantumStanzas. Types ending in "-grease" are ignored (rage adds them on purpose).
STANZA_CLASSES: dict[str, Tier] = {
	**{t: Tier.WEAK for t in ("X25519", "ssh-ed25519", "p256tagv2", "p256tag", "piv-p256", "tpm-ecc", "tlock", "ledger-k256")},
	"ssh-rsa": Tier.INTERIM,  # ceiling only: the recipient string's RSA size decides
	"gpg-v1": Tier.UNKNOWN, "resign-pkesk-v1": Tier.UNKNOWN,
	**{t: Tier.PQ_HYBRID for t in ("mlkem768x25519", "mlkem768p256tagv2", "mlkem768p256tag", "sntrup761x25519")},
	**{t: Tier.PQ_HYBRID for t in ("scrypt", "fido", "age-encryption.org/fido2prf")},  # PQ by age's label, unexpected in sops
}
_UNEXPECTED_IN_SOPS = {"scrypt", "fido", "age-encryption.org/fido2prf"}
_EXPECTED_STANZAS = {
	"age-x25519": {"X25519"}, "age-pq": {"mlkem768x25519"}, "ssh-ed25519": {"ssh-ed25519"}, "ssh-rsa": {"ssh-rsa"},
	"tagpq": {"mlkem768p256tag", "mlkem768p256tagv2"}, "tag": {"p256tag", "p256tagv2"},
}


def age_stanza_types(enc_armor: str) -> list[str]:
	"""Types of the recipient stanzas in the public age header of one sops `enc` block; grease removed."""
	lines = [ln.strip() for ln in enc_armor.strip().splitlines()]
	body = [ln for ln in lines if ln and not ln.startswith("-----")]
	try:
		raw = base64.b64decode("".join(body), validate=True)
	except (binascii.Error, ValueError):
		return []
	head = raw.split(b"\n---", 1)[0].split(b"\n")
	if not head or head[0] != b"age-encryption.org/v1":
		return []
	types = [ln[3:].split(b" ")[0].decode("ascii", "replace") for ln in head[1:] if ln.startswith(b"-> ")]
	return [t for t in types if not t.endswith("-grease")]


def stanza_tier(stanzas: list[str]) -> Tier:
	"""sops writes one age file per recipient: exactly one non-grease stanza, else UNKNOWN."""
	if len(stanzas) != 1:
		return Tier.UNKNOWN
	return STANZA_CLASSES.get(stanzas[0], Tier.UNKNOWN)


def _combine_stanza(r: Recipient, enc: str | None) -> Recipient:
	"""Weaker of recipient-string class and stanza class (defence in depth, design 0.4)."""
	if not enc or r.tier is None:
		return r
	st = age_stanza_types(enc)
	tier = min(r.tier, stanza_tier(st))
	detail = r.detail
	exp = _EXPECTED_STANZAS.get(r.plugin if r.kind == "age-plugin" else r.kind)
	if st and exp is not None and st[0] not in exp:
		tier, detail = Tier.UNKNOWN, detail + "; stanza does not match recipient"
	elif not st:
		detail += "; no readable age header"
	elif st[0] in _UNEXPECTED_IN_SOPS:
		detail += f"; unexpected stanza {st[0]}"
	return dataclasses.replace(r, tier=tier, detail=detail, stanza=",".join(st) or None)


# -- PGP
def _unarmor_pgp(armor: str) -> bytes | None:
	lines = armor.strip().splitlines()
	try:
		i = next(k for k, ln in enumerate(lines) if ln.startswith("-----BEGIN PGP"))
		j = next(k for k, ln in enumerate(lines) if ln.startswith("-----END PGP"))
	except StopIteration:
		return None
	body = lines[i + 1 : j]
	if "" in body:
		body = body[body.index("") + 1 :]
	try:
		return base64.b64decode("".join(ln for ln in body if not ln.startswith("=")), validate=True)
	except (binascii.Error, ValueError):
		return None


def pgp_pkesk(enc_armor: str) -> tuple[str, int, int | None] | None:
	"""(key id hex, public-key algorithm id, bit length of the first MPI) of the first PKESK packet."""
	raw = _unarmor_pgp(enc_armor)
	i = 0
	while raw and i < len(raw):
		b = raw[i]
		if not b & 0x80:
			return None
		if b & 0x40:  # new format
			tag, i = b & 0x3F, i + 1
			if i >= len(raw):
				return None
			o = raw[i]
			if o < 192:
				n, i = o, i + 1
			elif o < 224:
				n, i = ((o - 192) << 8) + raw[i + 1] + 192, i + 2
			elif o == 255:
				n, i = int.from_bytes(raw[i + 1 : i + 5], "big"), i + 5
			else:
				return None
		else:
			tag, lt = (b >> 2) & 15, b & 3
			w = (1, 2, 4)[lt] if lt < 3 else 0
			if not w:
				return None
			n, i = int.from_bytes(raw[i + 1 : i + 1 + w], "big"), i + 1 + w
		pkt = raw[i : i + n]
		i += n
		if tag != 1 or not pkt:
			continue
		if pkt[0] == 3 and len(pkt) > 10:
			kid, algo, rest = pkt[1:9].hex(), pkt[9], pkt[10:]
		elif pkt[0] == 6 and len(pkt) > 3 and len(pkt) > 3 + pkt[1]:
			kid, algo, rest = "", pkt[2 + pkt[1]], pkt[3 + pkt[1] :]
		else:
			return None
		bits = int.from_bytes(rest[:2], "big") if algo in (1, 2, 3, 16, 18) and len(rest) >= 2 else None
		return kid, algo, bits
	return None


def _pkesk_tier(pk: tuple[str, int, int | None]) -> tuple[Tier, str]:
	_, algo, bits = pk
	big = (bits or 0) >= (4000 if algo in (1, 2, 3) else 700)
	if algo in (1, 2, 3, 18):  # RSA: ciphertext MPI is about modulus size; ECDH point ~263 (25519), 519 (P-256), 771 (P-384) bits
		return (Tier.INTERIM if big else Tier.WEAK), f"{'RSA' if algo < 4 else 'ECDH'} {'large' if big else 'small'} (PKESK estimate)"
	if algo in (16, 25):
		return Tier.WEAK, "ElGamal or X25519 (classical)"
	if algo == 26:  # X448 per RFC 9580; unconfirmed here
		return Tier.INTERIM, "X448 (not PQ)"
	if algo in (35, 36, 37):  # draft-ietf-openpgp-pqc ML-KEM ids: unconfirmed, so no PQ claim
		return Tier.UNKNOWN, "possible ML-KEM PKESK (ids unconfirmed); classify by hand"
	return Tier.UNKNOWN, f"unclassified PKESK algorithm {algo}"


class GpgKeyring:
	"""Weakest encryption key of a fingerprint from `gpg --with-colons` (public data only)."""

	def __init__(self, enabled: bool = True, gpg: str = "gpg"):
		self.enabled, self.gpg, self._c = enabled and shutil.which(gpg) is not None, gpg, {}

	def tier(self, fp: str) -> tuple[Tier | None, str]:
		if not self.enabled:
			return None, ""
		if fp not in self._c:
			try:
				o = subprocess.run([self.gpg, "--batch", "--no-tty", "--with-colons", "--list-keys", fp], stdin=subprocess.DEVNULL,
													 capture_output=True, timeout=20, env=child_env(), check=False)
				self._c[fp] = self._parse(o.stdout.decode("utf-8", "replace")) if o.returncode == 0 else (None, "")
			except (OSError, subprocess.SubprocessError):
				self._c[fp] = (None, "")
		return self._c[fp]

	@staticmethod
	def _parse(text: str) -> tuple[Tier | None, str]:
		tiers: list[tuple[Tier, str]] = []
		for ln in text.splitlines():
			f = ln.split(":")
			if len(f) < 17 or f[0] not in ("pub", "sub") or f[1] in ("r", "e", "i", "d") or "e" not in f[11]:
				continue
			a, bits = f[3], int(f[2] or 0)
			if a in ("1", "2", "3", "16", "20"):
				tiers.append((Tier.INTERIM if bits >= 4096 and a in ("1", "2", "3") else Tier.WEAK, f"RSA/ElGamal {bits}"))
			elif a == "18":
				tiers.append((Tier.INTERIM if any(x in f[16].lower() for x in ("384", "521", "448", "512")) else Tier.WEAK, f"ECDH {f[16]}"))
			else:
				tiers.append((Tier.UNKNOWN, f"algorithm {a}"))
		t = min(tiers, key=lambda x: x[0]) if tiers else None
		return (t[0], f"keyring: weakest encryption key {t[1]}") if t else (None, "")


def classify_pgp(fp: str, enc_armor: str | None = None, keyring: GpgKeyring | None = None) -> Recipient:
	fp = fp.replace(" ", "").upper()
	tiers: list[Tier] = []
	notes: list[str] = []
	if keyring:
		t, d = keyring.tier(fp)
		if t is not None:
			tiers.append(t)
			notes.append(d)
	pk = pgp_pkesk(enc_armor) if enc_armor else None
	if pk:
		t, d = _pkesk_tier(pk)
		tiers.append(t)
		notes.append(d)
	return Recipient("pgp", fp, min(tiers) if tiers else Tier.UNKNOWN, False, "; ".join(notes) or "pgp key not inspected (no keyring, no PKESK)")


# -- YAML subset parser
def _unescape_dq(s: str, ln: int) -> str:
	try:
		return json.loads('"' + s + '"')
	except ValueError:
		raise UnsupportedInput(ln, "unsupported escape in double-quoted scalar") from None


def _find_close(s: str, q: str, start: int) -> int:
	j = start
	while j < len(s):
		if q == '"' and s[j] == "\\":
			j += 2
			continue
		if s[j] == q:
			if q == "'" and s[j + 1 : j + 2] == "'":
				j += 2
				continue
			return j
		j += 1
	return -1


def _quoted(s: str, ln: int) -> tuple[str, str]:
	"""Parse a quoted scalar at the start of s; returns (value, remainder)."""
	q = s[0]
	j = _find_close(s, q, 1)
	if j < 0:
		raise UnsupportedInput(ln, "unterminated or multi-line quoted scalar")
	inner = s[1:j]
	return (_unescape_dq(inner, ln) if q == '"' else inner.replace("''", "'")), s[j + 1 :]


def _split_key(s: str, ln: int) -> tuple[str, str] | None:
	if s[0] in "\"'":
		j = _find_close(s, s[0], 1)
		if j < 0 or not (s[j + 1 : j + 2] == ":" and s[j + 2 : j + 3] in ("", " ")):
			return None
		return _quoted(s[: j + 1], ln)[0], s[j + 2 :].strip()
	if s[0] in "[{&*!|>%@`?":
		if s[0] == "?" and s[1:2] == " ":
			raise UnsupportedInput(ln, "complex mapping key")
		if s[0] in "&*!%@`":
			raise UnsupportedInput(ln, "anchor, tag or directive")
		return None
	m = re.search(r":(?:\s|$)", s)
	if not m or " #" in s[: m.start()]:
		return None
	return s[: m.start()].rstrip(), s[m.end() :].strip()


def _strip_comment(s: str) -> str:
	return s[: s.index(" #")].rstrip() if " #" in s else (s if not s.startswith("#") else "")


def _flow_depth(s: str) -> int:
	depth, q, i = 0, "", 0
	while i < len(s):
		c = s[i]
		if q:
			if c == "\\" and q == '"':
				i += 1
			elif c == q:
				q = ""
		elif c in "\"'":
			q = c
		elif c in "[{":
			depth += 1
		elif c in "]}":
			depth -= 1
		i += 1
	return depth


def _parse_flow(s: str, ln: int) -> object:
	pos = 0

	def ws() -> None:
		nonlocal pos
		while pos < len(s) and s[pos] in " \n\t":
			pos += 1

	def scalar(stop: str) -> str:
		nonlocal pos
		ws()
		if s[pos] in "\"'":
			v, rest = _quoted(s[pos:], ln)
			pos = len(s) - len(rest)
			return v
		if s[pos] in "&*!":
			raise UnsupportedInput(ln, "anchor or tag in flow collection")
		st = pos
		while pos < len(s) and s[pos] not in stop:
			pos += 1
		return s[st:pos].strip()

	def val() -> object:
		nonlocal pos
		ws()
		c = s[pos]
		if c in "[{":
			close = "]" if c == "[" else "}"
			pos += 1
			out_l: list = []
			out_d: dict = {}
			while True:
				ws()
				if s[pos] == close:
					pos += 1
					return out_l if c == "[" else out_d
				if c == "[":
					out_l.append(val())
				else:
					k = scalar(":,}")
					ws()
					if s[pos] != ":":
						raise UnsupportedInput(ln, "flow mapping entry without value")
					pos += 1
					out_d[k] = val()
				ws()
				if s[pos] == ",":
					pos += 1
				elif s[pos] != close:
					raise UnsupportedInput(ln, "malformed flow collection")
		return scalar(",]}")

	try:
		v = val()
		ws()
		if pos != len(s):
			raise UnsupportedInput(ln, "trailing text after flow collection")
		return v
	except IndexError:
		raise UnsupportedInput(ln, "unterminated flow collection") from None


class _Yaml:
	def __init__(self, text: str):
		self.l = text.replace("\r\n", "\n").split("\n")
		self.i = 0
		self.first = True

	def peek(self) -> tuple[int, str] | None:
		while self.i < len(self.l):
			raw = self.l[self.i]
			s = raw.lstrip(" ")
			if s == "" or s.startswith("#"):
				self.i += 1
				continue
			if s[0] == "\t":
				raise UnsupportedInput(self.i + 1, "tab indentation")
			if s.rstrip() in ("---", "..."):
				if self.first and s.rstrip() == "---":
					self.i += 1
					self.first = False
					continue
				raise UnsupportedInput(self.i + 1, "multi-document stream")
			if s[0] == "%":
				raise UnsupportedInput(self.i + 1, "directive")
			self.first = False
			return len(raw) - len(s), s
		return None

	def document(self) -> object:
		p = self.peek()
		node = None if p is None else self.node(p[0])
		if self.peek() is not None:
			raise UnsupportedInput(self.i + 1, "unexpected content after document")
		return node

	def node(self, ind: int) -> object:
		p = self.peek()
		assert p is not None
		i0, s = p
		if s.startswith("- ") or s == "-":
			return self.seq(i0)
		if _split_key(s, self.i + 1) is not None:
			return self.map(i0)
		ln = self.i + 1
		self.i += 1
		return self.value(s, i0 - 1, ln)

	def map(self, ind: int) -> dict:
		d: dict = {}
		while True:
			p = self.peek()
			if p is None or p[0] < ind:
				return d
			i0, s = p
			ln = self.i + 1
			if i0 > ind:
				raise UnsupportedInput(ln, "unexpected indentation")
			kv = None if s.startswith("- ") or s == "-" else _split_key(s, ln)
			if kv is None:
				raise UnsupportedInput(ln, "not a mapping entry")
			key, rest = kv
			if key in d:
				raise UnsupportedInput(ln, "duplicate mapping key")
			self.i += 1
			d[key] = self.value(rest, ind, ln)

	def seq(self, ind: int) -> list:
		out: list = []
		while True:
			p = self.peek()
			if p is None or p[0] != ind or not (p[1].startswith("- ") or p[1] == "-"):
				if p is not None and p[0] > ind:
					raise UnsupportedInput(self.i + 1, "unexpected indentation")
				return out
			rest = p[1][1:]
			content = rest.lstrip(" ")
			ln = self.i + 1
			if content == "" or content.startswith("#"):
				self.i += 1
				q = self.peek()
				out.append(self.node(q[0]) if q and q[0] > ind else None)
				continue
			new_ind = ind + 1 + (len(rest) - len(content))
			if content.startswith("- ") or _split_key(content, ln) is not None:
				self.l[self.i] = " " * new_ind + content
				out.append(self.node(new_ind))
			else:
				self.i += 1
				out.append(self.value(content, ind, ln))

	def value(self, rest: str, parent: int, ln: int) -> object:
		rest = rest.strip()
		if rest.startswith("#"):
			rest = ""
		if rest == "":
			p = self.peek()
			if p is None:
				return None
			if p[0] > parent:
				return self.node(p[0])
			if p[0] == parent and (p[1].startswith("- ") or p[1] == "-"):
				return self.seq(parent)
			return None
		c = rest[0]
		if c in "|>":
			return self.block(rest, parent, ln)
		if c in "[{":
			buf = rest
			while _flow_depth(buf) > 0:
				if self.i >= len(self.l):
					raise UnsupportedInput(ln, "unterminated flow collection")
				nxt = self.l[self.i].strip()
				self.i += 1
				if not nxt.startswith("#"):
					buf += "\n" + nxt
			return _parse_flow(buf, ln)
		if c in "\"'":
			v, tail = _quoted(rest, ln)
			if _strip_comment(tail.strip()) not in ("",) and not tail.strip().startswith("#"):
				raise UnsupportedInput(ln, "text after quoted scalar")
			return v
		if c in "&*!%@`":
			raise UnsupportedInput(ln, "anchor, alias, tag or reserved indicator")
		return _strip_comment(rest)

	def block(self, head: str, parent: int, ln: int) -> str:
		m = re.fullmatch(r"([|>])([+-]?)([1-9]?)\s*(#.*)?", head)
		if not m:
			raise UnsupportedInput(ln, "malformed block scalar header")
		chomp = m.group(2)
		lines: list[str] = []
		bi = parent + int(m.group(3)) if m.group(3) else None
		while self.i < len(self.l):
			raw = self.l[self.i]
			if raw.strip() == "":
				lines.append("")
				self.i += 1
				continue
			ind = len(raw) - len(raw.lstrip(" "))
			if bi is None:
				if ind <= parent:
					break
				bi = ind
			if ind < bi:
				break
			lines.append(raw[bi:])
			self.i += 1
		trail = 0
		while lines and lines[-1] == "":
			lines.pop()
			trail += 1
		text = "\n".join(lines)
		return text + ("" if chomp == "-" or not lines else "\n" * (1 + trail if chomp == "+" else 1))


def parse_yaml(text: str) -> object:
	return _Yaml(text).document()


# -- sops documents
@dataclasses.dataclass
class KeyGroup:
	recipients: list[Recipient]


@dataclasses.dataclass
class SopsMeta:
	groups: list[KeyGroup]
	threshold: int
	version: str | None = None
	lastmodified: str | None = None
	mac_enc: str | None = None
	unencrypted_suffix: str | None = None
	selective: bool = False  # encrypted_regex/encrypted_suffix/unencrypted_regex in use: plaintext leaves not judged


@dataclasses.dataclass(frozen=True)
class Leaf:
	path: tuple[str | int, ...]
	encrypted: bool
	sops_type: str | None
	enc: str | None  # full public ENC[...] string; compared, never printed


_IV = re.compile(r"iv:([^,\]]+)")
_TYPE = re.compile(r"type:(\w+)\]$")


@dataclasses.dataclass
class SopsDoc:
	fmt: str
	meta: SopsMeta
	leaves: list[Leaf]

	def has(self, path: tuple[str | int, ...]) -> bool:
		return any(lf.path == tuple(path) for lf in self.leaves)

	def keypaths(self) -> list[str]:
		return [format_keypath(lf.path) for lf in self.leaves]

	def plaintext_paths(self) -> list[str]:
		"""Plaintext leaves not covered by the unencrypted suffix; empty when selective encryption is in use."""
		if self.meta.selective:
			return []
		suf = self.meta.unencrypted_suffix
		return [format_keypath(lf.path) for lf in self.leaves
				if not lf.encrypted and not (suf and any(isinstance(c, str) and c.endswith(suf) for c in lf.path))]

	def enc_strings(self) -> set[str]:
		out = {lf.enc for lf in self.leaves if lf.enc}
		if self.meta.mac_enc:
			out.add(self.meta.mac_enc)
		return out

	def ivs(self) -> dict[tuple, str]:
		out: dict[tuple, str] = {lf.path: m.group(1) for lf in self.leaves if lf.enc and (m := _IV.search(lf.enc))}
		if self.meta.mac_enc and (m := _IV.search(self.meta.mac_enc)):
			out[("sops", "mac")] = m.group(1)
		return out


def detect_format(name: str) -> str | None:
	n = name.lower()
	if n.endswith(".json"):
		return "json"
	if n.endswith((".yaml", ".yml")):
		return "yaml"
	return None  # dotenv, ini, binary: not supported by the audit


def looks_like_sops(text: str, fmt: str | None) -> bool:
	if fmt == "yaml":
		return bool(re.search(r"^sops:\s*$", text, re.M)) and "mac:" in text
	if fmt == "json":
		return '"sops"' in text and '"mac"' in text
	return False


def _list(v: object) -> list:
	return v if isinstance(v, list) else []


def _group_from_meta(d: dict, keyring: GpgKeyring | None) -> KeyGroup:
	rs: list[Recipient] = []
	for e in _list(d.get("age")):
		if isinstance(e, dict) and isinstance(e.get("recipient"), str):
			rs.append(_combine_stanza(classify_recipient_string(e["recipient"]), e.get("enc") if isinstance(e.get("enc"), str) else None))
	for e in _list(d.get("pgp")):
		if isinstance(e, dict) and isinstance(e.get("fp"), str):
			rs.append(classify_pgp(e["fp"], e.get("enc") if isinstance(e.get("enc"), str) else None, keyring))
	for key, kind, build in (
		("kms", "aws-kms", lambda e: e.get("arn")),
		("gcp_kms", "gcp-kms", lambda e: e.get("resource_id")),
		("azure_kv", "azure-kv", lambda e: f"{e.get('vault_url')}/{e.get('name')}/{e.get('version')}"),
		("hc_vault", "hc-vault", lambda e: f"{e.get('vault_address')}/{e.get('engine_path')}/{e.get('key_name')}"),
		("hckms", "hckms", lambda e: e.get("key_id")),
	):
		for e in _list(d.get(key)):
			if isinstance(e, dict) and build(e):
				rs.append(classify_kms(kind, str(build(e))))
	return KeyGroup(rs)


def _walk(node: object, path: tuple, out: list[Leaf]) -> None:
	if isinstance(node, dict):
		for k, v in node.items():
			_walk(v, path + (str(k),), out)
	elif isinstance(node, list):
		for i, v in enumerate(node):
			_walk(v, path + (i,), out)
	elif node is not None:
		if isinstance(node, str) and node.startswith("ENC[") and node.endswith("]"):
			m = _TYPE.search(node)
			out.append(Leaf(path, True, m.group(1) if m else None, node))
		else:
			out.append(Leaf(path, False, None, None))  # value discarded: only the path stays


def parse_sops_text(text: str, fmt: str | None, keyring: GpgKeyring | None = None) -> SopsDoc:
	if fmt == "json":
		try:
			tree = json.loads(text)
		except ValueError:
			raise UnsupportedInput(0, "invalid JSON") from None
	elif fmt == "yaml":
		tree = parse_yaml(text)
	else:
		raise UnsupportedInput(0, "format not supported (yaml and json only)")
	if not isinstance(tree, dict) or not isinstance(tree.get("sops"), dict):
		raise UnsupportedInput(0, "no sops metadata block")
	sm: dict = tree["sops"]
	kg = sm.get("key_groups")
	if isinstance(kg, list) and kg:
		groups = [_group_from_meta(g, keyring) for g in kg if isinstance(g, dict)]
		try:
			thr = int(sm.get("shamir_threshold") or len(groups))
		except (TypeError, ValueError):
			raise UnsupportedInput(0, "invalid shamir_threshold") from None
	else:
		groups, thr = [_group_from_meta(sm, keyring)], 1
	meta = SopsMeta(groups, thr, _s(sm.get("version")), _s(sm.get("lastmodified")), _s(sm.get("mac")), _s(sm.get("unencrypted_suffix")),
					any(sm.get(k) for k in ("encrypted_suffix", "encrypted_regex", "unencrypted_regex", "encrypted_comment_regex", "unencrypted_comment_regex")))
	leaves: list[Leaf] = []
	_walk({k: v for k, v in tree.items() if k != "sops"}, (), leaves)
	return SopsDoc(fmt or "", meta, leaves)


def _s(v: object) -> str | None:
	return v if isinstance(v, str) else None


def parse_sops_file(path: str | Path, keyring: GpgKeyring | None = None) -> SopsDoc:
	try:
		text = Path(path).read_bytes().decode("utf-8")
	except (OSError, UnicodeDecodeError):
		raise UnsupportedInput(0, "unreadable or not UTF-8") from None
	return parse_sops_text(text, detect_format(str(path)), keyring)


# -- .sops.yaml
@dataclasses.dataclass
class CreationRule:
	index: int
	path_regex: str | None
	groups: list[KeyGroup]
	threshold: int


def _csv(v: object) -> list[str]:
	if isinstance(v, str):
		return [x.strip() for x in v.replace("\n", " ").split(",") if x.strip()]
	return [x.strip() for x in v if isinstance(x, str) and x.strip()] if isinstance(v, list) else []


def _group_from_config(d: dict, keyring: GpgKeyring | None) -> KeyGroup:
	rs = [classify_recipient_string(x) for x in _csv(d.get("age"))]
	rs += [classify_pgp(x, None, keyring) for x in _csv(d.get("pgp"))]
	for e in (_list(d.get("kms")) or _csv(d.get("kms"))):
		arn = e.get("arn") if isinstance(e, dict) else e
		if isinstance(arn, str):
			rs.append(classify_kms("aws-kms", arn.strip()))
	for e in _list(d.get("gcp_kms")):
		if isinstance(e, dict) and e.get("resource_id"):
			rs.append(classify_kms("gcp-kms", str(e["resource_id"])))
	for e in _list(d.get("azure_keyvault")):
		if isinstance(e, dict):
			rs.append(classify_kms("azure-kv", f"{e.get('vaultUrl')}/{e.get('key')}/{e.get('version')}"))
	for x in _csv(d.get("hc_vault_transit_uri")):
		rs.append(classify_kms("hc-vault", x))
	for x in _csv(d.get("hckms")):
		rs.append(classify_kms("hckms", x))
	return KeyGroup(rs)


def load_sops_config(path: str | Path, keyring: GpgKeyring | None = None) -> list[CreationRule]:
	try:
		tree = parse_yaml(Path(path).read_bytes().decode("utf-8"))
	except (OSError, UnicodeDecodeError):
		raise UnsupportedInput(0, "config unreadable or not UTF-8") from None
	rules = tree.get("creation_rules") if isinstance(tree, dict) else None
	if not isinstance(rules, list):
		raise UnsupportedInput(0, "no creation_rules list")
	out: list[CreationRule] = []
	for i, r in enumerate(rules):
		if not isinstance(r, dict):
			raise UnsupportedInput(0, "creation rule is not a mapping")
		kg = r.get("key_groups")
		groups = [_group_from_config(g, keyring) for g in kg if isinstance(g, dict)] if isinstance(kg, list) and kg else [_group_from_config(r, keyring)]
		try:
			thr = int(r.get("shamir_threshold") or (len(groups) if len(groups) > 1 else 1))
		except (TypeError, ValueError):
			raise UnsupportedInput(0, "invalid shamir_threshold") from None
		out.append(CreationRule(i, _s(r.get("path_regex")), groups, thr))
	return out


def match_rule(rules: list[CreationRule], rel_path: str) -> CreationRule | None:
	"""First rule whose path_regex matches (search semantics, like sops); no regex matches everything."""
	for r in rules:
		try:
			if not r.path_regex or re.search(r.path_regex, rel_path):
				return r
		except re.error:
			raise UnsupportedInput(0, "invalid path_regex in creation rule") from None
	return None


# -- verdicts
@dataclasses.dataclass
class Verdict:
	tier: Tier | None
	auth_dependent: bool
	weakest: list[Recipient]
	mixed: bool
	notes: list[str]

	def is_pq(self) -> bool:
		return self.tier == Tier.PQ_HYBRID and not self.auth_dependent

	def comparable(self, other: "Verdict") -> bool:
		return not self.auth_dependent and not other.auth_dependent


def verdict(groups: list[KeyGroup], threshold: int = 1) -> Verdict:
	"""File tier = element threshold-1 of the ascending group tiers (design 0.1); each group = its weakest recipient."""
	notes: list[str] = []
	allr = [r for g in groups for r in g.recipients]
	if not allr:
		return Verdict(Tier.UNKNOWN, False, [], False, ["no recipients"])
	auth = any(r.auth_dependent for r in allr)
	gt: list[tuple[Tier, list[Recipient], bool]] = []  # (group tier, its weakest recipients, group mixes PQ and non-PQ)
	sym_only = 0
	for g in groups:
		asym = [r for r in g.recipients if r.tier is not None]
		if not g.recipients:
			notes.append("empty key group")
		elif not asym:
			sym_only += 1
		else:
			t = min(r.tier for r in asym)
			npq = sum(r.tier == Tier.PQ_HYBRID for r in asym)
			gt.append((t, [r for r in asym if r.tier == t], 0 < npq < len(asym)))
	n = len(groups)
	if threshold < 1 or threshold > n:
		notes.append("shamir threshold out of range; clamped")
		threshold = max(1, min(threshold, n))
	gt.sort(key=lambda x: x[0])
	idx = threshold - sym_only - 1  # symmetric-only groups are assumed openable through their auth path
	if idx < 0 or not gt:
		tier, weakest = None, []
	else:
		idx = min(idx, len(gt) - 1)
		tier = gt[idx][0]
		weakest = [r for _, rs, _ in gt[: idx + 1] for r in rs if r.tier == tier]
	# mixed = a group whose weakest member decides the file tier holds PQ and non-PQ recipients: its PQ recipient
	# protects nothing. A mixed group weaker or stronger than the file tier does not decide and is not flagged
	# (recipient-classes.md, sections 4 and 5). Ties: every group with the file tier can be the one an attacker breaks.
	mixed = tier is not None and any(m for t, _, m in gt if t == tier)
	if mixed:
		notes.append("mixed recipients: a non-PQ recipient in a deciding key group opens that group's share alone")
	if auth:
		notes.append("symmetric key service: strength is its authentication path (unknown)")
	return Verdict(tier, auth, weakest, mixed, notes)


# -- data-key axis
class KeyState(enum.Enum):
	FRESH = "fresh"
	CARRIED = "carried"
	ROTATED = "rotated"
	UNDETERMINABLE = "undeterminable"
	NO_HISTORY = "no-history"


def boundary_state(prev: SopsDoc, cur: SopsDoc) -> KeyState:
	"""Design 0.3: same ENC string -> carried; same iv with different data -> rotated; else undeterminable."""
	if prev.enc_strings() & cur.enc_strings():
		return KeyState.CARRIED
	pi = prev.ivs()
	if any(pi.get(p) == iv for p, iv in cur.ivs().items()):
		return KeyState.ROTATED
	return KeyState.UNDETERMINABLE


@dataclasses.dataclass
class RevInfo:
	sha: str
	parents: list[str]
	doc: SopsDoc | None
	verdict: Verdict | None
	state: KeyState
	exposed: bool
	note: str = ""
	absent: bool = False


def _git(repo: Path, *args: str, check: bool = True) -> bytes:
	try:
		p = subprocess.run(["git", "-C", str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, env=child_env(), check=False)
	except OSError:
		raise ToolMissing("git not found") from None
	if check and p.returncode != 0:
		raise SopsError("git failed", EXIT_FINDINGS)
	return p.stdout if p.returncode == 0 else b""


def git_available(repo: Path) -> bool:
	try:
		return subprocess.run(["git", "-C", str(repo), "rev-parse", "--git-dir"], stdin=subprocess.DEVNULL, capture_output=True,
							 env=child_env(), check=False).returncode == 0
	except OSError:
		return False


def rev_list(repo: Path, rel: str, revs: list[str]) -> list[tuple[str, list[str]]]:
	"""Revisions that touched rel, newest first, with history-simplified parents."""
	out = _git(repo, "rev-list", "--parents", "--topo-order", *revs, "--", rel, check=False).decode()
	return [(ln.split()[0], ln.split()[1:]) for ln in out.splitlines() if ln.strip()]


def _blob(repo: Path, rev: str, rel: str) -> bytes | None:
	p = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", f"{rev}:{rel}"], stdin=subprocess.DEVNULL, capture_output=True,
					 env=child_env(), check=False)
	return p.stdout if p.returncode == 0 else None


def _doc_for(repo: Path, rev: str, rel: str, keyring: GpgKeyring | None, cache: dict) -> tuple[SopsDoc | None, bool, str]:
	key = (rev, rel)
	if key not in cache:
		raw = _blob(repo, rev, rel)
		if raw is None:
			cache[key] = (None, True, "absent")
		else:
			try:
				cache[key] = (parse_sops_text(raw.decode("utf-8"), detect_format(rel), keyring), False, "")
			except (UnsupportedInput, UnicodeDecodeError) as e:
				cache[key] = (None, False, f"unparsed: {getattr(e, 'reason', 'not UTF-8')}")
	return cache[key]


def _derive(sha: str, parents: list[str], doc: SopsDoc | None, absent: bool, note: str, done: dict[str, RevInfo]) -> RevInfo:
	if absent:
		return RevInfo(sha, parents, None, None, KeyState.FRESH, False, note, True)
	if doc is None:
		return RevInfo(sha, parents, None, None, KeyState.UNDETERMINABLE, True, note)
	v = verdict(doc.meta.groups, doc.meta.threshold)
	pinfo = [done[p] for p in parents if p in done and not done[p].absent]
	if not pinfo:
		return RevInfo(sha, parents, doc, v, KeyState.FRESH, not v.is_pq())
	states, exposed = [], False
	for p in pinfo:
		st = KeyState.UNDETERMINABLE if p.doc is None else boundary_state(p.doc, doc)
		states.append(st)
		if p.exposed and st != KeyState.ROTATED:
			exposed = True
	exposed = exposed or not v.is_pq()
	order = [KeyState.CARRIED, KeyState.UNDETERMINABLE, KeyState.ROTATED]
	return RevInfo(sha, parents, doc, v, min(states, key=order.index), exposed)


def history_for(repo: Path, rel: str, revs: list[str], keyring: GpgKeyring | None = None, cache: dict | None = None) -> list[RevInfo]:
	"""Per-revision verdict and data-key exposure of one path, oldest first (design 0.3)."""
	cache = {} if cache is None else cache
	done: dict[str, RevInfo] = {}
	out: list[RevInfo] = []
	for sha, parents in reversed(rev_list(repo, rel, revs)):
		doc, absent, note = _doc_for(repo, sha, rel, keyring, cache)
		done[sha] = ri = _derive(sha, parents, doc, absent, note, done)
		out.append(ri)
	return out


def file_key_state(repo: Path, rel_path: str, rev: str = "HEAD", keyring: GpgKeyring | None = None) -> tuple[KeyState, bool]:
	"""(state, exposed) of the data key of rel_path at rev. rev='WORKTREE' treats the file on disk as the next
	revision after HEAD (what add-secret must gate on after an uncommitted updatekeys and rotate)."""
	if not git_available(repo):
		return KeyState.NO_HISTORY, False
	wt = rev == "WORKTREE"
	chain = history_for(repo, rel_path, ["HEAD" if wt else rev], keyring)
	tip = next((r for r in reversed(chain)), None)
	if wt:
		try:
			doc = parse_sops_file(repo / rel_path, keyring)
		except UnsupportedInput:
			return KeyState.UNDETERMINABLE, True
		if tip is None or tip.absent:
			v = verdict(doc.meta.groups, doc.meta.threshold)
			return (KeyState.NO_HISTORY, False) if v.is_pq() or tip is None else (KeyState.FRESH, True)
		if _blob(repo, tip.sha, rel_path) == (repo / rel_path).read_bytes():
			return tip.state, tip.exposed
		ri = _derive("WORKTREE", [tip.sha], doc, False, "", {tip.sha: tip})
		return ri.state, ri.exposed
	if tip is None or tip.absent:
		return KeyState.NO_HISTORY, False
	return tip.state, tip.exposed


def diff_recipients(rule_groups: list[KeyGroup], file_groups: list[KeyGroup]) -> tuple[list[Recipient], list[Recipient]]:
	"""(added, removed): recipients in the rule but not the file, and the reverse (by identity, all groups)."""
	have = {r.ident for g in file_groups for r in g.recipients}
	want = {r.ident for g in rule_groups for r in g.recipients}
	added = [r for g in rule_groups for r in g.recipients if r.ident not in have]
	removed = [r for g in file_groups for r in g.recipients if r.ident not in want]
	return added, removed


def new_readers(src: SopsMeta, dst: SopsMeta) -> list[Recipient]:
	have = {r.ident for g in src.groups for r in g.recipients}
	return [r for g in dst.groups for r in g.recipients if r.ident not in have]


# -- records (design 0.9)
@dataclasses.dataclass
class LedgerRow:
	file: str
	key_path: str
	commit: str
	date: str
	note: str


def _fenced_free(text: str) -> list[str]:
	out, fence = [], False
	for ln in text.splitlines():
		if ln.lstrip().startswith(("```", "~~~")):
			fence = not fence
		elif not fence:
			out.append(ln)
	return out


def find_marker_file(repo: Path, marker: str) -> Path | None:
	"""Tracked Markdown file with the marker alone on a line, outside code fences. More than one -> Refused(usage)."""
	pat = "^" + re.escape(marker) + "[[:space:]]*$"
	out = _git(repo, "grep", "-l", "-E", "-e", pat, "--", "*.md", check=False).decode().splitlines()
	hits = []
	for rel in out:
		try:
			lines = _fenced_free((repo / rel).read_text(encoding="utf-8"))
		except (OSError, UnicodeDecodeError):
			continue
		if any(ln.strip() == marker for ln in lines):
			hits.append(repo / rel)
	if len(hits) > 1:
		raise Refused(f"marker {marker} found in {len(hits)} files; pass --records FILE", EXIT_USAGE)
	return hits[0] if hits else None


def _table_rows(path: Path, name: str) -> list[list[str]]:
	begin, end = f"<!-- {name}:begin -->", f"<!-- {name}:end -->"
	rows, inside = [], False
	for ln in _fenced_free(Path(path).read_text(encoding="utf-8")):
		s = ln.strip()
		if s == begin:
			inside = True
		elif s == end:
			break
		elif inside and s.startswith("|"):
			cells = [c.strip().strip("`") for c in s.strip("|").split("|")]
			if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
				rows.append(cells)
	return rows[1:]  # first row is the header


_EMPTY = {"", "-", "—", "–"}


def load_plain_keys(path: Path) -> set[str]:
	return {r[0] for r in _table_rows(path, "sops-plain-keys") if r and r[0] not in _EMPTY}


def load_clearances(path: Path) -> list[tuple[str, str, datetime.date]]:
	out = []
	for r in _table_rows(path, "sops-clearance"):
		if len(r) >= 3 and r[0] not in _EMPTY and r[1] not in _EMPTY:
			try:
				out.append((r[0], r[1], datetime.date.fromisoformat(r[2])))
			except ValueError:
				continue  # empty or malformed date: not a clearance
	return out


def load_ledger(path: Path) -> list[LedgerRow]:
	return [LedgerRow(r[0], r[1], r[2], r[3] if len(r) > 3 else "", r[4] if len(r) > 4 else "")
			for r in _table_rows(path, "sops-ledger") if len(r) >= 3 and r[0] not in _EMPTY and r[1] not in _EMPTY and r[2] not in _EMPTY]


# -- key paths
def parse_keypath(s: str) -> tuple[str, ...]:
	"""Slash-separated key path. Refuses empty parts, quotes, backslashes, control characters and all-digit parts (list indices)."""
	if not s or '"' in s or "\\" in s or any(ord(c) < 32 or ord(c) == 127 for c in s) or "//" in s or s.startswith("/") or s.endswith("/"):
		raise Refused("invalid key path", EXIT_USAGE)
	parts = tuple(s.split("/"))
	if any(p.isdigit() for p in parts):
		raise Refused("list indices in key paths are not supported", EXIT_USAGE)
	return parts


def sops_index(path: tuple[str | int, ...]) -> str:
	return "".join(f"[{p}]" if isinstance(p, int) else f'["{p}"]' for p in path)


def format_keypath(path: tuple[str | int, ...]) -> str:
	return "/".join(str(p) for p in path)


# -- sops runner
def child_env() -> dict[str, str]:
	return {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}


def sops_path(test_bin: str | None = None) -> str:
	tb = test_bin or TEST_SOPS_BIN
	if tb:
		real, tmp = os.path.realpath(tb), os.path.realpath(tempfile.gettempdir())
		if not real.startswith(tmp + os.sep):
			raise Refused("--test-sops-bin must live under the temp directory", EXIT_USAGE)
		return real
	found = shutil.which("sops", path=child_env().get("PATH"))
	if not found:
		raise ToolMissing("sops not found on PATH")
	return os.path.realpath(found)


def _ver(text: str) -> tuple[int, int, int] | None:
	m = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
	return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def _run_version(cmd: list[str]) -> tuple[int, int, int] | None:
	try:
		p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, timeout=20, env=child_env(), check=False)
	except (OSError, subprocess.SubprocessError):
		return None
	return _ver((p.stdout + p.stderr).decode("utf-8", "replace")) if p.returncode == 0 else None


def sops_version() -> tuple[int, int, int] | None:
	return _run_version([sops_path(), "--version", "--disable-version-check"])


def tool_report() -> dict:
	rep: dict = {"warnings": []}
	try:
		sv = sops_version()
		rep["sops"] = {"path": sops_path(), "version": ".".join(map(str, sv)) if sv else None, "supports_pq": bool(sv and sv >= MIN_SOPS)}
	except SopsError:
		sv, rep["sops"] = None, {"path": None, "version": None, "supports_pq": False}
	if not (sv and sv >= MIN_SOPS):
		rep["warnings"].append("sops missing, unreadable or older than 3.12.1 (no age1pq1 recipients)")
	for name, minimum in (("age", None), ("age-plugin-tagpq", None), ("age-plugin-se", (0, 3, 0)), ("age-plugin-yubikey", (0, 6, 0))):
		exe = shutil.which(name, path=child_env().get("PATH"))
		v = _run_version([exe, "--version"]) if exe else None
		rep[name] = {"found": exe is not None, "version": ".".join(map(str, v)) if v else None}
		if minimum and v and v < minimum:
			rep["warnings"].append(f"{name} {rep[name]['version']} is older than {'.'.join(map(str, minimum))} (no usable PQ support)")
	return rep


def _ignore_sigs() -> None:  # runs in the child between fork and exec; Go keeps an inherited SIG_IGN for these two
	signal.signal(signal.SIGINT, signal.SIG_IGN)
	signal.signal(signal.SIGHUP, signal.SIG_IGN)


def _plan_allowed(args: list[str], stdin: bytes | None) -> bool:
	return bool(args) and (args[0] == "--version" or (args[0] == "encrypt" and stdin is not None and stdin.strip() == b"{}"
													and "--filename-override" in args))


def run_sops(args: list[str], *, config: str | Path, cwd: str | Path, stdin: bytes | None = None, capture_stdout: bool = False,
			mutating: bool = False, backup_run: "BackupRun | None" = None, files: tuple | list = ()) -> bytes:
	"""Run sops with --config first. `files` are saved to backup_run before a mutating call."""
	args = list(args)
	if PLAN_ONLY and not _plan_allowed(args, stdin):
		raise Refused("plan mode: this sops call is not allowed")
	if mutating:
		if backup_run is None:
			raise Refused("mutating sops call without a backup run")
		for f in files:
			backup_run.save(Path(f) if os.path.isabs(f) else Path(cwd) / f)
	cmd = [sops_path(), "--config", str(config), *args]
	try:
		p = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.DEVNULL if stdin is None else subprocess.PIPE, stdout=subprocess.PIPE,
							stderr=subprocess.PIPE, env=child_env(), preexec_fn=_ignore_sigs, close_fds=True)
	except OSError:
		raise ToolMissing("sops could not be started") from None
	out, err = p.communicate(stdin)
	if p.returncode != 0:
		lines = sanitize_stderr(err, p.returncode)
		raise SopsError(f"sops failed (exit {p.returncode}): " + (lines[0] if lines else "no message"), p.returncode, lines)
	return out if capture_stdout else b""


# -- sanitizer (design 3a)
_RE_AGE = re.compile(r"\bage1[0-9a-z]{30,}\b")
_RE_SSH = re.compile(r"\bssh-(?:rsa|ed25519) [A-Za-z0-9+/=]{40,}(?: [^\s\"']+)?")
_RE_FP = re.compile(r"\b[0-9A-Fa-f]{40}\b")


def shorten_tokens(text: str) -> str:
	def age(m: re.Match) -> str:
		return Recipient("age-x25519" if False else "age", m.group(0), None, False, "").short()

	def ssh(m: re.Match) -> str:
		parts = m.group(0).split()
		return f"{parts[0]} …{parts[1][-12:]}"

	text = _RE_AGE.sub(age, text)
	text = _RE_SSH.sub(ssh, text)
	return _RE_FP.sub(lambda m: m.group(0)[-16:].upper(), text)


_R = r"(?:age1(?:[0-9a-z]+1)?[0-9a-z]{8}…[0-9a-z]{8}|ssh-(?:rsa|ed25519) …[A-Za-z0-9+/=]{12}|[0-9A-F]{16})"
_TS = r"(?:\d{4}/\d\d/\d\d \d\d:\d\d:\d\d )?"
_base = os.path.basename
_ID = lambda m: m.string
_PATTERNS: list[tuple[re.Pattern, Callable[[re.Match], str]]] = [
	(re.compile(_TS + r"Syncing keys for file (?P<p>.+)"), lambda m: f"syncing keys for {_base(m['p'])}"),
	(re.compile(_TS + r"File (?P<p>.+) synced with new keys"), lambda m: f"{_base(m['p'])}: synced with new keys"),
	(re.compile(_TS + r"File (?P<p>.+) already up to date"), lambda m: f"{_base(m['p'])}: already up to date"),
	(re.compile(r"The following changes will be made to the file's groups:"), _ID),
	(re.compile(r"Group \d+"), _ID),
	(re.compile(r"    " + _R), lambda m: m.string.strip() and "  " + m.string.strip()),
	(re.compile(r"[+-]{3} " + _R), _ID),
	(re.compile(r"Failed to get the data key required to decrypt the SOPS file\."), _ID),
	(re.compile(r"Group \d+: FAILED"), _ID),
	(re.compile(r"  " + _R + r": FAILED"), lambda m: m.string.strip()),
	(re.compile(r"Recovery failed because no master key was able to decrypt the file\. In"), _ID),
	(re.compile(r"order for SOPS to recover the file, at least one key has to be successful,"), _ID),
	(re.compile(r"but none were\."), _ID),
	(re.compile(r"Value for --set is not valid JSON"), _ID),
	(re.compile(r"error loading config: no matching creation rules found"), _ID),
	(re.compile(r"Error: must specify --filename-override when reading from stdin"), _ID),
	(re.compile(r"sops metadata not found"), _ID),
	(re.compile(r"Key not found: (?P<k>[^\s\"'\\]{1,200})"), _ID),
	(re.compile(r"stat (?P<p>.+): no such file or directory"), lambda m: f"file not found: {_base(m['p'])}"),
	(re.compile(r"MAC mismatch\. File has [0-9A-Fa-f]+, computed [0-9A-Fa-f]+"), lambda m: "MAC mismatch (details withheld)"),
	(re.compile(r"failed to parse input as Bech32-encoded age public key: malformed recipient \".*\": .*"), lambda m: "malformed age recipient (text withheld)"),
	(re.compile(r"Could not generate data key: \[failed to encrypt new data key with master key \"" + _R + r"\": failed to create writer for "
				r"encrypting sops data key with age: failed to wrap key for recipient #\d+: (?P<n>[a-z0-9-]+) plugin: couldn't start plugin: "
				r"\"(?P=n)\" plugin not found: exec: \"age-plugin-(?P=n)\": executable file not found in \$PATH\]"),
	lambda m: f"age plugin {m['n']} not found on PATH (needed to encrypt to this recipient)"),
	(re.compile(_TS + r"age: (?P<n>[a-z0-9-]+) plugin: (?P<t>.{0,400})"), lambda m: f"age plugin {m['n']}: {m['t'][:160]}"),
]
_CONT = re.compile(r"(?:    - \||      \|) (?P<t>.*)")
_VOCAB = set("""failed to load age identities did not find keys in locations and create reader for decrypting sops data key with identity
match any of the recipients incorrect recipient block sops_age_ssh_private_key_file sops_age_ssh_private_key_cmd sops_age_key sops_age_key_file
sops_age_key_cmd""".split())
_PATHTOK = re.compile(r"'?(?:/[A-Za-z0-9._@+~=-]+)+/?'?[,.]*|Support(?:/[A-Za-z0-9._@+~=-]+)+'?[,.]*")


def _cont_ok(t: str) -> bool:
	return all(_PATHTOK.fullmatch(w) or w.strip("',.:").lower() in _VOCAB for w in t.split())


def sanitize_stderr(raw: bytes, rc: int) -> list[str]:
	"""Allow-list per measured line kind; everything else is withheld and counted (design 3a)."""
	text = raw.decode("utf-8", "replace")
	if rc == 51 or re.search(r"^MAC mismatch\.", text, re.M):
		return ["MAC mismatch (details withheld)"]
	out: list[str] = []
	withheld = 0
	for ln in text.splitlines():
		if not ln.strip():
			continue
		s = shorten_tokens(ln.rstrip())
		shown = None
		for rx, fmt in _PATTERNS:
			if (m := rx.fullmatch(s)):
				shown = fmt(m)
				break
		if shown is None and (m := _CONT.fullmatch(s)) and _cont_ok(m["t"]):
			shown = "  " + m["t"]
		if shown is None:
			withheld += 1
		else:
			out.append(shown if len(shown) <= 300 else shown[:299] + "…")
	if withheld:
		out.append(f"({withheld} further sops message line(s) withheld)")
	return out


# -- decrypt in memory (user-run apply only)
def decrypt_tree(file: str | Path, *, config: str | Path, cwd: str | Path) -> object:
	raw = run_sops(["decrypt", "--output-type", "json", str(file)], config=config, cwd=cwd, capture_stdout=True)
	try:
		return json.loads(raw)
	except ValueError:
		raise SopsError("decrypt output is not JSON", EXIT_VERIFY) from None


def get_in(tree: object, path: tuple[str | int, ...]) -> object:
	for p in path:
		try:
			tree = tree[p]
		except (KeyError, IndexError, TypeError):
			raise KeyError("key path not present") from None
	return tree


def without_leaf(tree: object, path: tuple[str | int, ...]) -> object:
	"""Copy of tree without the leaf; empty parent maps stay (that is what `sops unset` leaves)."""
	if not path or any(isinstance(p, int) for p in path):
		raise Refused("only map keys can be removed", EXIT_USAGE)
	t = copy.deepcopy(tree)
	parent = get_in(t, path[:-1])
	if not isinstance(parent, dict) or path[-1] not in parent:
		raise KeyError("key path not present")
	del parent[path[-1]]
	return t


def value_digest(v: object) -> bytes:
	return hashlib.sha256(json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).digest()


def same_value(a: object, b: object) -> bool:
	return hmac.compare_digest(value_digest(a), value_digest(b))


# -- terminal, values, confirmation
# Environment markers of coding agents. This is an accident guard, not a security boundary: an agent can unset them, and the
# code prompt cannot tell a human from a program that owns a pty (finding of 2026-12-06). Names beyond CLAUDECODE are unconfirmed.
AGENT_ENV_MARKERS = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CODEX_SANDBOX", "CODEX_THREAD_ID", "OPENCODE", "GEMINI_CLI")


def refuse_agent_environment() -> None:
	found = [k for k in AGENT_ENV_MARKERS if os.environ.get(k)]
	if found:
		raise Refused("apply must run in the user's own terminal, not inside a coding agent (found " + ", ".join(found) + ")")


def tty_open() -> int:
	refuse_agent_environment()
	try:
		return os.open("/dev/tty", os.O_RDWR | os.O_NOCTTY)
	except OSError:
		raise ChannelError("no controlling terminal (/dev/tty is not available)") from None


def _tty_line(fd: int, limit: int = 1 << 20) -> bytes:
	buf = b""
	while len(buf) < limit:
		c = os.read(fd, 1)
		if not c or c == b"\n":
			return buf if c else (buf or b"\x00EOF")
		buf += c
	return buf


def read_value(*, use_stdin: bool, chomp: bool, confirm: bool = True) -> str:
	"""The value, from stdin (never a terminal) or from /dev/tty without echo (never getpass)."""
	if use_stdin:
		if sys.stdin.isatty():
			raise ChannelError("--stdin needs a pipe or a file on stdin, not a terminal")
		raw = sys.stdin.buffer.read()
		if chomp and raw.endswith(b"\n"):
			raw = raw[:-1]
	else:
		fd = tty_open()
		try:
			old = termios.tcgetattr(fd)
		except termios.error:
			os.close(fd)
			raise ChannelError("/dev/tty is not a terminal") from None
		quiet = list(old)
		quiet[3] &= ~(termios.ECHO | termios.ECHONL)
		try:
			termios.tcsetattr(fd, termios.TCSAFLUSH, quiet)
			os.write(fd, b"Value (no echo): ")
			first = _tty_line(fd)
			os.write(fd, b"\r\n")
			if confirm:
				os.write(fd, b"Again: ")
				second = _tty_line(fd)
				os.write(fd, b"\r\n")
				if not hmac.compare_digest(first, second):
					raise ChannelError("the two entries differ")
		finally:
			termios.tcsetattr(fd, termios.TCSAFLUSH, old)
			os.close(fd)
		if first == b"\x00EOF" or len(first) >= 1000:
			raise ChannelError("no value, or too long for terminal line input (use --stdin)")
		raw = first.rstrip(b"\r")
	if not raw:
		raise ChannelError("empty value")
	try:
		return raw.decode("utf-8")
	except UnicodeDecodeError:
		raise ChannelError("value is not valid UTF-8") from None


def confirm_apply(header_lines: list[str]) -> None:
	"""Show a random 4-hex code on /dev/tty only; the user must type it back."""
	fd = tty_open()
	try:
		code = secrets.token_hex(2)
		os.write(fd, ("\r\n".join(header_lines) + f"\r\nType {code} to confirm (anything else aborts): ").encode("utf-8", "replace"))
		got = _tty_line(fd).strip()
		os.write(fd, b"\r\n")
	finally:
		os.close(fd)
	if got != code.encode():
		raise Refused("not confirmed")


@contextlib.contextmanager
def private_tempdir(repo: Path) -> Iterator[Path]:
	d = Path(tempfile.mkdtemp(prefix="sops-secrets-"))  # mkdtemp: mode 0700
	try:
		if os.path.realpath(d).startswith(os.path.realpath(repo) + os.sep):
			raise Refused("temporary directory would be inside the repository", EXIT_USAGE)
		yield d
	finally:
		shutil.rmtree(d, ignore_errors=True)


# -- backups (design 0.12)
def _backup_base() -> Path:
	return Path(tempfile.gettempdir()) / "sops-secrets" / "backups"


def _sha256_file(p: Path) -> str:
	return hashlib.sha256(p.read_bytes()).hexdigest()


class BackupRun:
	"""Ciphertext copies in $TMPDIR/sops-secrets/backups/<UTC stamp>-<script>-<pid>/ (0700), manifest.tsv, RECOVERY.txt."""

	def __init__(self, script: str):
		base = _backup_base()
		base.mkdir(parents=True, exist_ok=True)
		for d in (base.parent, base):
			os.chmod(d, 0o700)
		stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
		self.dir = base / f"{stamp}-{re.sub(r'[^A-Za-z0-9_.-]', '_', script)}-{os.getpid()}"
		self.dir.mkdir(mode=0o700)
		self.entries: list[tuple[Path, Path, str, int, int]] = []  # copy, original, sha256, size, mode

	def save(self, path: Path) -> Path:
		path = Path(os.path.abspath(path))
		copy_p = self.dir / f"{len(self.entries):02d}-{path.name}"
		data = path.read_bytes()
		fd = os.open(copy_p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
		with os.fdopen(fd, "wb") as f:
			f.write(data)
			f.flush()
			os.fsync(f.fileno())
		self.entries.append((copy_p, path, hashlib.sha256(data).hexdigest(), len(data), path.stat().st_mode & 0o777))
		(self.dir / "manifest.tsv").write_text("".join(f"{h}\t{n}\t{o}\n" for _, o, h, n, _ in self.entries), encoding="utf-8")
		return copy_p

	def restore(self, path: Path) -> None:
		"""Atomically put back the most recent copy of path."""
		path = Path(os.path.abspath(path))
		for copy_p, orig, h, _, mode in reversed(self.entries):
			if orig == path:
				if _sha256_file(copy_p) != h:
					raise SopsError("backup copy does not match its manifest", EXIT_VERIFY)
				tmp = path.with_name(f".{path.name}.restore.{os.getpid()}")
				fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
				with os.fdopen(fd, "wb") as f:
					f.write(copy_p.read_bytes())
					f.flush()
					os.fsync(f.fileno())
				os.replace(tmp, path)
				return
		raise KeyError("no backup for this path")

	def commit_success(self) -> None:
		shutil.rmtree(self.dir, ignore_errors=True)

	def keep(self) -> str:
		lines = [f"Backup run directory: {self.dir}", "Restore commands (ciphertext copies, oldest first; the last one for a file is the newest):"]
		lines += [f"  cp -p -- {shlex.quote(str(c))} {shlex.quote(str(o))}" for c, o, *_ in self.entries]
		text = "\n".join(lines) + "\n"
		(self.dir / "RECOVERY.txt").write_text(text, encoding="utf-8")
		return text


def leftover_backup_runs() -> list[Path]:
	base = _backup_base()
	return sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []


# -- process and output
def isolate_interpreter(script: str | None = None) -> None:
	"""Re-exec under `python -I` without PYTHON* variables. The scripts inline the same guard before importing us."""
	if sys.flags.isolated:
		return
	os.execve(sys.executable, [sys.executable, "-I", script or os.path.abspath(sys.argv[0]), *sys.argv[1:]], child_env())


def rotate_command(repo: Path, cfg: Path, rel: str) -> str:
	"""The command the user must run to rotate one file: from the repo root, with the global --config flag before the subcommand."""
	return f"cd {shlex.quote(str(repo))} && sops --config {shlex.quote(str(cfg))} rotate -i {shlex.quote(rel)}"


def repo_root(start: str | Path) -> Path:
	start = Path(start).resolve()
	out = _git(start if start.is_dir() else start.parent, "rev-parse", "--show-toplevel", check=False).decode().strip() if git_available(start if start.is_dir() else start.parent) else ""
	if out:
		return Path(out)
	for d in (start, *start.parents):
		if (d / ".sops.yaml").exists():
			return d
	return start


def install_signal_flag() -> Callable[[], int | None]:
	flag: list[int] = []
	for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
		signal.signal(s, lambda sig, _f: flag.append(sig))

	def got() -> int | None:
		return {signal.SIGINT: EXIT_SIGINT, signal.SIGTERM: EXIT_SIGTERM, signal.SIGHUP: EXIT_SIGINT}[flag[0]] if flag else None

	return got


class Reporter:
	"""Human lines on stdout, or one JSON object (schema 1) with --json. Never carries values."""

	def __init__(self, json_mode: bool, apply: bool = False):
		if apply and not json_mode and not sys.stdout.isatty():
			raise ChannelError("apply without --json needs stdout to be a terminal")
		self.json_mode, self.data, self.messages = json_mode, {}, []

	def line(self, text: str = "") -> None:
		self.messages.append(text)
		if not self.json_mode:
			print(text)

	def warn(self, text: str) -> None:
		self.messages.append("warning: " + text)
		print("warning: " + text, file=sys.stderr)

	def set(self, key: str, value: object) -> None:
		self.data[key] = value

	def finish(self, code: int) -> int:
		if self.json_mode:
			print(json.dumps({"schema": 1, **self.data, "messages": self.messages, "exit": code}, ensure_ascii=False))
		return code


_TEST_FLAG = re.compile(r"--test-sops-bin(?:=.*)?$")


def apply_command(argv: list[str], cwd: str | Path | None = None, pipe: str = "") -> str:
	"""The command the user runs to apply: argv[0] is the script path. Hidden test flags are dropped, --apply is added.

	The line starts with `cd <cwd> && `, because the user runs it in a new terminal window that starts in $HOME,
	and the arguments keep the relative paths the plan was given. `pipe` (a shell fragment such as "pbpaste")
	goes after the cd, so that it feeds the script and not the cd."""
	where = os.path.abspath(cwd if cwd is not None else os.getcwd())
	script, rest, i = os.path.abspath(argv[0]), [], 1
	while i < len(argv):
		a = argv[i]
		if _TEST_FLAG.match(a):
			i += 1 if "=" in a else 2
			continue
		if a != "--apply":
			rest.append(a)
		i += 1
	run = " ".join(shlex.quote(x) for x in ["uv", "run", "--frozen", script, *rest, "--apply"])
	return f"cd {shlex.quote(where)} && " + (f"{pipe} | " if pipe else "") + run
