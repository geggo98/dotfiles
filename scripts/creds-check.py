#!/usr/bin/env python3
"""Ask every long-lived credential on this machine whether it still authenticates.

WHY THIS EXISTS. `just audit` asks "is anything suspiciously NEW, or has upstream
WITHDRAWN it?". This asks the opposite and much duller question: "does the thing I
already trust still work?" Neither answers the other, so they stay separate commands.

Measured 2026-08-24, which is why it now exists: the Atlassian token in
`atlassian_c24_bitbucket_api_token` had expired on 2026-08-07 and nothing said so.
Classic Atlassian API tokens (`ATATT3...`) are opaque -- there is no expiry to read
out of the string -- so the first symptom was Jira answering **HTTP 404** on a
perfectly real ticket, because Jira hides issue existence from unauthenticated
callers. That reads as "the ticket does not exist" and sends you after the wrong
problem entirely. A credential that fails silently and then lies about why is worth
one deliberate probe.

Secrets are read from files, never from the environment (see the note in
modules/shells.nix). Nothing here prints a token: only the account it resolves to.

Exit codes match infra/scripts/osv-audit.py, so a caller can tell the three cases
apart without parsing stdout:
    0  every credential present authenticated (or there was nothing to check)
    1  at least one credential no longer authenticates
    2  the tool itself could not run (network, missing interpreter, bad config)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from base64 import b64encode
from dataclasses import dataclass
from pathlib import Path

TIMEOUT = 20
# An honest client name: the Cloudflare in front of mcp.atlassian.com answers 403 (error 1010)
# to urllib's default "Python-urllib" and lets a named client through (measured 2026-12-04).
UA = "nix-darwin-creds-check/1"
GATEWAY = "https://api.atlassian.com"
MCP_URL = "https://mcp.atlassian.com/v2/mcp"
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")

# Four outcomes, never collapsed into two. A credential that is simply absent on
# this host is a SKIP, not a failure -- the personal Mac has no work tokens and
# must not report red for it. (docs/scripting.md, "Any script that processes a list".)
OK, SKIP, ERROR = "ok", "skip", "error"

COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None


def paint(s: str, code: str) -> str:
    return f"\033[{code}m{s}\033[0m" if COLOR else s


def secrets_dir() -> Path:
    d = os.environ.get("SOPS_SECRETS_DIR")
    if d:
        return Path(d)
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "sops-nix" / "secrets"


def read_secret(name: str) -> str | None:
    """Read one sops-nix secret file. Absent or empty is None, never an exception."""
    p = secrets_dir() / name
    try:
        v = p.read_text().strip()
    except OSError:
        return None
    return v or None


@dataclass
class Result:
    label: str
    status: str
    detail: str


def http_identity(url: str, user: str | None, token: str, field: str | None,
                  auth: str) -> Result | str:
    """GET url and return the identity string, or a Result describing the failure.

    The two Atlassian products here do NOT share an auth scheme, and guessing
    wrong looks exactly like a dead credential:
      basic  -- Jira Cloud, email + classic API token
      bearer -- the self-hosted Confluence Data Center instance, personal
                access token. Sending this one as Basic returns 401, which
                reads as "token rejected" when the token is in fact fine."""
    req = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": UA})
    if auth == "bearer":
        req.add_header("Authorization", f"Bearer {token}")
    else:
        req.add_header("Authorization",
                       "Basic " + b64encode(f"{user}:{token}".encode()).decode())
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read()
    except urllib.error.HTTPError as e:
        # 401/403 is the credential's answer and therefore a real finding.
        # Anything else is the tool failing to get an answer at all.
        if e.code in (401, 403):
            return Result("", ERROR, f"HTTP {e.code} — token rejected")
        if e.code == 404:
            return Result("", ERROR, f"HTTP 404 — endpoint or site wrong (a bad token also 404s here)")
        raise
    if not field:
        return "authenticated"
    try:
        return str(json.loads(body).get(field) or "authenticated")
    except (ValueError, AttributeError):
        return "authenticated"


def check_atlassian(label: str, url_file: str, user_file: str | None, token_file: str,
                    path: str, field: str | None, auth: str = "basic") -> Result:
    url, token = read_secret(url_file), read_secret(token_file)
    user = read_secret(user_file) if user_file else None
    needed = [(url_file, url), (token_file, token)]
    if user_file:
        needed.append((user_file, user))
    missing = [n for n, v in needed if not v]
    if missing:
        return Result(label, SKIP, "not configured here (" + ", ".join(missing) + ")")
    try:
        # rstrip matters: confluence_url carries a trailing slash, and the
        # resulting '//rest/api/...' is a 404 that looks like a wrong endpoint.
        out = http_identity(url.rstrip("/") + path, user, token, field, auth)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise SystemExit(f"creds-check: cannot reach {url}: {e}") from e
    if isinstance(out, Result):
        return Result(label, out.status, out.detail)
    return Result(label, OK, out)


def cloud_id(site_url: str) -> str | None:
    """The site's Cloud ID: the file jira_cloud_id, else the unauthenticated tenant_info.
    Never printed (it names the tenant). None when the site does not give a UUID."""
    cid = read_secret("jira_cloud_id")
    if not cid:
        req = urllib.request.Request(site_url.rstrip("/") + "/_edge/tenant_info",
                                     headers={"Accept": "application/json", "User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                cid = json.loads(resp.read()).get("cloudId")
        except (urllib.error.URLError, TimeoutError, OSError, ValueError, AttributeError):
            return None
    cid = (cid or "").strip().lower()
    return cid if UUID_RE.match(cid) else None


def check_jira() -> Result:
    """The jira token is SCOPED: the site answers 401 and only <gateway>/ex/jira/<cloudId>
    accepts it (measured 2026-12-04). So ask the gateway first. A classic token is the other
    way round, so a gateway 401 falls back to the site rather than reporting a good token dead."""
    label = "jira_api_token"
    url, user, token = read_secret("jira_url"), read_secret("jira_username"), read_secret("jira_api_token")
    missing = [n for n, v in (("jira_url", url), ("jira_username", user), ("jira_api_token", token)) if not v]
    if missing:
        return Result(label, SKIP, "not configured here (" + ", ".join(missing) + ")")
    assert url and user and token
    site = url.rstrip("/")
    cid = cloud_id(site)
    try:
        if cid:
            out = http_identity(f"{GATEWAY}/ex/jira/{cid}/rest/api/2/myself", user, token, "displayName", "basic")
            if not isinstance(out, Result):
                return Result(label, OK, f"{out} (via the gateway)")
        out = http_identity(site + "/rest/api/2/myself", user, token, "displayName", "basic")
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise SystemExit(f"creds-check: cannot reach Jira: {e}") from e
    if not isinstance(out, Result):
        return Result(label, OK, f"{out} (classic token: accepted at the site, not at the gateway)")
    where = "the gateway and the site" if cid else "the site (no Cloud ID found for the gateway)"
    return Result(label, out.status, f"{out.detail} at {where}")


def _mcp(auth: str, body: dict, session: str | None = None) -> tuple[int, dict, str | None]:
    """One JSON-RPC POST to the Rovo MCP; the answer is JSON or an SSE stream (last object wins)."""
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "MCP-Protocol-Version": "2025-06-18", "User-Agent": UA, "Authorization": auth}
    if session:
        headers["Mcp-Session-Id"] = session
    req = urllib.request.Request(MCP_URL, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            code, raw, sid = resp.status, resp.read().decode("utf-8", "replace"), resp.headers.get("Mcp-Session-Id")
    except urllib.error.HTTPError as e:
        return e.code, {}, None
    last: dict = {}
    for line in raw.splitlines():
        line = line[5:].strip() if line.startswith("data:") else line
        if line.startswith("{"):
            try:
                last = json.loads(line)
            except ValueError:
                pass
    return code, last, sid


def _mcp_call(auth: str, session: str | None, n: int, tool: str, args: dict) -> tuple[bool, str]:
    _, obj, _ = _mcp(auth, {"jsonrpc": "2.0", "id": n, "method": "tools/call",
                            "params": {"name": tool, "arguments": args}}, session)
    res = obj.get("result") or {}
    text = "".join(c.get("text", "") for c in res.get("content") or [] if isinstance(c, dict))
    return bool(res.get("isError")) or not res, text


def check_mcp() -> Result:
    """The Rovo MCP token. A tool LIST proves nothing: with API token authentication off for the
    organisation the list is complete and every real call fails (measured 2026-12-04), so end
    with a real Jira read."""
    label = "atlassian_mcp_token"
    user, token = read_secret("jira_username"), read_secret("atlassian_mcp_token")
    missing = [n for n, v in (("jira_username", user), ("atlassian_mcp_token", token)) if not v]
    if missing:
        return Result(label, SKIP, "not configured here (" + ", ".join(missing) + ")")
    auth = "Basic " + b64encode(f"{user}:{token}".encode()).decode()
    try:
        code, _, sid = _mcp(auth, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "creds-check", "version": "1"}}})
        if code in (401, 403):
            return Result(label, ERROR, f"HTTP {code} — token rejected at the MCP endpoint")
        if code != 200:
            return Result(label, ERROR, f"MCP initialize answered HTTP {code}")
        _mcp(auth, {"jsonrpc": "2.0", "method": "notifications/initialized"}, sid)
        site, project = read_secret("jira_url"), read_secret("jira_project_key")
        if not site or not project:
            return Result(label, OK, "authenticated; no real read tried (needs jira_url and jira_project_key)")
        failed, text = _mcp_call(auth, sid, 2, "getAccessibleAtlassianResources", {})
        host = site.replace("https://", "").replace("http://", "").strip("/")
        cid = None
        if not failed:
            for r in json.loads(text)["data"]["resources"]:
                if any(x.get("id") == "jira" for x in r.get("products", [])) and \
                        r.get("url", "").replace("https://", "").strip("/") == host:
                    cid = r["cloudId"]
        if not cid:
            return Result(label, ERROR, "authenticated, but the MCP lists no Jira site for jira_url")
        failed, text = _mcp_call(auth, sid, 3, "searchJiraIssuesUsingJql",
                                 {"cloudId": cid, "jql": f"project = {project} ORDER BY created DESC",
                                  "maxResults": 1})
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit(f"creds-check: cannot check the Rovo MCP: {type(e).__name__}") from e
    if not failed:
        return Result(label, OK, "authenticated, and a real Jira read works")
    if "permission to connect via API token" in text:
        return Result(label, ERROR, "token valid, but an org admin has not allowed API token "
                      "authentication for the Rovo MCP server (admin.atlassian.com → Rovo MCP server)")
    return Result(label, ERROR, "a real Jira read failed: " + text[:120].replace(cid, "<cloudId>"))


def check_bb() -> Result:
    """The Bitbucket CLI keeps its own profile; ask it rather than duplicating it."""
    label = "bb (config-cli.yml)"
    if not shutil.which("bb"):
        return Result(label, SKIP, "bb not installed")
    try:
        p = subprocess.run(["bb", "profile", "list"], capture_output=True,
                           text=True, timeout=TIMEOUT)
    except (OSError, subprocess.TimeoutExpired) as e:
        return Result(label, ERROR, f"bb failed: {e}")
    if p.returncode != 0:
        return Result(label, ERROR, (p.stderr or p.stdout).strip().splitlines()[:1][0]
                      if (p.stderr or p.stdout).strip() else f"exit {p.returncode}")
    names = [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]
    return Result(label, OK, f"{len(names)} profile(s) configured")


def main() -> int:
    ap = argparse.ArgumentParser(
        description="Check whether the long-lived credentials on this host still authenticate.")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()

    results = [
        check_jira(),
        check_mcp(),
        check_atlassian("confluence_personal_token", "confluence_url", None,
                        "confluence_personal_token", "/rest/api/user/current",
                        "displayName", auth="bearer"),
        check_bb(),
    ]

    if args.json:
        print(json.dumps([r.__dict__ for r in results], indent=2))
    else:
        width = max(len(r.label) for r in results)
        for r in results:
            tag = {OK: paint("ok   ", "32"), SKIP: paint("skip ", "33"),
                   ERROR: paint("ERROR", "31")}[r.status]
            print(f"  {r.label:<{width}}  {tag}  {r.detail}")

    n_ok = sum(r.status == OK for r in results)
    n_skip = sum(r.status == SKIP for r in results)
    n_err = sum(r.status == ERROR for r in results)
    # Self-describing summary: all three counts every run, so "2 ok" can never be
    # mistaken for "everything is fine" when one entry was silently skipped.
    print(f"\n{n_ok} ok, {n_skip} skipped (not configured here), {n_err} failing", end="")
    print(" — nothing to do." if n_err == 0 else " — fix what is described next to each ERROR.")
    return 1 if n_err else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit as e:
        if isinstance(e.code, str):
            print(e.code, file=sys.stderr)
            sys.exit(2)
        raise
