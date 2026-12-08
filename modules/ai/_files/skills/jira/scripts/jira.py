#!/usr/bin/env -S uv --quiet run --frozen --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "httpx>=0.27",
# ]
# [tool.uv]
# exclude-newer = "30 days"
# ///
"""JIRA Cloud ticket control via the REST API v2.

Fills the gaps the Atlassian MCP leaves open — most importantly ARBITRARY status
transitions (the MCP cannot reach every workflow status), plus a predictable v2
wiki-markup comment/description body (the MCP mangles Markdown), assignee changes,
issue creation and attachment upload/embed. Talks to Jira REST v2 directly with
httpx; works from ANY directory (no git, no `bb`).

Three operation tiers, gated by global flags (see main()):
  * read      — no flag (whoami/get/status/transitions/comments/user/users/search/
                links/epic/attachments/download/undo --list)
  * write     — require --write (transition/comment/comment-edit/assign/create/edit/
                attach/describe/label/flag/unflag/link/watch/unwatch/undo)
  * dangerous — require --dangerous, which implies --write (comment-rm/attach-rm)

Two local SQLite stores back the extra capabilities:
  * user cache  (throwaway, $JIRA_CACHE_DIR) — paginated /user[/assignable]/search
                results, so resolving assignees on a huge user directory does not
                re-enumerate and get rate-limited (HTTP 429).
  * undo journal (durable, $JIRA_STATE_DIR) — every op that OVERWRITES or DELETES
                data snapshots the prior value first, so `undo` can restore it.

Credentials: ONE env name, then ONE file. The file is the default source; the
environment variable is a deliberate manual override.
  JIRA_URL        | jira_url            (required; no built-in default)
  JIRA_USERNAME   | jira_username
  JIRA_API_TOKEN  | jira_api_token
  JIRA_CLOUD_ID   | jira_cloud_id       (optional; else looked up from the site and cached)
  JIRA_PROJECT_KEY | jira_project_key   (create only; --project overrides)
  JIRA_DEFAULT_COMPONENTS | jira_default_components   (create only; JSON {"PROJ": ["Name", ...]})
Auth is HTTP Basic ("$JIRA_USERNAME:$JIRA_API_TOKEN"). The token is a SCOPED token: it only
works through the Atlassian gateway (<gateway>/ex/jira/<cloudId>), not at the site URL
(measured 2026-12-04: site 401, gateway 200). JIRA_API_ROUTE=site restores the direct
site URL for a classic token. httpx puts the token in a header, so it never reaches the
process argv.

Exit codes: 0 success, 1 bad args / gating refusal, 2 missing prereq/credentials,
            3 API/auth/network, 4 issue/resource not found.
"""
from __future__ import annotations

import datetime
import heapq
import json
import mimetypes
import os
import re
import sqlite3
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import httpx

# --------------------------------------------------------------------------
# Constants & tiny helpers
# --------------------------------------------------------------------------

READ, WRITE, DANGEROUS = "read", "write", "dangerous"

RED = "\033[0;31m"
GREEN = "\033[0;32m"
YELLOW = "\033[0;33m"
NC = "\033[0m"

KEY_RE = re.compile(r"^[A-Z][A-Z0-9]+-[0-9]+$")
IMG_EXT = {"png", "jpg", "jpeg", "gif", "webp", "bmp", "svg", "tif", "tiff", "ico", "heic"}

# Known assignee aliases (accountId). Keep in sync with references/workflow.md.
ASSIGNEE_ALIAS = {
    "alex": "712020:00000000-0000-4000-8000-000000000000",
}


def log_error(msg: str) -> None:
    print(f"{RED}Error: {msg}{NC}", file=sys.stderr)


def log_info(msg: str) -> None:
    print(f"{YELLOW}Info: {msg}{NC}", file=sys.stderr)


def log_warn(msg: str) -> None:
    print(f"{YELLOW}Warning: {msg}{NC}", file=sys.stderr)


# Human status lines go to STDERR so stdout carries ONLY the machine result
# (id/key/json/tsv) — e.g. CID=$(jira.sh --write comment KEY -) captures just the id.
def log_success(msg: str) -> None:
    print(f"{GREEN}{msg}{NC}", file=sys.stderr)


class SkillError(Exception):
    """Carries a process exit code alongside the message."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


def require_key(key: str | None, cmd: str) -> str:
    # Validate the key shape before it is interpolated into REST URL paths/queries
    # — a stray ?, &, / or .. could otherwise alter which request is sent. Returns
    # the validated key (narrowed to str) so callers can reuse it type-safely.
    if not key:
        raise SkillError(f"{cmd} requires an issue key (e.g. JIRA-1234)", 1)
    if not KEY_RE.match(key):
        raise SkillError(
            f"{cmd}: invalid issue key '{key}' — expected upper-case PROJECT-NUMBER "
            f"(e.g. JIRA-1234)",
            1,
        )
    return key


def validate_format(fmt: str, *allowed: str) -> None:
    if fmt not in allowed:
        raise SkillError(f"Invalid --format '{fmt}' (expected: {', '.join(allowed)})", 1)


def _flag_value(args: list[str], i: int, flag: str, known: set[str]) -> str:
    """The value of `--flag VALUE` at args[i] == flag.

    A missing value, or one that is itself a flag of this command, is an error: otherwise
    the flag silently eats the next token and the mistake only ever surfaces as wrong
    ticket data. Only *exact* flag names are rejected, so a value that merely starts with
    a dash (`--summary '--frozen fails on uv 0.9'`) still goes through."""
    if i + 1 >= len(args):
        raise SkillError(f"{flag} requires a value", 1)
    v = args[i + 1]
    if v in known:
        raise SkillError(f"{flag} requires a value, but got the flag '{v}'", 1)
    if v.startswith("--"):
        log_info(f"{flag}: treating '{v}' as a literal value, not a flag.")
    return v


def _set_once(current: str | None, value: str, flag: str) -> str:
    """Reject a repeated single-valued flag instead of silently keeping the last one."""
    if current is not None:
        raise SkillError(f"{flag} given more than once ('{current}', then '{value}')", 1)
    return value


def _read_stdin() -> str:
    if sys.stdin.isatty():
        raise SkillError(
            "This command expects content on stdin (e.g. printf '%s' \"text\" | ... -)", 1
        )
    content = sys.stdin.read()
    if not content:
        raise SkillError("Received empty content on stdin", 1)
    return content


def human_bytes(n: int) -> str:
    units = ["B", "KiB", "MiB", "GiB"]
    f = float(n)
    i = 0
    while f >= 1024 and i < 3:
        f /= 1024
        i += 1
    return f"{int(f)} {units[i]}" if i == 0 else f"{f:.1f} {units[i]}"


def buffer_output(text: str, label: str, ext: str) -> None:
    """Print text; if it exceeds $JIRA_OUTPUT_MAX_BYTES, spill to a tempfile and
    print a short header + preview instead (keeps big results out of context)."""
    max_bytes = int(os.environ.get("JIRA_OUTPUT_MAX_BYTES", "32768"))
    data = text if text.endswith("\n") else text + "\n"
    raw = data.encode()
    if len(raw) <= max_bytes:
        sys.stdout.write(data)
        return
    fd, path = tempfile.mkstemp(prefix=f"jira-{label}.", suffix=f".{ext}")
    with os.fdopen(fd, "wb") as fh:
        fh.write(raw)
    lines = data.count("\n")
    preview = 20
    print(
        f"--- {label} truncated: {human_bytes(len(raw))} ({len(raw)} bytes, {lines} lines); "
        f"max {human_bytes(max_bytes)} ---"
    )
    print(f"full output written to: {path}")
    print(f"preview (first {preview} lines):")
    sys.stdout.write("\n".join(data.split("\n")[:preview]) + "\n")
    print("--- end preview ---")


def emit(text: str, *, out: str | None, label: str, ext: str, spill: bool = True) -> None:
    """The single exit path for a command's payload.

      out is None  stdout; spill-guarded when `spill` (keeps big results out of context)
      out == "-"   stdout, verbatim and unguarded — the pipe idiom
      out == PATH  PATH gets the payload verbatim; stdout gets only "PATH<TAB><bytes>"

    Both --output forms are byte-exact (no trailing newline is added), so a payload can be
    written out, edited with sed/perl, and fed back in unchanged. Note that a plain pipe
    without --output still goes through the spill guard, whose truncation header would
    corrupt the stream — that is why '-' has to be spelled out."""
    if out is not None:
        raw = text.encode()
        if out == "-":
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
            return
        p = Path(out)
        if p.is_dir():
            raise SkillError(f"--output is a directory: {out}", 1)
        try:
            p.write_bytes(raw)
        except OSError as e:
            raise SkillError(f"--output not writable: {out} ({e})", 1) from e
        print(f"{p}\t{len(raw)}")
        log_success(f"wrote {label} → {p} ({human_bytes(len(raw))}).")
        return
    data = text if (not text or text.endswith("\n")) else text + "\n"
    if spill:
        buffer_output(data, label, ext)
    else:
        sys.stdout.write(data)


def wiki_ref_for(path: str) -> str:
    """Jira v2 wiki-markup reference for an ALREADY-uploaded attachment: images
    render inline (!name!), everything else becomes a file link ([^name])."""
    base = Path(path).name
    ext = base.rsplit(".", 1)[-1].lower() if "." in base else ""
    return f"!{base}!" if ext in IMG_EXT else f"[^{base}]"


def _validate_upload_file(f: str) -> None:
    p = Path(f)
    if not p.exists():
        raise SkillError(f"attachment not found: {f}", 1)
    if p.is_dir():
        raise SkillError(f"attachment is a directory (not supported): {f}", 1)
    if not p.is_file():
        raise SkillError(f"attachment is not a regular file: {f}", 1)
    if not os.access(p, os.R_OK):
        raise SkillError(f"attachment not readable: {f}", 1)
    if p.stat().st_size == 0:
        raise SkillError(f"attachment is empty: {f}", 1)


# --------------------------------------------------------------------------
# Credentials
# --------------------------------------------------------------------------


def _secrets_dir() -> Path:
    d = os.environ.get("SOPS_SECRETS_DIR")
    if d:
        return Path(d)
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "sops-nix" / "secrets"


def _resolve_src(
    env_names: list[str], files: list[str], default: str | None = None
) -> tuple[str | None, str]:
    """Resolve a credential and report WHERE it came from.

    The source string is what lets an auth failure name its own cause; it never
    contains the value. Precedence is env-then-file, and callers pass exactly one
    of each -- see Ctx.client for why a generic alias tier is not allowed here."""
    for e in env_names:
        v = os.environ.get(e)
        if v:
            return v, f"${e} (environment override)"
    d = _secrets_dir()
    for f in files:
        p = d / f
        if p.is_file():
            try:
                v = p.read_text().strip()
            except OSError:
                continue
            if v:
                return v, f"file {p}"
    return default, "none"


def _resolve(env_names: list[str], files: list[str], default: str | None = None) -> str | None:
    return _resolve_src(env_names, files, default)[0]


# --------------------------------------------------------------------------
# HTTP client
# --------------------------------------------------------------------------


GATEWAY_DEFAULT = "https://api.atlassian.com"
API_ROUTES = ("gateway", "site")
# matches:  00000000-0000-4000-8000-000000000000   (any lower-case UUID; placeholder shown)
_UUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)


def _cache_dir() -> Path:
    d = os.environ.get("JIRA_CACHE_DIR")
    if d:
        return Path(d)
    return Path(os.environ.get("XDG_CACHE_HOME") or (Path.home() / ".cache")) / "jira-skill"


def _check_cloud_id(cid: str, source: str) -> str:
    cid = cid.strip().lower()
    if not _UUID_RE.match(cid):
        # Never echo the value: a Cloud ID names a tenant (internal infrastructure).
        if source == "tenant_info":
            # The site itself answered with garbage: an API problem (exit 3), and
            # the user has no JIRA_CLOUD_ID to fix.
            raise SkillError(
                "The site's /_edge/tenant_info returned a cloudId that is not a UUID. "
                "Set JIRA_CLOUD_ID (or file jira_cloud_id), or use JIRA_API_ROUTE=site "
                "for a classic token.",
                3,
            )
        raise SkillError(
            f"Cloud ID from {source} is not a UUID. "
            "Fix JIRA_CLOUD_ID / jira_cloud_id, or unset it to look it up from the site.",
            2,
        )
    return cid


def _resolve_cloud_id(site_url: str) -> tuple[str, str]:
    """Return (cloud_id, source) for the site; the source never holds the id.

    Order: JIRA_CLOUD_ID, file jira_cloud_id, local cache, then the site's
    unauthenticated /_edge/tenant_info. The id is no credential, but it names a
    tenant, so it lives only in the user's cache and never in this repository."""
    cid, src = _resolve_src(["JIRA_CLOUD_ID"], ["jira_cloud_id"])
    if cid:
        return _check_cloud_id(cid, src), src
    cache = _cache_dir() / "cloud-ids.json"
    try:
        known = json.loads(cache.read_text())
        hit = known.get(site_url) if isinstance(known, dict) else None
    except (OSError, ValueError):
        known, hit = {}, None
    if isinstance(hit, str) and _UUID_RE.match(hit):
        return hit, f"cache {cache}"
    try:
        resp = httpx.get(
            f"{site_url}/_edge/tenant_info",
            headers={"Accept": "application/json"},
            timeout=20.0,
            follow_redirects=True,
        )
        resp.raise_for_status()
        raw = resp.json().get("cloudId")
    except (httpx.HTTPError, ValueError, AttributeError) as e:
        raise SkillError(
            f"Could not look up the Cloud ID at {site_url}/_edge/tenant_info "
            f"({type(e).__name__}). Set JIRA_CLOUD_ID (or file jira_cloud_id) "
            "or use JIRA_API_ROUTE=site for a classic token.",
            3,
        ) from e
    if not isinstance(raw, str):
        raise SkillError(f"{site_url}/_edge/tenant_info returned no cloudId.", 3)
    cid = _check_cloud_id(raw, "tenant_info")
    tmp = cache.with_name(f"{cache.name}.tmp.{os.getpid()}")
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        data = dict(known) if isinstance(known, dict) else {}
        data[site_url] = cid
        tmp.write_text(json.dumps(data))
        os.replace(tmp, cache)
    except OSError as e:
        # A half-written temp file must not stay behind (rule: clean stale temp files).
        try:
            tmp.unlink(missing_ok=True)
        except OSError:
            pass
        log_info(f"could not cache the Cloud ID ({type(e).__name__}); looking it up again next time")
    return cid, "tenant_info"


class JiraClient:
    def __init__(
        self,
        base_url: str,
        username: str,
        token: str,
        token_source: str = "unknown",
        api_root: str | None = None,
        route: str = "site",
        cloud_id_source: str = "none",
        cloud_id: str | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.username = username
        # Where the token came from, so an auth failure can name its own cause.
        # Never holds the token itself.
        self.token_source = token_source
        # "gateway": scoped tokens only work at <gateway>/ex/jira/<cloudId>, never
        # at the site itself (measured 2026-12-04: site 401, gateway 200).
        self.route = route
        # Where the Cloud ID came from (never the ID itself), for the same reason as
        # token_source: a valid UUID of the wrong tenant also ends in 401/404.
        self.cloud_id_source = cloud_id_source
        self._cloud_id = cloud_id
        self.api_root = (api_root or self.base_url).rstrip("/")
        self.api = f"{self.api_root}/rest/api/2"
        # BasicAuth goes in a header, never the argv. follow_redirects lets
        # attachment `content` URLs 302 to the (pre-signed) media host.
        self._client = httpx.Client(
            auth=httpx.BasicAuth(username, token),
            headers={"Accept": "application/json"},
            timeout=60.0,
            follow_redirects=True,
        )

    def mask(self, text: str) -> str:
        """Hide the Cloud ID in text that gets printed: gateway URLs contain it, and
        it names a tenant. The request itself still uses the real URL."""
        return text.replace(self._cloud_id, "<cloudId>") if self._cloud_id else text

    def _url(self, path: str) -> str:
        if not path.startswith("http"):
            return f"{self.api}{path}"
        # An absolute URL on the site itself (attachment `content`) must follow the
        # route too, or a scoped token gets 401 there. Other hosts stay untouched:
        # the media host a download redirects to is not ours to rewrite.
        # A safeguard, not a measured need: the `content` URL of a real attachment already
        # points at the gateway (measured 2026-12-04). The match is exact, on purpose:
        # it continues the site URL at a path boundary, so /jira2 next to /jira stays.
        site = self.base_url
        if (
            self.api_root != site
            and path.startswith(site)
            and path[len(site) : len(site) + 1] in ("/", "?", "#", "")
        ):
            return self.api_root + path[len(site) :]
        return path

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json_body: Any = None,
        raw: bool = False,
    ) -> Any:
        url = self._url(path)
        attempts = 0
        while True:
            resp = self._client.request(method, url, params=params, json=json_body)
            # Retry only idempotent reads on transient throttling/5xx. A retried
            # POST/PUT/DELETE could double-apply if the first attempt committed.
            if method == "GET" and resp.status_code in (429, 502, 503, 504) and attempts < 4:
                attempts += 1
                ra = resp.headers.get("Retry-After", "")
                try:
                    wait = float(ra)
                except ValueError:
                    wait = min(2**attempts, 10)
                log_info(f"HTTP {resp.status_code} on {method} {self.mask(path)}; retrying in {wait:g}s")
                time.sleep(wait)
                continue
            break
        if resp.is_success:
            if raw:
                return resp.content
            if resp.status_code == 204 or not resp.content:
                return None
            try:
                return resp.json()
            except ValueError:
                return {"message": resp.text}
        self._raise(method, path, resp)

    def _raise(self, method: str, path: str, resp: httpx.Response) -> None:
        try:
            d = resp.json()
            msg = d.get("errorMessages") or d.get("errors") or d.get("message") or resp.text
            if isinstance(msg, (list, dict)):
                msg = "; ".join(f"{k}: {v}" for k, v in msg.items()) if isinstance(msg, dict) else "; ".join(map(str, msg))
        except ValueError:
            msg = resp.text
        code = resp.status_code
        path = self.mask(path)
        route_hint = ""
        if self.route == "site":
            route_hint = (
                "  Scoped tokens only work through the gateway; JIRA_API_ROUTE=site\n"
                "  is for classic tokens. Unset it to use the gateway.\n"
            )
        else:
            route_hint = (
                f"  cloud id:     {self.cloud_id_source}\n"
                "  A classic (unscoped) token does not work at the gateway: set\n"
                "  JIRA_API_ROUTE=site for one. A Cloud ID of another site also fails.\n"
            )
        if code in (401, 403):
            raise SkillError(
                f"Jira auth failed (HTTP {code}) on {method} {path}: {msg}.\n"
                f"  user:         {self.username}\n"
                f"  token source: {self.token_source}\n"
                f"  route:        {self.route}\n"
                f"{route_hint}"
                "  Run 'whoami' to verify the account behind the token.",
                3,
            )
        if code == 404:
            # Jira hides issue existence from unauthenticated callers, so a bad
            # token surfaces here as 404 rather than 401. Say so -- otherwise
            # this reads as "the ticket does not exist".
            raise SkillError(
                f"Jira resource not found (HTTP 404): {method} {path}\n"
                f"  token source: {self.token_source}\n"
                f"  route:        {self.route}\n"
                f"{route_hint}"
                "  Note: Jira also answers 404 when the token is not valid for this\n"
                "        site. Run 'whoami' to check the account behind the token\n"
                "        before assuming the key is wrong.",
                4,
            )
        if code == 413:
            raise SkillError(f"Attachment too large (HTTP 413) on {method} {path}", 3)
        raise SkillError(f"Jira request failed (HTTP {code}) on {method} {path}: {msg}", 3)

    def get(self, path: str, params: dict | None = None, raw: bool = False) -> Any:
        return self._request("GET", path, params=params, raw=raw)

    def post(self, path: str, body: Any = None) -> Any:
        return self._request("POST", path, json_body=body)

    def put(self, path: str, body: Any = None) -> Any:
        return self._request("PUT", path, json_body=body)

    def delete(self, path: str, params: dict | None = None) -> Any:
        return self._request("DELETE", path, params=params)

    def _upload(self, key: str, files: list[tuple[str, tuple[str, bytes, str]]]) -> Any:
        url = self._url(f"/issue/{key}/attachments")
        to = float(os.environ.get("JIRA_UPLOAD_MAX_TIME", "300"))
        resp = self._client.post(
            url, files=files, headers={"X-Atlassian-Token": "no-check"}, timeout=to
        )
        if resp.is_success:
            try:
                return resp.json()
            except ValueError:
                return []
        self._raise("POST", f"/issue/{key}/attachments", resp)

    def upload(self, key: str, paths: list[str]) -> Any:
        files = []
        for p in paths:
            data = Path(p).read_bytes()
            mime = mimetypes.guess_type(p)[0] or "application/octet-stream"
            files.append(("file", (Path(p).name, data, mime)))
        return self._upload(key, files)

    def upload_bytes(self, key: str, filename: str, data: bytes) -> Any:
        mime = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        return self._upload(key, [("file", (filename, data, mime))])


# --------------------------------------------------------------------------
# User directory — paginated search + local SQLite cache
# --------------------------------------------------------------------------


class UserDirectory:
    """Cache-backed, paginated wrapper over /user/search and /user/assignable/search.

    On a large directory (e.g. check24, thousands of members) resolving an
    assignee by repeatedly enumerating the API gets rate-limited (HTTP 429).
    Results are cached in SQLite with a TTL so a repeated lookup skips the API.
    """

    def __init__(self, client: JiraClient):
        self.client = client
        self.ttl = int(os.environ.get("JIRA_USER_CACHE_TTL", "86400"))
        self.cap = int(os.environ.get("JIRA_USER_SEARCH_CAP", "1000"))
        base = _cache_dir()
        base.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(base / "users.sqlite3"))
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS users("
            "account_id TEXT PRIMARY KEY, email TEXT, display_name TEXT, active INTEGER, updated_at INTEGER)"
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS searches("
            "scope TEXT, query TEXT, account_ids TEXT, updated_at INTEGER, PRIMARY KEY(scope, query))"
        )
        self.db.commit()

    def _now(self) -> int:
        return int(time.time())

    def _cached_ids(self, scope: str, query: str) -> list[str] | None:
        row = self.db.execute(
            "SELECT account_ids, updated_at FROM searches WHERE scope=? AND query=?",
            (scope, query.lower()),
        ).fetchone()
        if not row:
            return None
        ids, ts = row
        if self._now() - ts > self.ttl:
            return None
        return json.loads(ids)

    def _cached_user(self, aid: str) -> dict:
        row = self.db.execute(
            "SELECT account_id, email, display_name, active FROM users WHERE account_id=?",
            (aid,),
        ).fetchone()
        if not row:
            return {"accountId": aid}
        return {
            "accountId": row[0],
            "emailAddress": row[1],
            "displayName": row[2],
            "active": bool(row[3]),
        }

    def _store(self, scope: str, query: str, users: list[dict]) -> None:
        now = self._now()
        for u in users:
            self.db.execute(
                "INSERT OR REPLACE INTO users VALUES(?,?,?,?,?)",
                (
                    u.get("accountId"),
                    u.get("emailAddress"),
                    u.get("displayName"),
                    1 if u.get("active") else 0,
                    now,
                ),
            )
        self.db.execute(
            "INSERT OR REPLACE INTO searches VALUES(?,?,?,?)",
            (scope, query.lower(), json.dumps([u.get("accountId") for u in users]), now),
        )
        self.db.commit()

    def _fetch(self, endpoint: str, params: dict) -> list[dict]:
        out: dict[str, dict] = {}
        start = 0
        page = 50
        while True:
            p = dict(params, startAt=start, maxResults=page)
            batch = self.client.get(endpoint, params=p)
            if not isinstance(batch, list):
                batch = []
            for u in batch:
                out[u.get("accountId")] = u
            if len(batch) < page or len(out) >= self.cap:
                if len(out) >= self.cap and len(batch) == page:
                    log_info(
                        f"user search hit cap {self.cap}; results truncated "
                        "(raise $JIRA_USER_SEARCH_CAP if you need more)."
                    )
                break
            start += page
        return list(out.values())

    def search(self, query: str, refresh: bool = False) -> list[dict]:
        scope = "global"
        if not refresh:
            ids = self._cached_ids(scope, query)
            if ids is not None:
                return [self._cached_user(a) for a in ids]
        users = self._fetch("/user/search", {"query": query})
        self._store(scope, query, users)
        return users

    def search_assignable(
        self, query: str, project: str | None = None, issue: str | None = None, refresh: bool = False
    ) -> list[dict]:
        scope = f"assignable:{project or ''}:{issue or ''}"
        if not refresh:
            ids = self._cached_ids(scope, query)
            if ids is not None:
                return [self._cached_user(a) for a in ids]
        params: dict[str, str] = {"query": query}
        if issue:
            params["issueKey"] = issue
        elif project:
            params["project"] = project
        users = self._fetch("/user/assignable/search", params)
        self._store(scope, query, users)
        return users

    def resolve_assignee(self, target: str) -> tuple[str, str]:
        """Resolve an email/name to a single (accountId, displayName), or refuse.

        /user/search is a fuzzy substring match over displayName AND email and
        includes inactive users — never blindly take the first hit.
        """
        users = self.search(target)
        if not users:
            raise SkillError(f"No Jira user found for '{target}'.", 4)
        if len(users) == 1:
            return users[0]["accountId"], users[0].get("displayName") or ""
        exact = [
            u
            for u in users
            if (u.get("emailAddress") or "").lower() == target.lower() and u.get("active")
        ]
        if len(exact) == 1:
            return exact[0]["accountId"], exact[0].get("displayName") or ""
        lines = [f"'{target}' matched {len(users)} users; cannot resolve unambiguously. Candidates:"]
        for u in users:
            lines.append(
                f"  - {u.get('accountId')}  {u.get('displayName')}  "
                f"<{u.get('emailAddress') or '?'}>  active={u.get('active')}"
            )
        lines.append("Re-run with the exact accountId.")
        raise SkillError("\n".join(lines), 1)


# --------------------------------------------------------------------------
# Undo journal — snapshot overwritten/deleted data in durable SQLite
# --------------------------------------------------------------------------


class UndoJournal:
    def __init__(self):
        d = os.environ.get("JIRA_STATE_DIR")
        base = Path(d) if d else Path(os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state")) / "jira-skill"
        base.mkdir(parents=True, exist_ok=True)
        self.dir = base
        self.blobs = base / "blobs"
        self.blobs.mkdir(exist_ok=True)
        self.db = sqlite3.connect(str(base / "undo.sqlite3"))
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS undo_log("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER, issue_key TEXT, op TEXT, "
            "ref TEXT, prior_json TEXT, blob_path TEXT, undone INTEGER DEFAULT 0)"
        )
        self.db.commit()

    def record(self, issue_key: str, op: str, ref: str | None, prior: Any, blob_path: str | None = None) -> int:
        cur = self.db.execute(
            "INSERT INTO undo_log(ts, issue_key, op, ref, prior_json, blob_path) VALUES(?,?,?,?,?,?)",
            (int(time.time()), issue_key, op, ref, json.dumps(prior), blob_path),
        )
        self.db.commit()
        return int(cur.lastrowid or 0)

    def save_blob(self, name: str, data: bytes) -> str:
        stamp = int(time.time())
        p = self.blobs / f"{stamp}-{name}"
        i = 0
        while p.exists():
            i += 1
            p = self.blobs / f"{stamp}-{i}-{name}"
        p.write_bytes(data)
        return str(p)

    def list(self, issue: str | None = None, limit: int = 20) -> list[tuple]:
        q = "SELECT id, ts, issue_key, op, ref, undone FROM undo_log"
        args: list[Any] = []
        if issue:
            q += " WHERE issue_key=?"
            args.append(issue)
        q += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return self.db.execute(q, args).fetchall()

    def latest(self, issue: str | None = None, entry_id: int | None = None) -> tuple | None:
        q = "SELECT id, ts, issue_key, op, ref, prior_json, blob_path FROM undo_log WHERE undone=0"
        args: list[Any] = []
        if entry_id:
            q += " AND id=?"
            args.append(entry_id)
        if issue:
            q += " AND issue_key=?"
            args.append(issue)
        q += " ORDER BY id DESC LIMIT 1"
        return self.db.execute(q, args).fetchone()

    def update_prior(self, eid: int, prior: Any) -> None:
        """Replace an entry's snapshot. `flag` / `unflag` use it to add the id of the
        comment they posted after the field write (the entry exists before the write)."""
        self.db.execute("UPDATE undo_log SET prior_json=? WHERE id=?", (json.dumps(prior), eid))
        self.db.commit()

    def mark_undone(self, eid: int) -> None:
        self.db.execute("UPDATE undo_log SET undone=1 WHERE id=?", (eid,))
        self.db.commit()


# --------------------------------------------------------------------------
# Context (lazy credential resolution + client)
# --------------------------------------------------------------------------


class Ctx:
    def __init__(self, want_write: bool, want_dangerous: bool):
        self.want_write = want_write
        self.want_dangerous = want_dangerous
        self._client: JiraClient | None = None

    @property
    def client(self) -> JiraClient:
        if self._client is None:
            url = _resolve(["JIRA_URL"], ["jira_url"])
            user = _resolve(["JIRA_USERNAME"], ["jira_username"])
            # ONE env name, then ONE file -- deliberately no generic alias tier.
            # This used to also accept $ATLASSIAN_API_TOKEN and the file
            # atlassian_c24_bitbucket_api_token. That alias tier was a bug
            # factory: the shell exported ATLASSIAN_API_TOKEN globally holding a
            # *Bitbucket* token, so it outranked the correct jira_api_token file
            # and every Jira call failed -- as 404 rather than 401 (Jira hides
            # issue existence from unauthenticated callers), which reads as a
            # missing ticket. Do not reintroduce it.
            token, token_source = _resolve_src(["JIRA_API_TOKEN"], ["jira_api_token"])
            if not url or not user or not token:
                missing = []
                if not url:
                    missing.append("JIRA_URL (or file jira_url)")
                if not user:
                    missing.append("JIRA_USERNAME (or file jira_username)")
                if not token:
                    missing.append("JIRA_API_TOKEN (or file jira_api_token)")
                raise SkillError(
                    "Missing Jira credentials:\n  - "
                    + "\n  - ".join(missing)
                    + f"\nSet them in the environment, or place sops-nix files in: {_secrets_dir()}",
                    2,
                )
            url = url.rstrip("/")
            if not (url.startswith("http://") or url.startswith("https://")):
                url = "https://" + url
            # The token is scoped, so it only works through the Atlassian gateway
            # with the site's Cloud ID. JIRA_API_ROUTE=site restores the direct
            # site URL for a classic (unscoped) token.
            route = os.environ.get("JIRA_API_ROUTE", "gateway")
            if route not in API_ROUTES:
                raise SkillError(
                    f"JIRA_API_ROUTE must be one of {', '.join(API_ROUTES)} (got '{route}').", 1
                )
            api_root, cloud_src, cloud_id = None, "none", None
            if route == "gateway":
                cloud_id, cloud_src = _resolve_cloud_id(url)
                gw = os.environ.get("JIRA_GATEWAY_URL") or GATEWAY_DEFAULT
                api_root = f"{gw.rstrip('/')}/ex/jira/{cloud_id}"
            self._client = JiraClient(
                url, user, token, token_source, api_root, route, cloud_src, cloud_id
            )
        return self._client


# --------------------------------------------------------------------------
# Shared body / attachment helpers (comment / describe / comment-edit)
# --------------------------------------------------------------------------


def _second_text_error(cmd: str, extra: str) -> str:
    """A second inline body used to replace the first one silently — for `describe` that
    quietly overwrote the whole description with a fragment."""
    return (
        f"{cmd} takes at most one inline text argument (got a second: '{extra}'). "
        f"Quote the whole body, or use --file PATH, --file - or a bare '-' for multi-line text."
    )


def _resolve_body(
    file: str | None,
    *,
    text: str | None,
    have_text: bool,
    use_stdin: bool,
    implicit_pipe: bool,
    what: str,
    file_flag: str = "--file",
    text_flag: str = "inline text",
) -> str:
    """Turn (file | inline text | stdin) into one body, or fail loudly.

    Everything after `file` is keyword-only: four adjacent strings and booleans are far
    too easy to transpose positionally. `file_flag`/`text_flag` only shape the messages,
    so `create` can name --description-file / --description instead of --file."""
    # '-' is the usual stdin filename, so accept it wherever a path is taken: --file - and
    # --description-file - then mean exactly what a bare '-' means.
    if file == "-":
        file, use_stdin = None, True
    if use_stdin and (have_text or file is not None):
        raise SkillError(f"'-' (stdin) cannot be combined with {text_flag} or {file_flag}.", 1)
    if have_text and file is not None:
        raise SkillError(f"Provide either {text_flag} or {file_flag}, not both.", 1)
    # `is not None`, not truthiness: an empty path is a mistake, not "no file given".
    if file is not None:
        p = Path(file)
        if not p.is_file() or not os.access(p, os.R_OK):
            raise SkillError(f"{what} {file_flag} not readable: {file}", 1)
        return p.read_text()
    if have_text:
        return text or ""
    if use_stdin:
        return _read_stdin()
    if implicit_pipe and not sys.stdin.isatty():
        return sys.stdin.read()
    return ""


def _do_attach_embed(client: JiraClient, key: str, attach: list[str], embed: list[str]) -> None:
    """Validate then upload --attach + --embed files BEFORE the body is written,
    so a failed upload never leaves a dead !name! / [^name] reference behind."""
    files = list(attach) + list(embed)
    if not files:
        return
    for f in files:
        _validate_upload_file(f)
    client.upload(key, files)
    log_success(f"{key}: uploaded {len(files)} attachment(s).")


def _append_embed(body: str, embed: list[str]) -> str:
    for f in embed:
        ref = wiki_ref_for(f)
        body = (body + "\n\n" + ref) if body else ref
    return body


def _find_attachment(client: JiraClient, key: str, ref: str) -> dict:
    data = client.get(f"/issue/{key}?fields=attachment")
    atts = (data.get("fields") or {}).get("attachment") or []
    match = None
    for a in atts:
        if str(a.get("id")) == str(ref) or a.get("filename") == ref:
            match = a  # last match wins (same filename may appear more than once)
    if not match:
        raise SkillError(f"No attachment '{ref}' on {key}.", 4)
    return match


def _resolve_account(ctx: Ctx, who: str) -> str:
    if who == "@me":
        return ctx.client.get("/myself")["accountId"]
    if ":" in who or re.match(r"^[0-9a-f]{24}$", who):
        return who
    acc, _ = UserDirectory(ctx.client).resolve_assignee(who)
    return acc


def _current_status(client: JiraClient, key: str) -> str:
    return client.get(f"/issue/{key}?fields=status")["fields"]["status"]["name"]


def _print_users(users: list[dict], fmt: str, out: str | None = None) -> None:
    if fmt == "tsv":
        text = "\n".join(
            f"{u.get('accountId')}\t{u.get('emailAddress') or '-'}\t{u.get('displayName')}\t{str(bool(u.get('active'))).lower()}"
            for u in users
        )
    else:
        text = json.dumps(
            [
                {
                    "accountId": u.get("accountId"),
                    "emailAddress": u.get("emailAddress"),
                    "displayName": u.get("displayName"),
                    "active": bool(u.get("active")),
                }
                for u in users
            ],
            indent=2,
            ensure_ascii=False,
        )
    emit(text, out=out, label="users", ext=("json" if fmt == "json" else "txt"))


# --------------------------------------------------------------------------
# Read commands
# --------------------------------------------------------------------------


def _parse_format_key(args: list[str], cmd: str, *allowed: str) -> tuple[str, str | None, str | None]:
    fmt = allowed[0]
    key = None
    out = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--format":
            if i + 1 >= len(args):
                raise SkillError(f"--format requires {'|'.join(allowed)}", 1)
            fmt = args[i + 1]
            i += 2
        elif a == "--output":
            out = _set_once(out, _flag_value(args, i, a, {"--format", "--output"}), a)
            i += 2
        elif a.startswith("--"):
            raise SkillError(f"Unknown {cmd} flag: '{a}'", 1)
        else:
            # A second key used to replace the first silently, so `get A B` reported on B
            # while looking like it answered for A — the worst possible failure in the
            # command you reach for to verify something.
            if key is not None:
                raise SkillError(f"{cmd} takes one issue key (got a second: '{a}')", 1)
            key = a
            i += 1
    return fmt, key, out


def _parse_positional_output(args: list[str], cmd: str, *names: str) -> tuple:
    """Parse `<name>... [--output PATH|-]` for the read commands that take no --format."""
    out = None
    pos: list[str | None] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--output":
            out = _set_once(out, _flag_value(args, i, a, {"--output"}), a)
            i += 2
        elif a.startswith("--"):
            raise SkillError(f"Unknown {cmd} flag: '{a}'", 1)
        else:
            if len(pos) >= len(names):
                raise SkillError(
                    f"{cmd} takes {len(names)} positional argument(s) "
                    f"({', '.join(names)}); unexpected: '{a}'",
                    1,
                )
            pos.append(a)
            i += 1
    pos += [None] * (len(names) - len(pos))
    return (*pos, out)


def cmd_whoami(ctx: Ctx, args: list[str]) -> None:
    fmt, extra, out = _parse_format_key(args, "whoami", "json", "tsv")
    if extra:
        raise SkillError(f"whoami takes no positional arguments (got '{extra}')", 1)
    validate_format(fmt, "json", "tsv")
    me = ctx.client.get("/myself")
    if fmt == "tsv":
        text = f"{me.get('accountId')}\t{me.get('emailAddress')}\t{me.get('displayName')}"
    else:
        text = json.dumps(
            {k: me.get(k) for k in ("accountId", "emailAddress", "displayName", "active")},
            indent=2,
            ensure_ascii=False,
        )
    emit(text, out=out, label="whoami", ext=fmt, spill=False)


def cmd_get(ctx: Ctx, args: list[str]) -> None:
    fmt, key, out = _parse_format_key(args, "get", "json", "tsv")
    key = require_key(key, "get")
    validate_format(fmt, "json", "tsv")
    # A failed field lookup must not take `get` down with it, but it must not pass
    # silently either: without the warning, a missing "flagged" key reads as "not flagged".
    fid = None
    try:
        fid = _flag_field_id(ctx.client)
    except SkillError as e:
        log_warn(f"flagged state omitted: {e}")
    wanted = "summary,status,assignee,issuetype,labels,updated,description,parent,duedate"
    d = ctx.client.get(f"/issue/{key}?fields={wanted}{',' + fid if fid else ''}")
    f = d["fields"]
    # The description text itself stays out of `get`: it is unbounded, it would have to be
    # dropped from tsv anyway, and inlining it would cost context on every single call.
    # The length is what makes a lost or bogus body visible — `1` reads very differently
    # from `1183`, while a missing field is indistinguishable from an empty one.
    rec = {
        "key": d.get("key"),
        "summary": f.get("summary"),
        "status": (f.get("status") or {}).get("name"),
        "type": (f.get("issuetype") or {}).get("name"),
        "assignee": (f.get("assignee") or {}).get("displayName"),
        "labels": f.get("labels") or [],
        "updated": f.get("updated"),
        "description_chars": len(f.get("description") or ""),
        "parent": (f.get("parent") or {}).get("key"),
        "due": f.get("duedate"),
    }
    if fid:
        rec["flagged"] = FLAG_OPTION in _flag_values(f.get(fid))
    if fmt == "tsv":
        text = f"{rec['key']}\t{rec['status']}\t{rec['type']}\t{rec['assignee'] or '-'}\t{rec['summary']}"
    else:
        text = json.dumps(rec, indent=2, ensure_ascii=False)
    # spill=False: this record is bounded, and buffer_output's truncation header would
    # turn `get --format json` into something jq cannot parse.
    emit(text, out=out, label=f"get-{key}", ext=fmt, spill=False)


def cmd_description(ctx: Ctx, args: list[str]) -> None:
    """Read side of `describe`: the raw wiki body, ready to pipe through sed/perl."""
    key, out = _parse_positional_output(args, "description", "KEY")
    key = require_key(key, "description")
    body = ctx.client.get(f"/issue/{key}?fields=description")["fields"].get("description")
    if body is None:
        log_info(f"{key}: (no description)")
        body = ""
    emit(body, out=out, label=f"description-{key}", ext="txt")


def cmd_comment_get(ctx: Ctx, args: list[str]) -> None:
    """Read side of `comment-edit`: one comment's raw body, unescaped."""
    key, cid, out = _parse_positional_output(args, "comment-get", "KEY", "COMMENT-ID")
    key = require_key(key, "comment-get")
    if not cid or not cid.isdigit():
        raise SkillError("comment-get requires a numeric comment id", 1)
    body = ctx.client.get(f"/issue/{key}/comment/{cid}").get("body") or ""
    emit(body, out=out, label=f"comment-{key}-{cid}", ext="txt")


def cmd_status(ctx: Ctx, args: list[str]) -> None:
    key, out = _parse_positional_output(args, "status", "KEY")
    key = require_key(key, "status")
    emit(_current_status(ctx.client, key), out=out, label=f"status-{key}", ext="txt", spill=False)


def cmd_transitions(ctx: Ctx, args: list[str]) -> None:
    fmt, key, out = _parse_format_key(args, "transitions", "json", "tsv")
    key = require_key(key, "transitions")
    validate_format(fmt, "json", "tsv")
    tb = ctx.client.get(f"/issue/{key}/transitions")
    rows = [{"id": t["id"], "name": t["name"], "to": t["to"]["name"], "toId": t["to"]["id"]} for t in tb.get("transitions", [])]
    if fmt == "tsv":
        text = "\n".join(f"{r['id']}\t{r['to']}\t{r['name']}" for r in rows)
    else:
        text = json.dumps(rows, indent=2, ensure_ascii=False)
    emit(text, out=out, label=f"transitions-{key}", ext=fmt, spill=False)


def cmd_comments(ctx: Ctx, args: list[str]) -> None:
    fmt = "text"
    maxr = 50
    key = None
    out = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--format":
            fmt = args[i + 1]
            i += 2
        elif a == "--max":
            maxr = int(args[i + 1])
            i += 2
        elif a == "--output":
            out = _set_once(out, _flag_value(args, i, a, {"--format", "--max", "--output"}), a)
            i += 2
        elif a.startswith("--"):
            raise SkillError(f"Unknown comments flag: '{a}'", 1)
        else:
            if key is not None:
                raise SkillError(f"comments takes one issue key (got a second: '{a}')", 1)
            key = a
            i += 1
    key = require_key(key, "comments")
    validate_format(fmt, "text", "json")
    data = ctx.client.get(f"/issue/{key}/comment", params={"orderBy": "-created", "maxResults": maxr})
    comments = data.get("comments", [])
    if fmt == "json":
        text = json.dumps(
            [
                {
                    "id": c.get("id"),
                    "author": (c.get("author") or {}).get("displayName"),
                    "created": c.get("created"),
                    "updated": c.get("updated"),
                    "body": c.get("body"),
                }
                for c in comments
            ],
            indent=2,
            ensure_ascii=False,
        )
    else:
        text = "\n".join(
            f"── comment {c.get('id')} — {(c.get('author') or {}).get('displayName')} @ {c.get('created')} ──\n{c.get('body')}\n"
            for c in comments
        )
    emit(text, out=out, label=f"comments-{key}", ext=("json" if fmt == "json" else "txt"))
    total = data.get("total", len(comments))
    if isinstance(total, int) and total > len(comments):
        log_info(
            f"Showing newest {len(comments)} of {total} comments — raise --max before "
            "trusting a negative idempotency check."
        )


def cmd_user(ctx: Ctx, args: list[str]) -> None:
    fmt = "json"
    refresh = False
    query = None
    out = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--format":
            fmt = args[i + 1]
            i += 2
        elif a == "--refresh":
            refresh = True
            i += 1
        elif a == "--output":
            out = _set_once(out, _flag_value(args, i, a, {"--format", "--output"}), a)
            i += 2
        elif a.startswith("--"):
            raise SkillError(f"Unknown user flag: '{a}'", 1)
        else:
            query = a
            i += 1
    if not query:
        raise SkillError("user requires a search query (email / name)", 1)
    validate_format(fmt, "json", "tsv")
    _print_users(UserDirectory(ctx.client).search(query, refresh=refresh), fmt, out)


def cmd_users(ctx: Ctx, args: list[str]) -> None:
    fmt = "json"
    refresh = False
    project = None
    issue = None
    query = ""
    out = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--format":
            fmt = args[i + 1]
            i += 2
        elif a == "--refresh":
            refresh = True
            i += 1
        elif a == "--project":
            project = args[i + 1]
            i += 2
        elif a == "--issue":
            issue = args[i + 1]
            i += 2
        elif a == "--output":
            out = _set_once(out, _flag_value(args, i, a, {"--format", "--project", "--issue", "--output"}), a)
            i += 2
        elif a.startswith("--"):
            raise SkillError(f"Unknown users flag: '{a}'", 1)
        else:
            query = a
            i += 1
    if not project and not issue:
        raise SkillError("users requires --project KEY or --issue KEY (assignable search)", 1)
    validate_format(fmt, "json", "tsv")
    _print_users(
        UserDirectory(ctx.client).search_assignable(query, project=project, issue=issue, refresh=refresh),
        fmt,
        out,
    )


def _search_all(client: JiraClient, jql: str, fields: str, maxr: int) -> tuple[list[dict], bool]:
    """Page `/search/jql` up to `maxr` issues. Returns (issues, truncated) — truncated
    is true when the cap was hit before Jira reported `isLast`, i.e. more results exist
    than were fetched. Shared by `search` and `epic` so both page the same way."""
    issues: list[dict] = []
    token = None
    more = False  # true iff Jira said there is another page we chose not to fetch
    while len(issues) < maxr:
        params: dict[str, Any] = {
            "jql": jql,
            "maxResults": min(50, maxr - len(issues)),
            "fields": fields,
        }
        if token:
            params["nextPageToken"] = token
        # Atlassian removed the legacy /search (HTTP 410). /search/jql is token-paginated
        # (nextPageToken + isLast) and returns no total.
        data = client.get("/search/jql", params=params)
        batch = data.get("issues", [])
        issues.extend(batch)
        token = data.get("nextPageToken")
        if data.get("isLast") or not token or not batch:
            more = False
            break
        more = True
    return issues[:maxr], more and len(issues) >= maxr


def cmd_search(ctx: Ctx, args: list[str]) -> None:
    fmt = "tsv"
    maxr = 50
    jql_parts = []
    out = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--format":
            fmt = args[i + 1]
            i += 2
        elif a == "--max":
            maxr = int(args[i + 1])
            i += 2
        elif a == "--output":
            out = _set_once(out, _flag_value(args, i, a, {"--format", "--max", "--output"}), a)
            i += 2
        elif a.startswith("--"):
            raise SkillError(f"Unknown search flag: '{a}'", 1)
        else:
            jql_parts.append(a)
            i += 1
    jql = " ".join(jql_parts)
    if not jql:
        raise SkillError("search requires a JQL query", 1)
    validate_format(fmt, "tsv", "json")
    issues, truncated = _search_all(ctx.client, jql, "summary,status,issuetype,assignee,updated", maxr)
    if truncated:
        log_info(f"search hit --max {maxr}; more results may exist. Raise --max to see them.")
    if fmt == "json":
        text = json.dumps(
            [
                {
                    "key": it.get("key"),
                    "status": (it["fields"].get("status") or {}).get("name"),
                    "type": (it["fields"].get("issuetype") or {}).get("name"),
                    "assignee": (it["fields"].get("assignee") or {}).get("displayName"),
                    "summary": it["fields"].get("summary"),
                }
                for it in issues
            ],
            indent=2,
            ensure_ascii=False,
        )
    else:
        text = "\n".join(
            f"{it.get('key')}\t{(it['fields'].get('status') or {}).get('name')}\t{(it['fields'].get('assignee') or {}).get('displayName') or '-'}\t{it['fields'].get('summary')}"
            for it in issues
        )
    emit(text, out=out, label="search", ext=("json" if fmt == "json" else "txt"))


# --------------------------------------------------------------------------
# Issue links — helpers shared by the read side (`links`) and the write side
# (`link` / `unlink` / undo), so the two can never drift apart
# --------------------------------------------------------------------------

# THE POST PAYLOAD'S FIELD NAMES DO NOT MEAN WHAT THEY LOOK LIKE:
#
#     {"type": T, "inwardIssue": A, "outwardIssue": B}   ==   "A <T.outward> B"
#
# The inwardIssue is the SUBJECT of the type's *outward* description. Measured
# 2026-08-25 against the live site, from two independent directions:
#
#     GET /issueLink/72461  -> type Blocks (outward "blocks", inward "is blocked by")
#                              inwardIssue   OPS-2328
#                              outwardIssue  JIRA-3333
#     GET /issue/JIRA-3333?fields=issuelinks   -> "is blocked by OPS-2328"
#     GET /issue/OPS-2328?fields=issuelinks  -> "blocks JIRA-3333"
#
# cmd_link had the two fields swapped until 2026-08-25 and silently created
# backwards links. Do not "fix" this back by reading the field names —
# _read_links() below renders a link exactly as Jira's own UI does and is the
# cross-check, which is why every write here is verified by reading it back
# instead of by trusting this comment.


def _link_types(client: JiraClient) -> list[dict]:
    return (client.get("/issueLinkType") or {}).get("issueLinkTypes") or []


def _resolve_link_phrase(client: JiraClient, phrase: str, key: str, other: str) -> tuple[str, bool]:
    """Map a caller's phrase onto (link type name, reversed?).

    Accepts the type NAME ("Blocks"), its OUTWARD description ("blocks") or its
    INWARD one ("is blocked by"), so the caller never has to think about which
    end of the payload is which. reversed=True means the inward reading:
    "KEY <inward> OTHER" is the same link as "OTHER <outward> KEY".
    """
    want = (phrase or "").strip().casefold()
    if not want:
        raise SkillError("link requires a link type or relation phrase", 1)
    types = _link_types(client)
    # A type NAME wins outright. It is unambiguous by construction, and without
    # this precedence "Contains" would collide with its own outward description.
    for t in types:
        if (t.get("name") or "").strip().casefold() == want:
            return t["name"], False
    cands: list[tuple[str, bool]] = []
    for t in types:
        if (t.get("outward") or "").strip().casefold() == want:
            cands.append((t["name"], False))
        if (t.get("inward") or "").strip().casefold() == want:
            cands.append((t["name"], True))
    uniq = sorted(set(cands))
    if len({name for name, _ in uniq}) == 1:
        # Exactly one type. Two entries here means a SYMMETRIC type ("Relates",
        # whose inward and outward descriptions are both "relates to"): the two
        # directions render identically, so collapse rather than report an
        # ambiguity the caller could not act on.
        return uniq[0][0], uniq[0][1] if len(uniq) == 1 else False
    if not uniq:
        lines = [f"Unknown link type or relation: '{phrase}'. This site offers:"]
        for t in sorted(types, key=lambda x: (x.get("name") or "")):
            lines.append(
                f"  {(t.get('name') or ''):<26}"
                f"outward: {t.get('outward')!r:<24}inward: {t.get('inward')!r}"
            )
        raise SkillError("\n".join(lines), 1)
    # Real collision, e.g. "Used by" is the outward of `Used` AND the inward of
    # `Depends`. Never guess — name both and make the caller choose.
    #
    # Each candidate is rendered in the type's CANONICAL OUTWARD direction, with
    # the real issue keys. That is the only rendering in which the candidates
    # actually differ: echoing the phrase the caller typed ("KEY 'Used by'
    # OTHER") produces two identical lines, which names the ambiguity without
    # resolving it. Measured against the live site on 2026-08-25 — the first
    # version of this message did exactly that.
    lines = [f"'{phrase}' is ambiguous — {len(uniq)} link types use that phrase:"]
    width = max(len(repr(n)) for n, _ in uniq)
    for name, rev in uniq:
        t = next(x for x in types if x["name"] == name)
        subj, obj = (other, key) if rev else (key, other)
        lines.append(f"  type {repr(name):<{width}}  ->  {subj} {t['outward']} {obj}")
    lines.append(f'Re-run with the exact type name, e.g.: link {key} "{uniq[0][0]}" {other}')
    raise SkillError("\n".join(lines), 1)


def _link_payload(key: str, other: str, type_name: str, reverse: bool) -> dict:
    # See the block comment above: inwardIssue is the subject of the OUTWARD
    # description, so "KEY <outward> OTHER" puts KEY in inwardIssue.
    subject, obj = (other, key) if reverse else (key, other)
    return {
        "type": {"name": type_name},
        "inwardIssue": {"key": subject},
        "outwardIssue": {"key": obj},
    }


def _rows_from_issuelinks(issuelinks: list[dict]) -> list[dict]:
    """Turn a raw `issuelinks` array (as `fields=issuelinks` returns it) into rows
    from the OWNING issue's point of view.

    Each entry names the OTHER issue, and the field it sits in gives the
    direction: `outwardIssue` present -> the owner is the subject (type.outward),
    otherwise the owner is the object (type.inward). Same rule Jira's UI applies.
    Shared by `_read_links` (one issue, via a dedicated GET) and `epic` (many
    issues at once, from the fields a search already returned) so the direction
    logic can never drift between the two commands.
    """
    rows = []
    for l in issuelinks or []:
        t = l.get("type", {})
        if l.get("outwardIssue"):
            other, rel, direction = l["outwardIssue"], t.get("outward"), "outward"
        else:
            other, rel, direction = l.get("inwardIssue", {}), t.get("inward"), "inward"
        of = other.get("fields", {}) or {}
        rows.append(
            {
                "id": l.get("id"),
                "type": t.get("name"),
                "direction": direction,
                "relation": rel,
                "key": other.get("key"),
                "status": (of.get("status") or {}).get("name"),
                "summary": of.get("summary"),
            }
        )
    return rows


def _read_links(client: JiraClient, key: str) -> list[dict]:
    """Every link on `key`, rendered from KEY's point of view (one dedicated GET)."""
    data = client.get(f"/issue/{key}?fields=issuelinks")
    return _rows_from_issuelinks(data["fields"].get("issuelinks"))


def _render_link(key: str, row: dict) -> str:
    return f"{key} {row['relation']} {row['key']} (link {row['id']}, type {row['type']})"


def _find_link(rows: list[dict], other: str, type_name: str, direction: str) -> dict | None:
    hits = [r for r in rows if r["key"] == other and r["type"] == type_name and r["direction"] == direction]
    # Jira hands out ascending ids, so the highest is the one a POST just made
    # when an identical pair already existed.
    hits.sort(key=lambda r: int(r["id"]) if str(r["id"]).isdigit() else 0)
    return hits[-1] if hits else None


def cmd_links(ctx: Ctx, args: list[str]) -> None:
    fmt, key, out = _parse_format_key(args, "links", "tsv", "json")
    key = require_key(key, "links")
    validate_format(fmt, "tsv", "json")
    rows = _read_links(ctx.client, key)
    if fmt == "json":
        text = json.dumps(rows, indent=2, ensure_ascii=False)
    else:
        # The id comes FIRST: it is the handle `unlink` needs, and it was missing
        # from both formats until 2026-08-25 — which is what made a wrongly
        # directed link unfixable without hand-written REST calls.
        text = "\n".join(
            f"{r['id']}\t{r['relation']}\t{r['key']}\t{r['status'] or '-'}\t{r['summary'] or ''}"
            for r in rows
        )
    emit(text, out=out, label=f"links-{key}", ext=("json" if fmt == "json" else "txt"))


# --------------------------------------------------------------------------
# `epic` — all children of an Epic, dependency-sorted
# --------------------------------------------------------------------------

# Which link types express an ORDERING (as opposed to Relates/Cloners/… which only
# describe a relationship). "subject" means the type's outward subject must come
# FIRST ("A blocks B" -> A before B); "object" means the outward OBJECT must come
# first ("A Depends on B" -> B before A, since A needs B to be ready first; "A
# follows B" -> B before A, since A comes after B). Not read from the live
# /issueLinkType table (it carries no such semantics) — this is a judgment call
# about the project's four link types with a real before/after meaning.
ORDER_LINK_TYPES = {
    "Blocks": "subject",
    "Used": "subject",
    "Depends": "object",
    "Follows": "object",
}


def _epic_order_edges(children: dict[str, dict], link_rows: dict[str, list[dict]]) -> list[tuple[str, str]]:
    """(before, after) edges among `children`'s own keys, from ORDER_LINK_TYPES.

    Every ordering link appears in `link_rows` on BOTH ends (once per owning child);
    both computations agree on the same (before, after) pair (see the derivation this
    relies on: `row['direction']` names which side of the link the OWNER sits on, and
    swapping the owner swaps `direction` too, so the resolved subject/object pair does
    not depend on which end triggered it) — dedup by link id rather than by pair so a
    reversed insertion order never produces two edges for one link.
    """
    seen: set[str] = set()
    edges: list[tuple[str, str]] = []
    for owner, rows in link_rows.items():
        for row in rows:
            role = ORDER_LINK_TYPES.get(row["type"])
            if not role or row["key"] not in children:
                continue
            lid = str(row["id"])
            if lid in seen:
                continue
            seen.add(lid)
            other = row["key"]
            subject, obj = (owner, other) if row["direction"] == "outward" else (other, owner)
            edges.append((subject, obj) if role == "subject" else (obj, subject))
    return edges


def _topo_sort(nodes: list[str], edges: list[tuple[str, str]], rank: dict[str, int]) -> tuple[list[str], list[str]]:
    """Kahn's algorithm, ties broken by `rank` (the tickets' own Rank order) via a min-heap
    — the ordering stays as close to the backlog order as the dependencies allow. Returns
    (ordered, cyclic): `cyclic` lists nodes that never reached indegree 0, i.e. sit in a
    dependency cycle; they are not a bug in this function, they are a finding about the
    ticket graph, so the caller reports them rather than this function raising."""
    succ: dict[str, list[str]] = {n: [] for n in nodes}
    indeg: dict[str, int] = {n: 0 for n in nodes}
    for before, after in edges:
        succ[before].append(after)
        indeg[after] += 1
    heap = [(rank[n], n) for n in nodes if indeg[n] == 0]
    heapq.heapify(heap)
    ordered: list[str] = []
    while heap:
        _, n = heapq.heappop(heap)
        ordered.append(n)
        for m in succ[n]:
            indeg[m] -= 1
            if indeg[m] == 0:
                heapq.heappush(heap, (rank[m], m))
    placed = set(ordered)
    cyclic = sorted((n for n in nodes if n not in placed), key=lambda n: rank[n])
    return ordered, cyclic


def _epic_levels(ordered: list[str], edges: list[tuple[str, str]]) -> dict[str, int]:
    """level[n] = length of the longest path ending at n (0 for a source) — the wave of
    tickets that could run in parallel. Valid only when walked in topological order, which
    `ordered` (from `_topo_sort`) already is; a predecessor missing from `level` is a
    cyclic node and is simply not counted (cyclic nodes get their own 'cycle' marker)."""
    preds: dict[str, list[str]] = {n: [] for n in ordered}
    for before, after in edges:
        if after in preds:
            preds[after].append(before)
    level: dict[str, int] = {}
    for n in ordered:
        ps = [level[p] for p in preds[n] if p in level]
        level[n] = (max(ps) + 1) if ps else 0
    return level


def _render_epic_link(row: dict) -> str:
    if row["inside"]:
        return f"{row['relation']} {row['key']}"
    return f"{row['relation']} {row['key']} (outside epic, {row.get('status') or '?'})"


EPIC_FLAGS = {"--format", "--open", "--max", "--output"}


def cmd_epic(ctx: Ctx, args: list[str]) -> None:
    fmt = "text"
    open_only = False
    maxr = 500
    key = None
    out = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--format":
            fmt = _flag_value(args, i, a, EPIC_FLAGS)
            i += 2
        elif a == "--open":
            open_only = True
            i += 1
        elif a == "--max":
            maxr = int(_flag_value(args, i, a, EPIC_FLAGS))
            i += 2
        elif a == "--output":
            out = _set_once(out, _flag_value(args, i, a, EPIC_FLAGS), a)
            i += 2
        elif a.startswith("--"):
            raise SkillError(f"Unknown epic flag: '{a}'", 1)
        else:
            if key is not None:
                raise SkillError(f"epic takes one issue key (got a second: '{a}')", 1)
            key = a
            i += 1
    key = require_key(key, "epic")
    validate_format(fmt, "text", "tsv", "json")
    client = ctx.client

    epic_data = client.get(f"/issue/{key}?fields=summary,status,issuetype")
    ef = epic_data["fields"]
    epic_type = ef.get("issuetype") or {}
    if epic_type.get("hierarchyLevel", 1) < 1:
        log_warn(
            f"{key} is a '{epic_type.get('name')}' (hierarchy level "
            f"{epic_type.get('hierarchyLevel')}), not an Epic — listing 'parent = {key}' anyway."
        )

    issues, truncated = _search_all(
        client, f"parent = {key} ORDER BY Rank ASC", "summary,status,issuetype,assignee,issuelinks", maxr
    )
    if truncated:
        log_info(f"epic hit --max {maxr}; more children may exist. Raise --max to see them.")

    by_key = {it["key"]: it for it in issues}
    all_keys = list(by_key.keys())
    rank = {k: idx for idx, k in enumerate(all_keys)}  # search order IS Rank order

    def status_of(it: dict) -> dict:
        return it["fields"].get("status") or {}

    def is_done(it: dict) -> bool:
        return (status_of(it).get("statusCategory") or {}).get("key") == "done"

    included = [k for k in all_keys if not (open_only and is_done(by_key[k]))]
    included_set = set(included)

    link_rows = {k: _rows_from_issuelinks(by_key[k]["fields"].get("issuelinks")) for k in all_keys}
    display_links = {
        k: [{**row, "inside": row["key"] in included_set} for row in link_rows[k]] for k in included
    }
    order_edges_all = _epic_order_edges(by_key, link_rows)
    order_edges = [(b, a) for b, a in order_edges_all if b in included_set and a in included_set]

    ordered, cyclic = _topo_sort(included, order_edges, rank)
    if cyclic:
        log_warn(f"{key}: dependency cycle among {', '.join(cyclic)} — listed by Rank, level 'cycle'.")
    level = _epic_levels(ordered, order_edges)

    preds: dict[str, list[str]] = {k: [] for k in included}
    for before, after in order_edges:
        preds[after].append(before)

    final_order = ordered + cyclic
    # Counts mirror exactly what the body below shows for `included` children: a link
    # counts as "ordering" only if it actually produced a sort edge (ordering-type AND
    # both ends among `included`); everything else displayed — outside-epic links,
    # non-ordering types, and an ordering-type link whose other end got --open'd away —
    # is "other". Dedup by id: the same link is a row on both of its included ends.
    own_ids = {str(r["id"]) for rows in display_links.values() for r in rows}
    n_order_links = len(order_edges)
    n_other_links = len(own_ids) - n_order_links
    n_done = sum(1 for it in by_key.values() if is_done(it))

    if fmt == "json":
        children = []
        for pos, k in enumerate(final_order, start=1):
            it = by_key[k]
            f = it["fields"]
            children.append(
                {
                    "pos": pos,
                    "level": level.get(k, "cycle"),
                    "key": k,
                    "status": status_of(it).get("name"),
                    "statusCategory": (status_of(it).get("statusCategory") or {}).get("key"),
                    "type": (f.get("issuetype") or {}).get("name"),
                    "assignee": (f.get("assignee") or {}).get("displayName"),
                    "summary": f.get("summary"),
                    "after": sorted(preds.get(k, [])),
                    "links": display_links.get(k, []),
                }
            )
        text = json.dumps(
            {"epic": key, "children": children, "cycles": cyclic, "truncated": truncated},
            indent=2,
            ensure_ascii=False,
        )
    elif fmt == "tsv":
        lines = []
        for pos, k in enumerate(final_order, start=1):
            it = by_key[k]
            f = it["fields"]
            after = ",".join(sorted(preds.get(k, []))) or "-"
            lvl = level.get(k, "cycle")
            lines.append(
                f"{pos}\t{lvl}\t{k}\t{status_of(it).get('name')}\t"
                f"{(f.get('assignee') or {}).get('displayName') or '-'}\t{f.get('summary')}\t{after}"
            )
        text = "\n".join(lines)
    else:
        head = (
            f"Epic {key} — {ef.get('summary')} ({(ef.get('status') or {}).get('name')})\n"
            f"  {len(all_keys)} children ({len(all_keys) - n_done} open / {n_done} done), "
            f"{n_order_links} ordering link(s), {n_other_links} other link(s), {len(cyclic)} cycle(s)"
        )
        lines = [head, ""]
        for pos, k in enumerate(final_order, start=1):
            it = by_key[k]
            f = it["fields"]
            lvl = "cycle" if k in cyclic else f"L{level.get(k, 0)}"
            lines.append(
                f"{pos}\t{lvl}\t{k}\t{status_of(it).get('name')}\t"
                f"{(f.get('assignee') or {}).get('displayName') or '-'}\t{f.get('summary')}"
            )
            for row in display_links.get(k, []):
                lines.append(f"\t\t{_render_epic_link(row)}")
        text = "\n".join(lines)
    emit(text, out=out, label=f"epic-{key}", ext=("json" if fmt == "json" else "txt"))


def cmd_attachments(ctx: Ctx, args: list[str]) -> None:
    key, out = _parse_positional_output(args, "attachments", "KEY")
    key = require_key(key, "attachments")
    data = ctx.client.get(f"/issue/{key}?fields=attachment")
    text = "\n".join(
        f"{a.get('id')}\t{a.get('filename')}\t{a.get('size')}\t{a.get('mimeType')}\t{ctx.client.mask(str(a.get('content')))}"
        for a in (data["fields"].get("attachment") or [])
    )
    emit(text, out=out, label=f"attachments-{key}", ext="txt")


def cmd_download(ctx: Ctx, args: list[str]) -> None:
    key = None
    ref = None
    out = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--output":
            out = _set_once(out, _flag_value(args, i, a, {"--output"}), a)
            i += 2
        elif a.startswith("--"):
            raise SkillError(f"Unknown download flag: '{a}'", 1)
        else:
            if key is None:
                key = a
            elif ref is None:
                ref = a
            i += 1
    key = require_key(key, "download")
    if not ref:
        raise SkillError("download requires <KEY> <attachment-id|filename>", 1)
    att = _find_attachment(ctx.client, key, ref)
    data = ctx.client.get(att["content"], raw=True)
    if out == "-":
        # '-' is stdout, not a file called "-" (which is what this used to create).
        sys.stdout.buffer.write(data)
        sys.stdout.buffer.flush()
        log_success(f"{key}: downloaded attachment {att['id']} → stdout ({len(data)} bytes).")
        return
    dest = Path(out) if out else Path(att.get("filename", "attachment"))
    if dest.is_dir():
        raise SkillError(f"--output is a directory: {dest}", 1)
    dest.write_bytes(data)
    print(f"{dest}\t{len(data)}")
    log_success(f"{key}: downloaded attachment {att['id']} → {dest} ({len(data)} bytes).")


# --------------------------------------------------------------------------
# Write commands
# --------------------------------------------------------------------------


def _transition_core(client: JiraClient, key: str, target: str, journal: bool) -> None:
    tb = client.get(f"/issue/{key}/transitions")
    trans = tb.get("transitions", [])
    current = _current_status(client, key)
    tid = None
    goal = None
    if target.isdigit():
        for t in trans:
            if str(t["id"]) == target:
                tid, goal = str(t["id"]), t["to"]["name"]
                break
    else:
        for t in trans:
            if t["to"]["name"].lower() == target.lower():
                tid, goal = str(t["id"]), t["to"]["name"]
                break
    effective_goal = goal or target
    if current.lower() == effective_goal.lower():
        log_success(f"{key} is already in status '{current}' — nothing to do.")
        return
    if not tid:
        valid = ", ".join(sorted({t["to"]["name"] for t in trans}))
        detail = (
            f"Transition id '{target}' is not available from status '{current}'."
            if target.isdigit()
            else f"No transition to status '{target}' from '{current}'."
        )
        raise SkillError(f"{detail}\nValid target statuses from here: {valid}", 1)
    if journal:
        UndoJournal().record(key, "transition", current, {"status": current})
    client.post(f"/issue/{key}/transitions", {"transition": {"id": tid}})
    now = _current_status(client, key)
    log_success(f"{key}: '{current}' → '{now}' (transition {tid}).")
    if goal and now.lower() != goal.lower():
        log_info(
            f"Resulting status '{now}' differs from requested '{goal}' "
            "(a workflow post-function may have moved it)."
        )


def cmd_transition(ctx: Ctx, args: list[str]) -> None:
    key = args[0] if args else None
    target = args[1] if len(args) > 1 else None
    key = require_key(key, "transition")
    if not target:
        raise SkillError("transition requires a target status name or transition id", 1)
    _transition_core(ctx.client, key, target, journal=True)


BODY_FLAGS = {"--file", "--attach", "--embed"}


def cmd_comment(ctx: Ctx, args: list[str]) -> None:
    key = None
    file = None
    text = None
    use_stdin = False
    have_text = False
    attach: list[str] = []
    embed: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--file":
            file = _set_once(file, _flag_value(args, i, a, BODY_FLAGS), a)
            i += 2
        elif a == "--attach":
            attach.append(_flag_value(args, i, a, BODY_FLAGS))
            i += 2
        elif a == "--embed":
            embed.append(_flag_value(args, i, a, BODY_FLAGS))
            i += 2
        elif a == "-":
            use_stdin = True
            i += 1
        elif a.startswith("--"):
            raise SkillError(f"Unknown comment flag: '{a}'", 1)
        else:
            if key is None:
                key = a
            elif not have_text:
                text, have_text = a, True
            else:
                raise SkillError(_second_text_error("comment", a), 1)
            i += 1
    key = require_key(key, "comment")
    body = _resolve_body(
        file, text=text, have_text=have_text, use_stdin=use_stdin, implicit_pipe=True, what="comment"
    )
    if not body and not embed:
        raise SkillError(
            "Refusing to post an empty comment. Provide text / --file / stdin, or at least "
            "one --embed (use 'attach' to upload a file without commenting).",
            1,
        )
    client = ctx.client
    _do_attach_embed(client, key, attach, embed)
    body = _append_embed(body, embed)
    resp = client.post(f"/issue/{key}/comment", {"body": body})
    cid = resp.get("id")
    log_success(f"{key}: comment {cid} posted — {len(body)} chars.")
    print(cid)


def cmd_comment_edit(ctx: Ctx, args: list[str]) -> None:
    key = None
    cid = None
    file = None
    text = None
    use_stdin = False
    have_text = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--file":
            file = _set_once(file, _flag_value(args, i, a, BODY_FLAGS), a)
            i += 2
        elif a == "-":
            use_stdin = True
            i += 1
        elif a.startswith("--"):
            raise SkillError(f"Unknown comment-edit flag: '{a}'", 1)
        else:
            if key is None:
                key = a
            elif cid is None:
                cid = a
            elif not have_text:
                text, have_text = a, True
            else:
                raise SkillError(_second_text_error("comment-edit", a), 1)
            i += 1
    key = require_key(key, "comment-edit")
    if not cid or not cid.isdigit():
        raise SkillError("comment-edit requires a numeric comment id", 1)
    body = _resolve_body(
        file, text=text, have_text=have_text, use_stdin=use_stdin, implicit_pipe=False, what="comment-edit"
    )
    if not body:
        raise SkillError("comment-edit requires a new body (text / --file / stdin).", 1)
    client = ctx.client
    prior = client.get(f"/issue/{key}/comment/{cid}").get("body", "")
    UndoJournal().record(key, "comment-edit", cid, {"body": prior})
    client.put(f"/issue/{key}/comment/{cid}", {"body": body})
    log_success(f"{key}: comment {cid} updated (undo available).")


def cmd_assign(ctx: Ctx, args: list[str]) -> None:
    key = None
    target = None
    for a in args:
        if a == "--unassign":
            target = "--unassign"
        elif a.startswith("--"):
            raise SkillError(f"Unknown assign flag: '{a}'", 1)
        elif key is None:
            key = a
        elif target is None:
            target = a
    key = require_key(key, "assign")
    if not target:
        raise SkillError("assign requires <email | accountId | @me | alias | --unassign>", 1)
    client = ctx.client
    prior = (client.get(f"/issue/{key}?fields=assignee")["fields"].get("assignee")) or {}
    UndoJournal().record(key, "assign", None, {"accountId": prior.get("accountId")})
    if target == "--unassign":
        client.put(f"/issue/{key}/assignee", {"accountId": None})
        log_success(f"{key}: assignee cleared (undo available).")
        return
    if target in ASSIGNEE_ALIAS:
        acc, who = ASSIGNEE_ALIAS[target], f"alias '{target}'"
    elif target == "@me":
        me = client.get("/myself")
        acc, who = me["accountId"], me.get("displayName") or "@me"
    elif "@" in target:
        acc, who = UserDirectory(client).resolve_assignee(target)
    else:
        acc, who = target, "accountId"
    client.put(f"/issue/{key}/assignee", {"accountId": acc})
    log_success(f"{key}: assigned to {who or acc} ({acc}) (undo available).")


PROJECT_RE = re.compile(r"^[A-Z][A-Z0-9_]+$")  # matches: PROJ


def _project_of(key: str) -> str:
    """Project key of an issue key. matches: PROJ-123 -> PROJ"""
    return key.rsplit("-", 1)[0]


def _project_components(client: JiraClient, project: str) -> list[dict]:
    data = client.get(f"/project/{project}/components")
    return [c for c in (data or []) if isinstance(c, dict) and c.get("name")]


def _resolve_components(client: JiraClient, project: str, names: list[str]) -> list[str]:
    """The project's exact component names for the requested ones, matched without regard
    to case. An unknown name is refused with the valid ones listed: Jira's own 400 names
    only the bad value, and a typo must not cost a second round trip to find the right one."""
    available = {c["name"].lower(): c["name"] for c in _project_components(client, project)}
    resolved: list[str] = []
    unknown: list[str] = []
    for n in names:
        real = available.get(n.strip().lower())
        if real is None:
            unknown.append(n)
        elif real not in resolved:
            resolved.append(real)
    if unknown:
        raise SkillError(
            f"Unknown component(s) in project {project}: {', '.join(unknown)}. "
            f"Available: {', '.join(sorted(available.values())) or '(none)'}. "
            f"List them with: components {project}",
            1,
        )
    return resolved


def _component_names(fields: dict) -> list[str]:
    return sorted(c["name"] for c in (fields.get("components") or []) if isinstance(c, dict) and c.get("name"))


def _default_components(project: str) -> tuple[list[str], str]:
    """The components `create` sets for PROJECT when the caller names none, and where the
    setting came from (never the value). One env name, then one file, like every credential.

    The value is a JSON object from project key to a list of component names. The names
    live in SOPS because they show how the organisation is organised.
    matches:  {"PROJ": ["Alpha", "Beta Team"]}

    A project without an entry has no default (empty list). A value that does not parse, or
    has the wrong shape, is an error: a broken default must not look like "no default", or
    tickets would be created without components and nobody would notice."""
    raw, source = _resolve_src(["JIRA_DEFAULT_COMPONENTS"], ["jira_default_components"])
    if raw is None:
        return [], source
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        raise SkillError(
            f"Default components from {source} are not valid JSON ({e.msg} at line {e.lineno}, "
            f'column {e.colno}). Expected: {{"PROJ": ["Component name", ...]}}',
            2,
        ) from None
    if not isinstance(data, dict):
        raise SkillError(
            f'Default components from {source} must be a JSON object {{"PROJ": ["Component", ...]}}, '
            f"got {type(data).__name__}.",
            2,
        )
    for proj, names in data.items():
        if not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names):
            raise SkillError(
                f"Default components from {source}: the entry for project {proj!r} must be a list "
                f"of non-empty strings.",
                2,
            )
    return list(data.get(project) or []), source


def cmd_components(ctx: Ctx, args: list[str]) -> None:
    project, out = _parse_positional_output(args, "components", "PROJECT")
    project = project or _resolve(["JIRA_PROJECT_KEY"], ["jira_project_key"])
    if not project:
        raise SkillError("components needs a project: pass PROJECT or set JIRA_PROJECT_KEY", 2)
    if not PROJECT_RE.match(project):
        raise SkillError(f"components: invalid project key '{project}' (expected e.g. PROJ)", 1)
    rows = sorted(_project_components(ctx.client, project), key=lambda c: c["name"].lower())
    emit(
        "\n".join(f"{c.get('id')}\t{c['name']}" for c in rows),
        out=out,
        label=f"components-{project}",
        ext="txt",
    )


CREATE_FLAGS = {
    "--type",
    "--summary",
    "--project",
    "--label",
    "--description",
    "--description-file",
    "--parent",
    "--component",
    "--no-component",
}


def cmd_create(ctx: Ctx, args: list[str]) -> None:
    typ = None
    summary = None
    project = None
    parent = None
    desc = None
    desc_file = None
    desc_stdin = False
    have_desc = False
    labels: list[str] = []
    components: list[str] = []
    no_component = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "-":
            desc_stdin = True
            i += 1
            continue
        if a == "--no-component":  # takes no value
            no_component = True
            i += 1
            continue
        if a not in CREATE_FLAGS:
            raise SkillError(f"Unknown/unexpected create argument: '{a}'", 1)
        v = _flag_value(args, i, a, CREATE_FLAGS)
        if a == "--type":
            typ = _set_once(typ, v, a)
        elif a == "--summary":
            summary = _set_once(summary, v, a)
        elif a == "--project":
            project = _set_once(project, v, a)
        elif a == "--parent":
            parent = require_key(_set_once(parent, v, a), "create --parent")
        elif a == "--label":
            labels.append(v)
        elif a == "--component":
            if not v.strip():
                raise SkillError("--component cannot be empty.", 1)
            components.append(v)
        elif a == "--description-file":
            desc_file = _set_once(desc_file, v, a)
        elif a == "--description":
            if v == "-":
                # '-' is a *filename* convention and --description takes text, so this
                # spelling mixes the two. Honour the obvious intent, but say so: taking
                # the '-' literally is what produced tickets described as exactly "-".
                log_info(
                    "'--description -' reads stdin ('-' is a filename). Canonical: "
                    "'--description-file -', or a bare '-'. For a description that is "
                    'literally "-", use --description-file PATH.'
                )
                desc_stdin = True
            else:
                desc = _set_once(desc, v, a)
                have_desc = True
        i += 2
    if not summary:
        raise SkillError("create requires --summary", 1)
    if components and no_component:
        raise SkillError("create: --component and --no-component are mutually exclusive.", 1)
    # implicit_pipe=False is load-bearing: stdin is never a tty under an agent harness or
    # in CI, so reading it unasked would either swallow unrelated data or block on an idle
    # pipe until gtimeout kills the process — with no ticket and no diagnostic.
    desc = _resolve_body(
        desc_file,
        text=desc,
        have_text=have_desc,
        use_stdin=desc_stdin,
        implicit_pipe=False,
        what="create",
        file_flag="--description-file",
        text_flag="--description",
    )
    typ = typ or "Task"
    # ONE env name, then ONE file; no built-in default (the real key is not in the repo).
    project = project or _resolve(["JIRA_PROJECT_KEY"], ["jira_project_key"])
    if not project:
        raise SkillError(
            "create needs a project: pass --project, set JIRA_PROJECT_KEY, "
            f"or place the file jira_project_key in: {_secrets_dir()}",
            2,
        )
    fields: dict[str, Any] = {"project": {"key": project}, "issuetype": {"name": typ}, "summary": summary}
    if desc:
        fields["description"] = desc
    if labels:
        fields["labels"] = labels
    if parent:
        fields["parent"] = {"key": parent}
    # Order: an explicit --component wins, --no-component switches the default off, and
    # otherwise the project's default components (if any) apply.
    default_source: str | None = None
    if not components and not no_component:
        components, src = _default_components(project)
        if components:
            default_source = src
    comp_names: list[str] = []
    if components:
        try:
            comp_names = _resolve_components(ctx.client, project, components)
        except SkillError as e:
            if default_source is None:
                raise
            raise SkillError(
                f"{e} The names come from the default components in {default_source}; "
                f"fix them there, or pass --component NAME / --no-component.",
                e.code,
            ) from None
        fields["components"] = [{"name": n} for n in comp_names]
    resp = ctx.client.post("/issue", {"fields": fields})
    key = resp.get("key")
    # Report what was actually sent: a create that silently lost its body still exits 0 and
    # still prints a key, so the sizes are the only thing that gives it away.
    log_success(
        f"Created {key} ({typ}) in {project}; "
        f"summary: {len(summary)} chars, description: {len(desc)} chars."
    )
    if parent:
        # JRACLOUD-78657: a PUT/POST of `parent` has answered success while silently not
        # storing it. Read back rather than trust the POST — same reasoning as `link`.
        got = (ctx.client.get(f"/issue/{key}?fields=parent")["fields"].get("parent") or {}).get("key")
        if got != parent:
            print(key)  # the ticket exists; don't hide it behind a nonzero exit
            raise SkillError(
                f"{key}: created, but parent was not stored (requested {parent}, got "
                f"{got or '(none)'}). Retry with: --write edit {key} --parent {parent}",
                3,
            )
        log_success(f"{key}: parent set to {parent}.")
    if comp_names:
        # Same reasoning as the parent read-back: a create that lost a field still prints a key.
        got = _component_names(ctx.client.get(f"/issue/{key}?fields=components")["fields"])
        if got != sorted(comp_names):
            print(key)
            raise SkillError(
                f"{key}: created, but components were not stored (requested "
                f"{', '.join(sorted(comp_names))}, got {', '.join(got) or '(none)'}). "
                f"Retry with: --write edit {key} "
                + " ".join(f"--component '{n}'" for n in comp_names),
                3,
            )
        origin = f" (default from {default_source})" if default_source else ""
        log_success(f"{key}: components set to {', '.join(sorted(comp_names))}{origin}.")
    print(key)


def _put_fields_verified(client: JiraClient, key: str, fields: dict, verify_fields: str) -> dict:
    """PUT /issue/<key> {"fields": fields}, then read the same fields back and return
    them. Jira has answered success (HTTP 204) on a `parent` write without applying it
    (JRACLOUD-78657), so a caller must never trust the PUT alone — compare the returned
    dict against intent with `_diff_fields`."""
    client.put(f"/issue/{key}", {"fields": fields})
    return client.get(f"/issue/{key}?fields={verify_fields}")["fields"]


def _diff_fields(after: dict, expected: dict[str, Any]) -> list[str]:
    """Compare a read-back `fields` dict against `expected` (field name -> desired
    value; `parent` is given as a bare key string or None, matching what `edit` and its
    undo both work with). Returns one human-readable line per mismatch."""
    out = []
    for name, want in expected.items():
        if name == "parent":
            got = (after.get("parent") or {}).get("key")
        elif name == "components":
            got = _component_names(after)  # `want` is the sorted list of names
        else:
            got = after.get(name)
        if got != want:
            out.append(f"{name} (wanted {want!r}, got {got!r})")
    return out


EDIT_FLAGS = {
    "--parent", "--no-parent", "--summary", "--title", "--due", "--no-due",
    "--component", "--no-component",
}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _parse_due(s: str, flag: str) -> str:
    if not DATE_RE.match(s):
        raise SkillError(f"{flag} expects a date as YYYY-MM-DD, got '{s}'", 1)
    try:
        datetime.date.fromisoformat(s)
    except ValueError as e:
        raise SkillError(f"{flag}: '{s}' is not a valid calendar date ({e})", 1) from e
    return s


def cmd_edit(ctx: Ctx, args: list[str]) -> None:
    key = None
    parent = None
    no_parent = False
    summary = None
    summary_flag = None
    due = None
    no_due = False
    components: list[str] = []
    no_component = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--component":
            v = _flag_value(args, i, a, EDIT_FLAGS)
            if not v.strip():
                raise SkillError("--component cannot be empty.", 1)
            components.append(v)
            i += 2
        elif a == "--no-component":
            no_component = True
            i += 1
        elif a == "--parent":
            parent = require_key(_set_once(parent, _flag_value(args, i, a, EDIT_FLAGS), a), "edit --parent")
            i += 2
        elif a == "--no-parent":
            no_parent = True
            i += 1
        elif a in ("--summary", "--title"):
            v = _flag_value(args, i, a, EDIT_FLAGS)
            if summary is not None:
                raise SkillError(
                    f"{a} given more than once (already have {summary_flag} '{summary}')", 1
                )
            summary, summary_flag = v, a
            i += 2
        elif a == "--due":
            due = _parse_due(_flag_value(args, i, a, EDIT_FLAGS), a)
            i += 2
        elif a == "--no-due":
            no_due = True
            i += 1
        elif a.startswith("--"):
            raise SkillError(f"Unknown edit flag: '{a}'", 1)
        else:
            if key is not None:
                raise SkillError(f"edit takes one issue key (got a second: '{a}')", 1)
            key = a
            i += 1
    key = require_key(key, "edit")
    if parent is not None and no_parent:
        raise SkillError("edit: --parent and --no-parent are mutually exclusive.", 1)
    if due is not None and no_due:
        raise SkillError("edit: --due and --no-due are mutually exclusive.", 1)
    if components and no_component:
        raise SkillError("edit: --component and --no-component are mutually exclusive.", 1)
    if parent == key:
        raise SkillError(f"Refusing to set {key} as its own parent.", 1)
    if summary is not None and not summary.strip():
        raise SkillError(f"{summary_flag} cannot be empty.", 1)
    if (
        parent is None and not no_parent and summary is None and due is None and not no_due
        and not components and not no_component
    ):
        raise SkillError(
            "edit requires at least one change: --parent/--no-parent KEY, "
            "--summary/--title TEXT, --due/--no-due YYYY-MM-DD, or "
            "--component NAME/--no-component.",
            1,
        )

    client = ctx.client
    prior = client.get(f"/issue/{key}?fields=summary,parent,duedate,components")["fields"]
    prior_parent = (prior.get("parent") or {}).get("key")

    changes: dict[str, Any] = {}
    prior_for_undo: dict[str, Any] = {}
    skipped: list[str] = []

    if parent is not None or no_parent:
        target = None if no_parent else parent
        if target == prior_parent:
            skipped.append("parent")
        else:
            changes["parent"] = {"key": target} if target else None
            prior_for_undo["parent"] = prior_parent
    if summary is not None:
        if summary == prior.get("summary"):
            skipped.append("summary")
        else:
            changes["summary"] = summary
            prior_for_undo["summary"] = prior.get("summary")
    if due is not None or no_due:
        target = None if no_due else due
        if target == prior.get("duedate"):
            skipped.append("due")
        else:
            changes["duedate"] = target
            prior_for_undo["duedate"] = prior.get("duedate")
    if components or no_component:
        # --component REPLACES the whole set (the PUT does), so a caller who wants to add
        # one passes the existing ones too; `get KEY --format json` shows them.
        target_names = [] if no_component else sorted(_resolve_components(client, _project_of(key), components))
        prior_names = _component_names(prior)
        if target_names == prior_names:
            skipped.append("components")
        else:
            changes["components"] = [{"name": n} for n in target_names]
            prior_for_undo["components"] = prior_names

    if skipped:
        log_info(f"{key}: already at the requested value for {', '.join(skipped)} — no change.")
    if not changes:
        log_success(f"{key}: nothing to change.")
        return

    # Journal BEFORE the mutating call so a crash mid-PUT still leaves the prior value
    # recoverable — same ordering as every other write in this module.
    UndoJournal().record(key, "edit", None, prior_for_undo)
    verify_fields = ",".join(sorted(changes.keys()))
    after = _put_fields_verified(client, key, changes, verify_fields)

    expected: dict[str, Any] = {}
    if "parent" in changes:
        expected["parent"] = changes["parent"]["key"] if changes["parent"] else None
    if "summary" in changes:
        expected["summary"] = changes["summary"]
    if "duedate" in changes:
        expected["duedate"] = changes["duedate"]
    if "components" in changes:
        expected["components"] = sorted(c["name"] for c in changes["components"])
    mismatches = _diff_fields(after, expected)
    if mismatches:
        raise SkillError(
            f"{key}: the PUT succeeded but the read-back disagrees — {'; '.join(mismatches)}.\n"
            f"  DO NOT assume the change took effect. Check with: get {key} --format json\n"
            f"  A prior value was journaled regardless: undo --issue {key}",
            3,
        )

    parts = []
    if "parent" in changes:
        parts.append(f"parent → {expected['parent'] or '(none)'}")
    if "summary" in changes:
        parts.append("summary updated")
    if "duedate" in changes:
        parts.append(f"due → {expected['duedate'] or '(none)'}")
    if "components" in changes:
        parts.append(f"components → {', '.join(expected['components']) or '(none)'}")
    log_success(f"{key}: {'; '.join(parts)} (undo available).")


def cmd_attach(ctx: Ctx, args: list[str]) -> None:
    key = None
    files: list[str] = []
    for a in args:
        if a.startswith("--"):
            raise SkillError(f"Unknown attach flag: '{a}'", 1)
        if key is None:
            key = a
        else:
            files.append(a)
    key = require_key(key, "attach")
    if not files:
        raise SkillError("attach requires at least one file path", 1)
    for f in files:
        _validate_upload_file(f)
    resp = ctx.client.upload(key, files)
    for a in resp:
        print(f"{a.get('id')}\t{a.get('filename')}\t{a.get('size')}")
    log_success(f"{key}: uploaded {len(resp)} attachment(s).")


def cmd_describe(ctx: Ctx, args: list[str]) -> None:
    key = None
    file = None
    text = None
    use_stdin = False
    have_text = False
    attach: list[str] = []
    embed: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--file":
            file = _set_once(file, _flag_value(args, i, a, BODY_FLAGS), a)
            i += 2
        elif a == "--attach":
            attach.append(_flag_value(args, i, a, BODY_FLAGS))
            i += 2
        elif a == "--embed":
            embed.append(_flag_value(args, i, a, BODY_FLAGS))
            i += 2
        elif a == "-":
            use_stdin = True
            i += 1
        elif a.startswith("--"):
            raise SkillError(f"Unknown describe flag: '{a}'", 1)
        else:
            if key is None:
                key = a
            elif not have_text:
                text, have_text = a, True
            else:
                raise SkillError(_second_text_error("describe", a), 1)
            i += 1
    key = require_key(key, "describe")
    body = _resolve_body(
        file, text=text, have_text=have_text, use_stdin=use_stdin, implicit_pipe=False, what="describe"
    )
    if not body and not embed:
        raise SkillError(
            "Refusing to set an empty description. Provide text / --file / stdin, or at least "
            "one --embed (use 'attach' to upload a file without changing the description).",
            1,
        )
    client = ctx.client
    # Snapshot the prior description BEFORE anything mutates, so undo can restore it.
    prior = client.get(f"/issue/{key}?fields=description")["fields"].get("description")
    UndoJournal().record(key, "describe", None, {"description": prior})
    _do_attach_embed(client, key, attach, embed)
    body = _append_embed(body, embed)
    client.put(f"/issue/{key}", {"fields": {"description": body}})
    log_success(f"{key}: description updated — {len(body)} chars (undo available).")


LABEL_FLAGS = {"--add", "--remove"}


def cmd_label(ctx: Ctx, args: list[str]) -> None:
    key = None
    add: list[str] = []
    rem: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--add":
            add.append(_flag_value(args, i, a, LABEL_FLAGS))
            i += 2
        elif a == "--remove":
            rem.append(_flag_value(args, i, a, LABEL_FLAGS))
            i += 2
        elif a.startswith("--"):
            raise SkillError(f"Unknown label flag: '{a}'", 1)
        else:
            if key is not None:
                raise SkillError(f"Unexpected label argument: '{a}'", 1)
            key = a
            i += 1
    key = require_key(key, "label")
    if not add and not rem:
        raise SkillError("label requires at least one --add or --remove", 1)
    client = ctx.client
    prior = client.get(f"/issue/{key}?fields=labels")["fields"].get("labels") or []
    UndoJournal().record(key, "label", None, {"labels": prior})
    update = {"labels": [{"add": l} for l in add] + [{"remove": l} for l in rem]}
    client.put(f"/issue/{key}", {"update": update})
    log_success(f"{key}: labels updated (+{len(add)}/-{len(rem)}) (undo available).")


# --------------------------------------------------------------------------
# flag / unflag — the 'Flagged' (Impediment) multi-checkbox field
# --------------------------------------------------------------------------

FLAG_FIELD_NAME = "Flagged"
FLAG_OPTION = "Impediment"
FLAG_COMMENT_FLAGS = {"--file", "--no-comment"}
# The heading line of the comment, copied from what the Jira UI writes when someone
# flags or unflags with a comment. `(flag)` / `(flagoff)` are wiki-markup icons.
FLAG_HEADINGS = {"flag": "(flag) Flag added", "unflag": "(flagoff) Flag removed"}


def _flag_field_id(client: JiraClient) -> str:
    """The id of the field named exactly 'Flagged'. The id differs per Jira site
    (customfield_NNNNN), so it is looked up, never hard-coded. Zero or several matches
    stop the command: guessing would write to the wrong field."""
    hits = [f.get("id") for f in (client.get("/field") or []) if f.get("name") == FLAG_FIELD_NAME]
    if len(hits) != 1:
        raise SkillError(
            f"Expected exactly one field named '{FLAG_FIELD_NAME}', found "
            f"{len(hits)}: {', '.join(map(str, hits)) or 'none'}.",
            4,
        )
    return str(hits[0])


def _flag_values(raw: Any) -> list[str]:
    """Option names of the field as Jira returns it: null, or [{self, value, id}, ...]."""
    return [o["value"] for o in (raw or []) if isinstance(o, dict) and o.get("value")]


def _read_flag(client: JiraClient, key: str, fid: str) -> list[str]:
    return _flag_values(client.get(f"/issue/{key}?fields={fid}")["fields"].get(fid))


def _put_flag(client: JiraClient, key: str, fid: str, values: list[str]) -> None:
    """Write the field, then read it back: Jira has answered 204 to a write it did not
    store (see `edit`), and a flag that silently did not stick must not look like success."""
    client.put(f"/issue/{key}", {"fields": {fid: [{"value": v} for v in values]}})
    after = _read_flag(client, key, fid)
    if sorted(after) != sorted(values):
        raise SkillError(
            f"{key}: the PUT succeeded but the read-back disagrees — "
            f"{FLAG_FIELD_NAME} wanted {values!r}, got {after!r}.\n"
            f"  A prior value was journaled regardless: undo --issue {key}",
            3,
        )


def _parse_flag_args(cmd: str, args: list[str]) -> tuple[str, str | None]:
    """Returns (key, comment). comment is None only when --no-comment was given: the
    comment is mandatory, so skipping it has to be a visible, deliberate choice."""
    key = None
    file = None
    text = None
    use_stdin = False
    have_text = False
    no_comment = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--file":
            file = _set_once(file, _flag_value(args, i, a, FLAG_COMMENT_FLAGS), a)
            i += 2
        elif a == "--no-comment":
            no_comment = True
            i += 1
        elif a == "-":
            use_stdin = True
            i += 1
        elif a.startswith("--"):
            raise SkillError(f"Unknown {cmd} flag: '{a}'", 1)
        else:
            if key is None:
                key = a
            elif not have_text:
                text, have_text = a, True
            else:
                raise SkillError(_second_text_error(cmd, a), 1)
            i += 1
    key = require_key(key, cmd)
    if no_comment:
        if have_text or file is not None or use_stdin:
            raise SkillError(
                f"{cmd}: --no-comment cannot be combined with a comment text, --file or '-'.", 1
            )
        return key, None
    body = _resolve_body(
        file, text=text, have_text=have_text, use_stdin=use_stdin, implicit_pipe=False, what=cmd
    ).strip()
    if not body:
        what = (
            "WHY the ticket is flagged and WHEN the flag can be removed (a date, a condition "
            "or a review interval)"
            if cmd == "flag"
            else "WHY the flag is no longer needed"
        )
        raise SkillError(
            f"{cmd} requires a comment saying {what}.\n"
            f"  Give text, --file PATH or '-' (stdin). To skip the comment on purpose: --no-comment.",
            1,
        )
    return key, body


def _flag_command(ctx: Ctx, cmd: str, args: list[str], want_flagged: bool) -> None:
    key, comment = _parse_flag_args(cmd, args)  # validate everything before any write
    client = ctx.client
    fid = _flag_field_id(client)
    prior = _read_flag(client, key, fid)
    state = "flagged" if want_flagged else "unflagged"
    if (FLAG_OPTION in prior) == want_flagged:
        log_info(f"{key}: already {state}. Nothing written, no comment posted.")
        return
    want = (prior + [FLAG_OPTION]) if want_flagged else [v for v in prior if v != FLAG_OPTION]
    # Journal BEFORE the write so a crash mid-PUT still leaves the prior value on disk.
    j = UndoJournal()
    snapshot: dict[str, Any] = {"field": fid, "values": prior}
    eid = j.record(key, cmd, fid, snapshot)
    _put_flag(client, key, fid, want)
    if comment is None:
        log_success(f"{key}: {state}, no comment (by request) (undo available).")
        return
    # Field first, comment second: a failed comment then leaves a flag without its
    # explanation (reported below), never an explanation of a flag that does not exist.
    try:
        resp = client.post(f"/issue/{key}/comment", {"body": f"{FLAG_HEADINGS[cmd]}\n\n{comment}"})
    except (SkillError, httpx.HTTPError) as e:
        raise SkillError(
            f"{key}: {state}, but posting the comment failed: {e}\n"
            f"  Do NOT re-run {cmd}: the ticket is already {state}, so it would post nothing.\n"
            f"  Add the comment: --write comment {key} \"{FLAG_HEADINGS[cmd]}\n\n<text>\"\n"
            f"  Or revert:       --write undo --issue {key}",
            3,
        ) from e
    cid = resp.get("id")
    j.update_prior(eid, {**snapshot, "comment_id": cid})
    log_success(f"{key}: {state}, comment {cid} posted (undo available).")
    print(cid)


def cmd_flag(ctx: Ctx, args: list[str]) -> None:
    _flag_command(ctx, "flag", args, True)


def cmd_unflag(ctx: Ctx, args: list[str]) -> None:
    _flag_command(ctx, "unflag", args, False)


def cmd_link(ctx: Ctx, args: list[str]) -> None:
    pos = [a for a in args if not a.startswith("--")]
    flags = [a for a in args if a.startswith("--")]
    if flags:
        raise SkillError(f"Unknown link flag: '{flags[0]}'", 1)
    if len(pos) != 3:
        raise SkillError(
            "link requires <KEY> <type-or-phrase> <other-KEY>, read as a sentence:\n"
            '  link A "Blocks" B          ->  A blocks B\n'
            '  link A "is blocked by" B   ->  A is blocked by B',
            1,
        )
    key, phrase, other = pos
    key = require_key(key, "link")
    other = require_key(other, "link")
    if key == other:
        raise SkillError(f"Refusing to link {key} to itself.", 1)
    client = ctx.client
    type_name, reverse = _resolve_link_phrase(client, phrase, key, other)
    direction = "inward" if reverse else "outward"

    # Already there? Jira creates duplicate links without a word, so look before
    # posting and report the existing one instead of adding a second.
    existing = _find_link(_read_links(client, key), other, type_name, direction)
    if existing:
        log_warn(f"link already exists — {_render_link(key, existing)}. Nothing posted.")
        print(existing["id"])
        return

    client.post("/issueLink", _link_payload(key, other, type_name, reverse))

    # Report the RESULT, not the intent. POST /issueLink answers 201 with an
    # empty body, so the id and the actual direction can only come from a
    # read-back — which is also what makes a reversed payload visible at once
    # instead of weeks later on the ticket.
    row = _find_link(_read_links(client, key), other, type_name, direction)
    if not row:
        raise SkillError(
            f"{key}: the POST succeeded but the new link is not visible on read-back.\n"
            f"  expected: {key} <{type_name}, {direction}> {other}\n"
            f"  DO NOT re-run this command — Jira creates duplicate links silently.\n"
            f"  Check with: links {key}",
            3,
        )
    UndoJournal().record(
        key,
        "link",
        str(row["id"]),
        {"type": type_name, "reverse": reverse, "other": other, "rendered": _render_link(key, row)},
    )
    log_success(f"{_render_link(key, row)} (undo available).")
    print(row["id"])


def cmd_unlink(ctx: Ctx, args: list[str]) -> None:
    pos = [a for a in args if not a.startswith("--")]
    flags = [a for a in args if a.startswith("--")]
    if flags:
        raise SkillError(f"Unknown unlink flag: '{flags[0]}'", 1)
    if len(pos) != 2:
        raise SkillError("unlink requires <KEY> <link-id> (the id comes from 'links KEY')", 1)
    key, lid = pos
    key = require_key(key, "unlink")
    if not lid.isdigit():
        raise SkillError(f"unlink requires a numeric link id, got '{lid}' — see 'links {key}'", 1)
    client = ctx.client
    l = client.get(f"/issueLink/{lid}")
    t = l.get("type") or {}
    inward = (l.get("inwardIssue") or {}).get("key")
    outward = (l.get("outwardIssue") or {}).get("key")
    # The API does not need KEY; this command does. It is the guard that keeps a
    # stale id from quietly deleting a link on some other ticket.
    if key not in (inward, outward):
        raise SkillError(
            f"Link {lid} does not touch {key} — it connects {inward} and {outward}.\n"
            f"  Refusing to delete it. Run 'links {key}' for this issue's link ids.",
            1,
        )
    rendered = f"{inward} {t.get('outward')} {outward}"
    UndoJournal().record(
        key,
        "unlink",
        lid,
        {"type": t.get("name"), "inwardIssue": inward, "outwardIssue": outward, "rendered": rendered},
    )
    client.delete(f"/issueLink/{lid}")
    log_success(f"{key}: link {lid} deleted — was: {rendered} (undo available).")


def cmd_watch(ctx: Ctx, args: list[str]) -> None:
    key = args[0] if args else None
    who = args[1] if len(args) > 1 else "@me"
    key = require_key(key, "watch")
    acc = _resolve_account(ctx, who)
    # Body is the accountId as a bare JSON string, per the watchers API.
    ctx.client.post(f"/issue/{key}/watchers", acc)
    log_success(f"{key}: added watcher {acc}.")


def cmd_unwatch(ctx: Ctx, args: list[str]) -> None:
    key = args[0] if args else None
    who = args[1] if len(args) > 1 else "@me"
    key = require_key(key, "unwatch")
    acc = _resolve_account(ctx, who)
    ctx.client.delete(f"/issue/{key}/watchers", params={"accountId": acc})
    log_success(f"{key}: removed watcher {acc}.")


# --------------------------------------------------------------------------
# Dangerous commands (irreversible deletes — snapshot for undo first)
# --------------------------------------------------------------------------


def cmd_comment_rm(ctx: Ctx, args: list[str]) -> None:
    key = args[0] if args else None
    cid = args[1] if len(args) > 1 else None
    key = require_key(key, "comment-rm")
    if not cid or not cid.isdigit():
        raise SkillError("comment-rm requires a numeric comment id", 1)
    client = ctx.client
    c = client.get(f"/issue/{key}/comment/{cid}")
    UndoJournal().record(
        key,
        "comment-rm",
        cid,
        {"body": c.get("body", ""), "author": (c.get("author") or {}).get("displayName"), "created": c.get("created")},
    )
    client.delete(f"/issue/{key}/comment/{cid}")
    log_success(f"{key}: comment {cid} deleted (undo available — restores as a new comment).")


def cmd_attach_rm(ctx: Ctx, args: list[str]) -> None:
    key = args[0] if args else None
    ref = args[1] if len(args) > 1 else None
    key = require_key(key, "attach-rm")
    if not ref:
        raise SkillError("attach-rm requires <KEY> <attachment-id>", 1)
    client = ctx.client
    att = _find_attachment(client, key, ref)
    # Download the bytes BEFORE deleting so undo can re-upload them.
    data = client.get(att["content"], raw=True)
    j = UndoJournal()
    blob = j.save_blob(att.get("filename", "attachment"), data)
    j.record(key, "attach-rm", str(att["id"]), {"filename": att.get("filename"), "size": att.get("size")}, blob)
    client.delete(f"/attachment/{att['id']}")
    log_success(f"{key}: attachment {att['id']} ('{att.get('filename')}') deleted (undo available).")


# --------------------------------------------------------------------------
# Undo (read: --list; write: apply)
# --------------------------------------------------------------------------


def _apply_undo(client: JiraClient, row: tuple) -> str:
    _, _, key, op, ref, prior_json, blob = row
    prior = json.loads(prior_json)
    if op == "describe":
        client.put(f"/issue/{key}", {"fields": {"description": prior.get("description")}})
        return f"{key}: description restored."
    if op == "comment-edit":
        client.put(f"/issue/{key}/comment/{ref}", {"body": prior.get("body")})
        return f"{key}: comment {ref} body restored."
    if op == "assign":
        acc = prior.get("accountId")
        client.put(f"/issue/{key}/assignee", {"accountId": acc})
        return f"{key}: assignee restored to {acc or '(unassigned)'}."
    if op == "transition":
        _transition_core(client, key, prior.get("status"), journal=False)
        return f"{key}: status restored to '{prior.get('status')}'."
    if op == "label":
        client.put(f"/issue/{key}", {"fields": {"labels": prior.get("labels", [])}})
        return f"{key}: labels restored."
    if op in ("flag", "unflag"):
        # The field id comes from the journal, so the undo hits the field that was changed.
        values = prior.get("values") or []
        _put_flag(client, key, prior.get("field") or ref, values)
        note = ""
        if prior.get("comment_id"):
            cid = prior["comment_id"]
            note = f" Comment {cid} stays; to delete it: --dangerous comment-rm {key} {cid}"
        return f"{key}: {FLAG_FIELD_NAME} restored to {values or '(not flagged)'}.{note}"
    if op == "edit":
        fields: dict[str, Any] = {}
        expected: dict[str, Any] = {}
        if "parent" in prior:
            want = prior["parent"]
            if want is None:
                # A null-parent PUT 500s on an issue that already has no parent
                # (measured against the live API) — only send it if one is actually set.
                cur = (client.get(f"/issue/{key}?fields=parent")["fields"].get("parent") or {}).get("key")
                if cur is not None:
                    fields["parent"] = None
            else:
                fields["parent"] = {"key": want}
            expected["parent"] = want
        if "summary" in prior:
            fields["summary"] = prior["summary"]
            expected["summary"] = prior["summary"]
        if "duedate" in prior:
            fields["duedate"] = prior["duedate"]
            expected["duedate"] = prior["duedate"]
        if "components" in prior:
            fields["components"] = [{"name": n} for n in prior["components"]]
            expected["components"] = sorted(prior["components"])
        restored = ", ".join(sorted(expected.keys()))
        if fields:
            after = _put_fields_verified(client, key, fields, ",".join(sorted(expected.keys())))
            mismatches = _diff_fields(after, expected)
            if mismatches:
                raise SkillError(
                    f"{key}: undo PUT succeeded but the read-back disagrees — {'; '.join(mismatches)}.",
                    3,
                )
        return f"{key}: edit undone ({restored})."
    if op == "link":
        client.delete(f"/issueLink/{ref}")
        return f"{key}: link {ref} removed (was: {prior.get('rendered')})."
    if op == "unlink":
        inward, outward = prior.get("inwardIssue"), prior.get("outwardIssue")
        client.post(
            "/issueLink",
            {
                "type": {"name": prior.get("type")},
                "inwardIssue": {"key": inward},
                "outwardIssue": {"key": outward},
            },
        )
        # Read back for the new id — link ids are not reusable, so say so rather
        # than let someone assume the old id still addresses this link.
        other = outward if key == inward else inward
        direction = "outward" if key == inward else "inward"
        row = _find_link(_read_links(client, key), other, prior.get("type"), direction)
        return (
            f"{key}: link re-created as {row['id'] if row else '?'} "
            f"(original id {ref}; ids are not reusable)."
        )
    if op == "comment-rm":
        resp = client.post(f"/issue/{key}/comment", {"body": prior.get("body", "")})
        return (
            f"{key}: deleted comment re-created as {resp.get('id')} "
            f"(original id {ref}; author/timestamps cannot be restored)."
        )
    if op == "attach-rm":
        if not blob or not Path(blob).exists():
            raise SkillError(f"backup bytes missing for attachment {ref}; cannot restore.", 1)
        resp = client.upload_bytes(key, prior.get("filename", f"restored-{ref}"), Path(blob).read_bytes())
        nid = resp[0].get("id") if resp else "?"
        return f"{key}: attachment '{prior.get('filename')}' re-uploaded as {nid} (original id {ref})."
    raise SkillError(f"Don't know how to undo op '{op}'.", 1)


UNDO_FLAGS = {"--list", "--issue", "--id", "--output"}


def cmd_undo(ctx: Ctx, args: list[str]) -> None:
    do_list = False
    issue = None
    entry_id = None
    out = None
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--list":
            do_list = True
            i += 1
        elif a == "--issue":
            issue = _set_once(issue, _flag_value(args, i, a, UNDO_FLAGS), a)
            i += 2
        elif a == "--id":
            entry_id = int(_flag_value(args, i, a, UNDO_FLAGS))
            i += 2
        elif a == "--output":
            out = _set_once(out, _flag_value(args, i, a, UNDO_FLAGS), a)
            i += 2
        else:
            raise SkillError(f"Unknown undo flag: '{a}'", 1)
    j = UndoJournal()
    if do_list:
        rows = j.list(issue)
        if not rows:
            log_info("(no undo entries)")
            emit("", out=out, label="undo-list", ext="txt")
            return
        text = "\n".join(
            f"{eid}\t{time.strftime('%Y-%m-%d %H:%M', time.localtime(ts))}\t{key}\t{op}"
            f"\t{ref or '-'}\t{'undone' if undone else 'active'}"
            for (eid, ts, key, op, ref, undone) in rows
        )
        emit(text, out=out, label="undo-list", ext="txt")
        return
    # Applying an undo mutates the ticket → it is a WRITE and needs --write.
    if not ctx.want_write:
        raise SkillError("Refusing to apply undo (a write) without --write.", 1)
    row = j.latest(issue, entry_id)
    if not row:
        raise SkillError("No undoable entry found (try 'undo --list').", 4)
    msg = _apply_undo(ctx.client, row)
    j.mark_undone(row[0])
    log_success(msg)


# --------------------------------------------------------------------------
# Dispatch
# --------------------------------------------------------------------------

COMMANDS: dict[str, tuple[Any, str]] = {
    # read
    "whoami": (cmd_whoami, READ),
    "get": (cmd_get, READ),
    "description": (cmd_description, READ),
    "status": (cmd_status, READ),
    "transitions": (cmd_transitions, READ),
    "comments": (cmd_comments, READ),
    "comment-get": (cmd_comment_get, READ),
    "user": (cmd_user, READ),
    "users": (cmd_users, READ),
    "search": (cmd_search, READ),
    "links": (cmd_links, READ),
    "epic": (cmd_epic, READ),
    "attachments": (cmd_attachments, READ),
    "components": (cmd_components, READ),
    "download": (cmd_download, READ),
    "undo": (cmd_undo, READ),  # apply path enforces --write internally
    # write
    "transition": (cmd_transition, WRITE),
    "comment": (cmd_comment, WRITE),
    "comment-edit": (cmd_comment_edit, WRITE),
    "assign": (cmd_assign, WRITE),
    "create": (cmd_create, WRITE),
    "edit": (cmd_edit, WRITE),
    "attach": (cmd_attach, WRITE),
    "describe": (cmd_describe, WRITE),
    "label": (cmd_label, WRITE),
    "flag": (cmd_flag, WRITE),
    "unflag": (cmd_unflag, WRITE),
    "link": (cmd_link, WRITE),
    "unlink": (cmd_unlink, WRITE),
    "watch": (cmd_watch, WRITE),
    "unwatch": (cmd_unwatch, WRITE),
    # dangerous
    "comment-rm": (cmd_comment_rm, DANGEROUS),
    "attach-rm": (cmd_attach_rm, DANGEROUS),
}

USAGE = """\
JIRA Cloud ticket control via REST API v2 — read / write / dangerous tiers.

USAGE: jira.sh [--write] [--dangerous] <command> [args...]

GATING (global flags, accepted anywhere):
  read commands need no flag. write commands require --write. dangerous
  (destructive) commands require --dangerous, which implies --write.
  '--' ends GLOBAL flag parsing only; per-command flags after it are still
  interpreted. For a body that starts with a dash use --file / stdin.

INPUT ('-' is the stdin filename, everywhere):
  a bare '-', '--file -' and '--description-file -' all read the body from stdin.
  Inline text, a file and stdin are mutually exclusive — combining them is an error,
  never a silent winner. 'create' reads stdin ONLY when '-' is given.

OUTPUT (every READ command takes --output):
  (omitted)      stdout, spill-guarded above $JIRA_OUTPUT_MAX_BYTES (saves context)
  --output PATH  PATH gets the payload verbatim; stdout gets only "PATH<TAB>bytes"
  --output -     stdout, verbatim and unguarded — use this when piping into sed/perl,
                 the spill guard's header would otherwise corrupt the stream.

READ (all accept [--output PATH|-]):
  whoami            [--format json|tsv]        Account behind the token (verify auth).
  get      <KEY>    [--format json|tsv]        Status, type, assignee, labels, flagged, description_chars.
  description <KEY>                            The raw description body (read side of 'describe').
  status   <KEY>                               Print the current status name only.
  transitions <KEY> [--format json|tsv]        Available transitions (id, target, name).
  comments <KEY>    [--format text|json] [--max n]   Recent comments (newest first).
  comment-get <KEY> <id>                       One comment's raw body (read side of 'comment-edit').
  user     <query>  [--format json|tsv] [--refresh]  Resolve accountId (cache-backed).
  users    <query>  --project KEY | --issue KEY [--format json|tsv] [--refresh]
                                               Assignable-user search (paged + cached).
  search   <JQL>    [--format tsv|json] [--max n]    JQL issue search.
  links    <KEY>    [--format tsv|json]        Issue links: id, relation, key, status, summary.
  epic     <EPIC>   [--format text|tsv|json] [--open] [--max n]
                     All children of an Epic (parent = EPIC), dependency-sorted from
                     Blocks/Depends/Used/Follows links; --open drops done children.
  attachments <KEY>                            List attachments (id/name/size/mime/url).
  components [PROJECT]                         List a project's components (id, name); default
                                               project: JIRA_PROJECT_KEY.
  download <KEY> <att-id|filename> [--output P|-]   Download an attachment.
  undo     --list [--issue KEY]                List undoable journal entries.

WRITE (need --write):
  transition <KEY> <status-name|id>            Move to ANY status (name match, idempotent).
  comment    <KEY> [text | --file P | --file - | -] [--attach F]... [--embed F]...  Add a comment.
  comment-edit <KEY> <id> [text | --file P | --file - | -]   Replace a comment body.
  assign     <KEY> <email|accountId|@me|alias|--unassign>   Set/clear the assignee.
  create     --summary S [--type T] [--project K] [--label L]... [--component NAME]...
             [--parent EPIC-KEY]
             [--description TEXT | --description-file P | --description-file - | -]
             --component names are matched to the project's components (any case);
             an unknown name is refused with the valid ones listed. Without --component,
             the project's default components apply (JIRA_DEFAULT_COMPONENTS |
             jira_default_components, JSON {"PROJ": ["Name", ...]}); --no-component
             creates the ticket without any.
  edit      <KEY> [--parent EPIC-KEY | --no-parent] [--summary S | --title S]
             [--due YYYY-MM-DD | --no-due] [--component NAME]... | --no-component
             Change parent/summary/due/components; idempotent, undo-journaled,
             read-back verified (Jira has 204'd a parent write it didn't store).
             --component REPLACES the whole set: repeat it to keep the existing ones.
  attach     <KEY> <file>...                   Upload attachment(s).
  describe   <KEY> [text | --file P | --file - | -] [--attach F]... [--embed F]...  Set/replace description.
  label      <KEY> [--add L]... [--remove L]...   Add/remove labels.
  flag       <KEY> [text | --file P | --file - | -] | --no-comment
  unflag     <KEY> [text | --file P | --file - | -] | --no-comment
             Set/clear the 'Flagged' (Impediment) field; undo-journaled, idempotent.
             The comment is MANDATORY: flag says WHY and WHEN the flag can go (date,
             condition, review interval); unflag says why it is no longer needed.
             --no-comment skips it on purpose (and cannot be combined with text).
  link       <KEY> <type|phrase> <other-KEY>   Link two issues; reads as a sentence.
             "Blocks" / "blocks" -> KEY blocks OTHER; "is blocked by" reverses it.
             Idempotent: an identical link is reported, not duplicated.
  unlink     <KEY> <link-id>                   Remove a link ('links' prints the ids).
             KEY must be one of the link's two ends — a guard against a stale id.
  watch / unwatch <KEY> [accountId|@me]        Add/remove a watcher.
  undo       [--issue KEY] [--id N]            Apply the inverse of the last (or chosen) entry.

DANGEROUS (need --dangerous):
  comment-rm <KEY> <comment-id>                Delete a comment (snapshot kept for undo).
  attach-rm  <KEY> <attachment-id>             Delete an attachment (bytes kept for undo).

CREDENTIALS (ONE env name overrides ONE file; files are the default source):
  JIRA_URL | jira_url ;  JIRA_USERNAME | jira_username
  JIRA_API_TOKEN | jira_api_token
  The token is SCOPED: it only works through the Atlassian gateway with the site's
  Cloud ID, not at the site URL (measured 2026-12-04: site 401, gateway 200).

ENVIRONMENT:
  JIRA_CLOUD_ID | jira_cloud_id   Cloud ID of the site (default: looked up at
                                  <JIRA_URL>/_edge/tenant_info, cached in JIRA_CACHE_DIR)
  JIRA_API_ROUTE          gateway (default) | site (direct URL, classic tokens only)
  JIRA_GATEWAY_URL        gateway base (default: https://api.atlassian.com); tests only
  JIRA_PROJECT_KEY | jira_project_key   default project for create (no built-in default)
  JIRA_DEFAULT_COMPONENTS | jira_default_components
                          JSON {"PROJ": ["Name", ...]}: components create sets when
                          no --component is given
  JIRA_OUTPUT_MAX_BYTES   spill output > N bytes to a tempfile (default: 32768)
  JIRA_UPLOAD_MAX_TIME    upload timeout in seconds     (default: 300)
  JIRA_USER_CACHE_TTL     user-cache TTL in seconds     (default: 86400)
  JIRA_USER_SEARCH_CAP    max users fetched per search  (default: 1000)
  JIRA_CACHE_DIR          user cache dir  (default: $XDG_CACHE_HOME/jira-skill)
  JIRA_STATE_DIR          undo journal dir (default: $XDG_STATE_HOME/jira-skill)

EXIT CODES: 0 ok, 1 bad args / gating refusal, 2 missing prereq/creds,
            3 API/auth/network, 4 not found, 124 timeout (killed by gtimeout).
"""


def main() -> None:
    argv = sys.argv[1:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(USAGE)
        sys.exit(0)

    want_write = False
    want_dangerous = False
    rest: list[str] = []
    literal = False
    for tok in argv:
        if literal:
            rest.append(tok)
            continue
        if tok == "--":
            literal = True
            continue
        if tok == "--write":
            want_write = True
            continue
        if tok == "--dangerous":
            want_dangerous = True
            continue
        rest.append(tok)
    if want_dangerous:
        want_write = True

    if not rest:
        log_error("Missing command")
        print(USAGE, file=sys.stderr)
        sys.exit(1)
    command, cargs = rest[0], rest[1:]
    if command not in COMMANDS:
        log_error(f"Unknown command: '{command}'")
        print(USAGE, file=sys.stderr)
        sys.exit(1)

    func, tier = COMMANDS[command]
    if tier == DANGEROUS and not want_dangerous:
        log_error(f"Refusing to run '{command}': a DANGEROUS (destructive) command requires --dangerous.")
        sys.exit(1)
    if tier == WRITE and not want_write:
        log_error(f"Refusing to run '{command}': a WRITE command requires --write (or --dangerous).")
        sys.exit(1)

    ctx = Ctx(want_write, want_dangerous)
    try:
        func(ctx, cargs)
    except SkillError as e:
        log_error(str(e))
        sys.exit(e.code)
    except httpx.HTTPError as e:
        log_error(f"HTTP error: {e}")
        sys.exit(3)
    except (IndexError, ValueError) as e:
        log_error(f"Bad arguments for '{command}': {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
