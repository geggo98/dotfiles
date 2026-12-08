#!/usr/bin/env bash
# Integration test for the jira skill: runs the real client (jira.sh → jira.py) against a
# local stdlib mock (no real JIRA). Asserts the read/write/dangerous gating, stdout/stderr
# split, paginated user search with a 429 retry + SQLite cache, and the undo round-trip.
#
# Requires: uv, gtimeout (same as the skill). Run from anywhere.
set -uo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="$(cd "$HERE/.." && pwd)"
CLIENT="$SKILL/scripts/jira.sh"

TMP="$(mktemp -d)"
export JIRA_CACHE_DIR="$TMP/cache"     # isolate the user cache
export JIRA_STATE_DIR="$TMP/state"     # isolate the undo journal
export JIRA_OUTPUT_MAX_BYTES=1000000   # don't spill during the test
export SOPS_SECRETS_DIR="$TMP/nosops"  # ensure no real sops creds leak in
PORTFILE="$TMP/port"; REQLOG="$TMP/reqlog"; BODYLOG="$TMP/bodylog"
: >"$REQLOG"; : >"$BODYLOG"

pass=0; fail=0
ok(){ echo "  PASS: $1"; pass=$((pass+1)); }
no(){ echo "  FAIL: $1"; fail=$((fail+1)); }

cleanup(){
  local p
  for p in "${MOCK_PID:-}" "${GW_PID:-}" "${BAD_PID:-}" "${NOLOOK_PID:-}"; do
    [[ -n "$p" ]] && kill "$p" 2>/dev/null
  done
  rm -rf "$TMP"
}
trap cleanup EXIT

echo "== starting mock =="
python3 "$HERE/mock_server.py" "$PORTFILE" "$REQLOG" "$BODYLOG" & MOCK_PID=$!
for _ in $(seq 1 50); do [[ -s "$PORTFILE" ]] && break; sleep 0.1; done
PORT="$(cat "$PORTFILE" 2>/dev/null || true)"
[[ -n "$PORT" ]] || { echo "mock failed to start"; exit 1; }
BASE="http://127.0.0.1:$PORT"
echo "mock on $BASE"

export JIRA_URL="$BASE"
export JIRA_USERNAME="test@example.com"
export JIRA_API_TOKEN="secret-token"
export JIRA_PROJECT_KEY="PROJ"
# The tests above talk to a plain mock at the site URL, as a classic token would. The
# gateway tests at the end set the route themselves.
export JIRA_API_ROUTE="site"
# A Cloud ID or gateway set in the developer's shell must not leak into the cases.
unset JIRA_CLOUD_ID JIRA_GATEWAY_URL

run(){ "$CLIENT" "$@"; }
count(){ grep -c "$1" "$REQLOG" 2>/dev/null || true; }

echo "== test 1: read commands need no flag =="
out="$(run whoami 2>/dev/null)"; rc=$?
{ [[ $rc -eq 0 ]] && grep -q "acc-self" <<<"$out"; } && ok "whoami (read, no flag)" || no "whoami rc=$rc out=$out"
run get JIRA-1 >/dev/null 2>&1 && ok "get (read)" || no "get failed"
run status JIRA-1 >/dev/null 2>&1 && ok "status (read)" || no "status failed"
run transitions JIRA-1 >/dev/null 2>&1 && ok "transitions (read)" || no "transitions failed"
run comments JIRA-1 >/dev/null 2>&1 && ok "comments (read)" || no "comments failed"
run search 'project = PROJ' >/dev/null 2>&1 && ok "search (read)" || no "search failed"

echo "== test 2: write gating (comment) =="
before="$(count 'POST /rest/api/2/issue/JIRA-1/comment')"
err="$(printf 'hello' | run comment JIRA-1 - 2>&1 >/dev/null)"; rc=$?
after="$(count 'POST /rest/api/2/issue/JIRA-1/comment')"
{ [[ $rc -eq 1 ]] && grep -q -- "--write" <<<"$err" && [[ "$before" == "$after" ]]; } \
  && ok "comment without --write is refused (no POST)" || no "comment gating rc=$rc (before=$before after=$after)"

cid="$(printf 'hello' | run --write comment JIRA-1 - 2>/dev/null)"; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$cid" =~ ^[0-9]+$ ]]; } \
  && ok "comment with --write posts; stdout is only the id ($cid)" || no "comment --write rc=$rc cid='$cid'"

echo "== test 3: dangerous gating (comment-rm) =="
before="$(count 'DELETE /rest/api/2/issue/JIRA-1/comment/1001')"
err="$(run --write comment-rm JIRA-1 1001 2>&1)"; rc=$?
after="$(count 'DELETE /rest/api/2/issue/JIRA-1/comment/1001')"
{ [[ $rc -eq 1 ]] && grep -q -- "--dangerous" <<<"$err" && [[ "$before" == "$after" ]]; } \
  && ok "comment-rm with only --write is refused (no DELETE)" || no "dangerous gating rc=$rc (before=$before after=$after)"
run --dangerous comment-rm JIRA-1 1001 >/dev/null 2>&1 && ok "comment-rm with --dangerous deletes" || no "comment-rm --dangerous failed"

echo "== test 4: user search — pagination + 429 retry + cache =="
lines="$(run user someUser --format tsv 2>/dev/null | wc -l | tr -d ' ')"
n1="$(count '/rest/api/2/user/search')"
[[ "$lines" == "60" ]] && ok "user search paged through 60 users" || no "expected 60 users, got $lines"
[[ "${n1:-0}" -ge 2 ]] && ok "hit API >=2x (429 retry + pagination: $n1 requests)" || no "expected >=2 user/search requests, got $n1"
run user someUser --format tsv >/dev/null 2>&1
n2="$(count '/rest/api/2/user/search')"
[[ "$n1" == "$n2" ]] && ok "second lookup served from SQLite cache (no new API request)" || no "cache miss: $n1 -> $n2"

echo "== test 5: undo round-trip (describe) =="
# `get` reports only description_chars, so assert on the PUT bodies the mock logged:
# describe must overwrite with NEW, and undo must restore the ORIGINAL — which only works
# if the prior value was snapshotted before the overwrite.
run --write describe JIRA-1 "NEW DESC" >/dev/null 2>&1
grep -q '"description": "NEW DESC"' "$BODYLOG" \
  && ok "describe overwrote the description (PUT NEW DESC)" || no "describe PUT missing"
run undo --list --issue JIRA-1 2>/dev/null | grep -q "describe" \
  && ok "undo --list shows the describe entry (read, no flag)" || no "undo --list missing entry"
err="$(run undo --issue JIRA-1 2>&1)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q -- "--write" <<<"$err"; } \
  && ok "undo apply without --write is refused" || no "undo gating rc=$rc"
run --write undo --issue JIRA-1 >/dev/null 2>&1 && ok "undo apply succeeds with --write" || no "undo apply failed"
grep -q '"description": "ORIG DESC"' "$BODYLOG" \
  && ok "undo restored the original description (PUT ORIG DESC)" || no "undo did not restore the description"

echo "== test 6: create — where the description comes from =="
c_before="$(count 'POST /rest/api/2/issue$')"

# THE REGRESSION: '--description -' used to store the literal string "-" and drop stdin.
k="$(printf 'BODY-FROM-STDIN' | run --write create --summary S1 --description - 2>"$TMP/e6a")"
[[ "$k" =~ ^[A-Z]+-[0-9]+$ ]] && ok "create --description - returns a key ($k)" || no "create key='$k'"
d="$(run description "$k" 2>/dev/null)"
[[ "$d" == "BODY-FROM-STDIN" ]] && ok "--description - read stdin" || no "expected stdin body, got '$d'"
[[ "$d" != "-" ]] && ok "description is not the literal '-'" || no "REGRESSION: literal '-' stored"
grep -q -- "--description-file -" "$TMP/e6a" \
  && ok "--description - points at the canonical spelling on stderr" || no "no canonical-form hint"
grep -q "description: 15 chars" "$TMP/e6a" \
  && ok "create reports the description size it sent" || no "no size in the success line"

# canonical spelling: same result, and no hint
k="$(printf 'BODY-VIA-FILE-DASH' | run --write create --summary S2 --description-file - 2>"$TMP/e6b")"
[[ "$(run description "$k" 2>/dev/null)" == "BODY-VIA-FILE-DASH" ]] \
  && ok "--description-file - reads stdin" || no "--description-file - broke"
grep -q -- "--description-file -" "$TMP/e6b" \
  && no "canonical form should not warn" || ok "canonical form warns about nothing"

# bare '-' (the form SKILL.md documents) still works
k="$(printf 'BODY-BARE-DASH' | run --write create --summary S3 - 2>/dev/null)"
[[ "$(run description "$k" 2>/dev/null)" == "BODY-BARE-DASH" ]] && ok "bare - still reads stdin" || no "bare - broke"

k="$(run --write create --summary S4 --description 'inline text' 2>/dev/null)"
[[ "$(run description "$k" 2>/dev/null)" == "inline text" ]] && ok "--description TEXT" || no "inline desc broke"

printf 'FROM-FILE' >"$TMP/desc.wiki"
k="$(run --write create --summary S5 --description-file "$TMP/desc.wiki" 2>/dev/null)"
[[ "$(run description "$k" 2>/dev/null)" == "FROM-FILE" ]] && ok "--description-file PATH" || no "desc-file broke"

run --write create --summary S6 >/dev/null 2>&1 && ok "create without a description" || no "description became mandatory"

# stdin is a pipe but no '-' was asked for -> it must be ignored, never read
k="$(printf 'MUST-NOT-APPEAR' | run --write create --summary S7 2>/dev/null)"
[[ -z "$(run description "$k" 2>/dev/null)" ]] && ok "create ignores an unrequested pipe" || no "create read stdin unasked"

# no project anywhere (no env, no file, no --project): refuse before POSTing
b="$(count 'POST /rest/api/2/issue$')"
err="$(env -u JIRA_PROJECT_KEY "$CLIENT" --write create --summary S6b 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 2 ]] && grep -q jira_project_key <<<"$err" && [[ "$b" == "$(count 'POST /rest/api/2/issue$')" ]]; } \
  && ok "create without a project is refused, nothing POSTed" || no "missing project not rejected (rc=$rc)"

echo "== test 7: conflicting / malformed create arguments =="
b="$(count 'POST /rest/api/2/issue$')"
err="$(printf 'x' | run --write create --summary S8 --description X - 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q -- '--description' <<<"$err" && [[ "$b" == "$(count 'POST /rest/api/2/issue$')" ]]; } \
  && ok "--description X + - is an error, nothing POSTed" || no "conflict not rejected (rc=$rc)"
err="$(run --write create --summary S9 --description X --description-file "$TMP/desc.wiki" 2>&1 >/dev/null)"; rc=$?
[[ $rc -eq 1 ]] && ok "--description + --description-file is an error" || no "file/inline conflict not rejected"
b="$(count 'POST /rest/api/2/issue$')"
run --write create --summary --type >/dev/null 2>&1; rc=$?
{ [[ $rc -eq 1 ]] && [[ "$b" == "$(count 'POST /rest/api/2/issue$')" ]]; } \
  && ok "--summary --type is an error, no ticket titled '--type'" || no "created a ticket titled '--type'"
run --write create --summary A --summary B >/dev/null 2>&1; rc=$?
[[ $rc -eq 1 ]] && ok "a repeated --summary is an error" || no "duplicate --summary silently took the last"
run --write create --summary '--frozen fails on uv 0.9' >/dev/null 2>&1 \
  && ok "a legitimate dash-leading summary is accepted" || no "dash-leading summary rejected"

echo "== test 8: '-' as a filename, and --output =="
printf 'VIA-FILE-DASH' | run --write describe JIRA-1 --file - >/dev/null 2>&1
grep -q '"description": "VIA-FILE-DASH"' "$BODYLOG" && ok "describe --file - reads stdin" || no "describe --file - broke"
cid="$(printf 'COMMENT-VIA-FILE-DASH' | run --write comment JIRA-1 --file - 2>/dev/null)"
[[ "$(run comment-get JIRA-1 "$cid" 2>/dev/null)" == "COMMENT-VIA-FILE-DASH" ]] \
  && ok "comment --file - reads stdin; comment-get reads it back" || no "comment --file - / comment-get broke"

run description JIRA-1 --output "$TMP/out.txt" >"$TMP/out.stdout" 2>/dev/null
{ [[ "$(cat "$TMP/out.txt")" == "VIA-FILE-DASH" ]] && grep -q "$TMP/out.txt" "$TMP/out.stdout"; } \
  && ok "--output PATH writes the payload, stdout gets only the path" || no "--output PATH broke"
[[ "$(wc -c <"$TMP/out.stdout")" -lt 100 ]] && ok "--output PATH keeps stdout tiny" || no "--output PATH flooded stdout"

JIRA_OUTPUT_MAX_BYTES=10 run description JIRA-1 --output - 2>/dev/null | grep -q '^VIA-FILE-DASH$' \
  && ok "--output - bypasses the spill guard (pipe-safe)" || no "--output - was truncated"
JIRA_OUTPUT_MAX_BYTES=10 run description JIRA-1 2>/dev/null | grep -q 'truncated' \
  && ok "without --output the spill guard still protects context" || no "spill guard stopped working"

# the round-trip the whole --output/'-' contract exists for
run description JIRA-1 --output - 2>/dev/null | sed 's/VIA-FILE-DASH/ROUNDTRIPPED/' \
  | run --write describe JIRA-1 --file - >/dev/null 2>&1
[[ "$(run description JIRA-1 2>/dev/null)" == "ROUNDTRIPPED" ]] \
  && ok "read -> sed -> write round-trip" || no "round-trip broke"

echo "== test 9: get is verifiable and stays machine-readable =="
run get JIRA-1 --format json 2>/dev/null | python3 -c 'import json,sys; json.load(sys.stdin)' 2>/dev/null \
  && ok "get --format json is valid JSON" || no "get json unparseable"
n="$(run get JIRA-1 --format json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["description_chars"])' 2>/dev/null)"
[[ "$n" == "12" ]] && ok "get reports description_chars=12 (ROUNDTRIPPED)" || no "description_chars=$n, expected 12"
run get JIRA-99 --format json 2>/dev/null | python3 -c 'import json,sys; json.load(sys.stdin)' 2>/dev/null \
  && ok "get json stays parseable on a 60KB description" || no "get json spilled and broke jq/json"
JIRA_OUTPUT_MAX_BYTES=10000 run description JIRA-99 2>/dev/null | grep -q 'truncated' \
  && ok "description spills a 60KB body instead of flooding context" || no "description did not spill"

echo "== test 10: input that used to be dropped silently =="
run --write describe JIRA-1 "part one" "part two" >/dev/null 2>&1; rc=$?
[[ $rc -eq 1 ]] && ok "describe rejects a second inline text" || no "describe silently dropped 'part one'"
run --write comment JIRA-1 "a" "b" >/dev/null 2>&1; rc=$?
[[ $rc -eq 1 ]] && ok "comment rejects a second inline text" || no "comment silently dropped 'a'"
run get JIRA-1 JIRA-99 >/dev/null 2>&1; rc=$?
[[ $rc -eq 1 ]] && ok "get rejects a second issue key" || no "get silently read the wrong issue"
run --write comment JIRA-1 --file "" >/dev/null 2>&1; rc=$?
[[ $rc -eq 1 ]] && ok "an empty --file path is an error" || no "empty --file silently ignored"
b="$(count 'PUT /rest/api/2/issue/JIRA-1$')"
run --write label JIRA-1 --add --remove >/dev/null 2>&1; rc=$?
{ [[ $rc -eq 1 ]] && [[ "$b" == "$(count 'PUT /rest/api/2/issue/JIRA-1$')" ]]; } \
  && ok "label --add --remove is an error, no label named '--remove'" || no "added a label called '--remove'"
run --write comment JIRA-1 --file a --file b >/dev/null 2>&1; rc=$?
[[ $rc -eq 1 ]] && ok "a repeated --file is an error" || no "duplicate --file silently took the last"

echo "== test 11: the sops file outranks a generic env alias =="
# Regression guard for the 2026-08-24 bug: modules/shells.nix exported
# ATLASSIAN_API_TOKEN globally, holding a *Bitbucket* token, and the credential
# chain consulted every env name before any file -- so the alias beat the
# correct jira_api_token file and every call failed. It failed as 404, not 401,
# because Jira hides issue existence from unauthenticated callers, so it read
# like a missing ticket. The chain is now ONE env name then ONE file.
mkdir -p "$TMP/sops"
printf 'secret-token' >"$TMP/sops/jira_api_token"
printf '%s' "$BASE"   >"$TMP/sops/jira_url"
printf 'test@example.com' >"$TMP/sops/jira_username"

out="$(env -u JIRA_API_TOKEN -u JIRA_URL -u JIRA_USERNAME \
        SOPS_SECRETS_DIR="$TMP/sops" ATLASSIAN_API_TOKEN=bogus-bitbucket-token \
        "$CLIENT" whoami 2>&1)"; rc=$?
{ [[ $rc -eq 0 ]] && grep -q "acc-self" <<<"$out"; } \
  && ok "a bogus \$ATLASSIAN_API_TOKEN does not shadow the jira_api_token file" \
  || no "env alias still shadows the file rc=$rc out=$out"

# ...and a failure names the source it actually used. The mock does not verify
# tokens, so provoke the message with a 404 rather than a 401 -- which is also
# the exact path that made the original bug unreadable.
err="$(env -u JIRA_URL -u JIRA_USERNAME SOPS_SECRETS_DIR="$TMP/sops" \
        JIRA_API_TOKEN=explicit-token "$CLIENT" get JIRA-404 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -ne 0 ]] && grep -q 'token source: \$JIRA_API_TOKEN (environment override)' <<<"$err"; } \
  && ok "an explicit \$JIRA_API_TOKEN overrides the file, and the error names it" \
  || no "override precedence or source reporting broken rc=$rc err=$err"

# A 404 must say that a bad token also produces 404, or it reads as a missing ticket.
err="$(env -u JIRA_API_TOKEN -u JIRA_URL -u JIRA_USERNAME SOPS_SECRETS_DIR="$TMP/sops" \
        "$CLIENT" get JIRA-404 2>&1 >/dev/null)"
{ grep -q 'jira_api_token' <<<"$err" && grep -q 'also answers 404' <<<"$err"; } \
  && ok "a 404 names the token source and warns that auth also yields 404" \
  || no "404 is not self-diagnosing: $err"

echo "== test 12: issue links — direction, ids, idempotency, unlink, undo =="
# The bug this block exists for: cmd_link filled inwardIssue/outwardIssue the
# wrong way round, so `link A "Blocks" B` recorded "B blocks A". Nothing caught
# it because (a) there was no test, (b) the command reported its INTENT
# ("Linked A —Blocks→ B") rather than what Jira had stored, and (c) `links`
# printed no id, so the wrong link could not even be named, let alone deleted.
A=JIRA-1; B=JIRA-2
lpost(){ count 'POST /rest/api/2/issueLink$'; }
ldel(){ count 'DELETE /rest/api/2/issueLink/'; }
# The inward/outward keys of the most recent POST /issueLink, as the client sent it.
lastlink(){ python3 - "$BODYLOG" <<'PY'
import json, sys
last = None
for line in open(sys.argv[1]):
    d = json.loads(line)
    if d["method"] == "POST" and d["path"] == "/rest/api/2/issueLink":
        last = d["body"]
if last:
    print(last["inwardIssue"]["key"], last["outwardIssue"]["key"], last["type"]["name"])
PY
}
# One link row from `links`, by link id: "<relation>|<other>"
lrow(){ run links "$1" --format tsv --output - 2>/dev/null \
          | perl -F'\t' -lane 'print "$F[1]|$F[2]" if $F[0] eq $ENV{LID}'; }

b="$(lpost)"
err="$(run link $A "Blocks" $B 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q -- "--write" <<<"$err" && [[ "$b" == "$(lpost)" ]]; } \
  && ok "link without --write is refused (no POST)" || no "link gating rc=$rc (before=$b after=$(lpost))"

lid="$(run --write link $A "Blocks" $B 2>"$TMP/e12a")"; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$lid" =~ ^[0-9]+$ ]]; } \
  && ok "link --write puts the link id on stdout ($lid)" || no "link rc=$rc lid='$lid'"

# THE REGRESSION GUARD. Measured on the live site: the payload's inwardIssue is
# the SUBJECT of the type's outward description, so "A blocks B" is
# {inwardIssue: A, outwardIssue: B}. Swapped, this line reads "$B $A Blocks".
[[ "$(lastlink)" == "$A $B Blocks" ]] \
  && ok "payload direction: inwardIssue=$A, outwardIssue=$B for 'A blocks B'" \
  || no "REGRESSION: payload is '$(lastlink)', expected '$A $B Blocks'"

grep -q "$A blocks $B" "$TMP/e12a" \
  && ok "link reports the read-back result ('$A blocks $B'), not its intent" \
  || no "no rendered result on stderr: $(cat "$TMP/e12a")"

LID="$lid" lrow $A | grep -qx "blocks|$B" \
  && ok "links lists the new link by id, relation 'blocks'" || no "links row: $(LID=$lid lrow $A)"

b="$(lpost)"
lid2="$(run --write link $A "Blocks" $B 2>"$TMP/e12b")"; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$lid2" == "$lid" ]] && [[ "$b" == "$(lpost)" ]] \
  && grep -q "already exists" "$TMP/e12b"; } \
  && ok "an identical link is warned about and NOT duplicated (id $lid2 reported again)" \
  || no "idempotency broke rc=$rc lid2='$lid2' posts $b->$(lpost)"

# The inward phrasing: "A Uses B" is the inward reading of type `Used`, so the
# payload must be swapped — the caller never has to think about direction.
lid3="$(run --write link $A "Uses" $B 2>/dev/null)"
[[ "$(lastlink)" == "$B $A Used" ]] \
  && ok "an inward phrase reverses the payload (inwardIssue=$B)" \
  || no "inward phrase payload is '$(lastlink)', expected '$B $A Used'"
LID="$lid3" lrow $A | grep -qx "Uses|$B" \
  && ok "links renders it back as the inward phrase ('Uses')" || no "links row: $(LID=$lid3 lrow $A)"

# "Used by" is the outward of `Used` AND the inward of `Depends` — a real
# collision on the live site, not an invented one.
b="$(lpost)"
err="$(run --write link $A "Used by" $B 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q "Depends" <<<"$err" && grep -q "Used" <<<"$err" \
  && [[ "$b" == "$(lpost)" ]]; } \
  && ok "an ambiguous phrase names both candidate types and posts nothing" \
  || no "ambiguity not reported rc=$rc err=$err"
# ...and the two candidates must READ differently. Echoing the phrase the caller
# typed renders both as "KEY 'Used by' OTHER" — that names the ambiguity without
# resolving it, which is what the first version of this message did. Only the
# canonical outward direction tells them apart.
{ grep -q "$A Used by $B" <<<"$err" && grep -q "$B Depends on $A" <<<"$err"; } \
  && ok "the two candidates are rendered so they differ (outward direction, real keys)" \
  || no "ambiguity message does not distinguish the candidates: $err"

# ...while a SYMMETRIC type matches both directions harmlessly and must not be
# reported as ambiguous.
run --write link $A "relates to" $B >/dev/null 2>&1 \
  && ok "a symmetric phrase ('relates to') resolves instead of erroring" || no "symmetric phrase rejected"

b="$(lpost)"
err="$(run --write link $A "frobnicates" $B 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q "Blocks" <<<"$err" && [[ "$b" == "$(lpost)" ]]; } \
  && ok "an unknown phrase lists the available types and posts nothing" || no "unknown phrase rc=$rc"

b="$(lpost)"
run --write link $A "Blocks" $A >/dev/null 2>&1; rc=$?
{ [[ $rc -eq 1 ]] && [[ "$b" == "$(lpost)" ]]; } \
  && ok "linking an issue to itself is refused" || no "self-link accepted"

b="$(ldel)"
err="$(run unlink $A "$lid" 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q -- "--write" <<<"$err" && [[ "$b" == "$(ldel)" ]]; } \
  && ok "unlink without --write is refused (no DELETE)" || no "unlink gating rc=$rc"

# The KEY argument is the guard: the API would happily delete this by id alone.
lidx="$(run --write link JIRA-99 "Blocks" $B 2>/dev/null)"
b="$(ldel)"
err="$(run --write unlink $A "$lidx" 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q "does not touch" <<<"$err" && [[ "$b" == "$(ldel)" ]]; } \
  && ok "unlink refuses a link that does not touch KEY (no DELETE)" || no "KEY guard rc=$rc err=$err"

run --write unlink $A "$lid" >/dev/null 2>&1 && ok "unlink deletes with --write" || no "unlink failed"
[[ -z "$(LID=$lid lrow $A)" ]] && ok "the deleted link is gone from links" || no "link $lid survived unlink"

# undo, both directions
lid4="$(run --write link $A "Blocks" $B 2>/dev/null)"
run --write undo --issue $A >/dev/null 2>&1
[[ -z "$(LID=$lid4 lrow $A)" ]] && ok "undo removes a link that 'link' journalled" || no "undo did not remove link $lid4"
run --write unlink $A "$lid3" >/dev/null 2>&1
run --write undo --issue $A >/dev/null 2>&1
run links $A --format tsv --output - 2>/dev/null | perl -F'\t' -lane 'print $F[1]' | grep -qx "Uses" \
  && ok "undo re-creates a link that 'unlink' deleted (relation preserved)" || no "undo did not restore the unlinked link"

echo "== test 13: create — --type Epic and --parent =="
k="$(run --write create --type Epic --summary "New Epic" 2>/dev/null)"
typ="$(run get "$k" --format json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["type"])')"
[[ "$typ" == "Epic" ]] && ok "create --type Epic creates an Epic" || no "create --type Epic gave type '$typ'"

# JIRA-30, not JIRA-10: the `epic` tests below assume JIRA-10's child count is fixed.
k="$(run --write create --summary "Child via create" --parent JIRA-30 2>/dev/null)"
[[ "$k" =~ ^[A-Z]+-[0-9]+$ ]] && ok "create --parent returns a key ($k)" || no "create --parent key='$k'"
got="$(run get "$k" --format json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["parent"])')"
[[ "$got" == "JIRA-30" ]] && ok "create --parent stored the parent (read back via get)" || no "parent not stored: '$got'"

b="$(count 'POST /rest/api/2/issue$')"
err="$(run --write create --summary "Bad parent" --parent not-a-key 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && [[ "$b" == "$(count 'POST /rest/api/2/issue$')" ]]; } \
  && ok "a malformed --parent key is rejected before any POST" || no "malformed parent rc=$rc posts $b->$(count 'POST /rest/api/2/issue$')"

err="$(run --write create --summary "Nonexistent parent" --parent JIRA-9999 2>&1 >/dev/null)"; rc=$?
[[ $rc -eq 3 ]] && ok "a well-formed but nonexistent --parent fails from the server (rc 3)" || no "nonexistent parent rc=$rc"

echo "== test 14: edit — parent/summary/title/due, idempotent, read-back verified =="
err="$(run edit JIRA-11 --no-due 2>&1)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q -- "--write" <<<"$err"; } && ok "edit without --write is refused" || no "edit gating rc=$rc"

b="$(count 'PUT /rest/api/2/issue/JIRA-31$')"
out="$(run --write edit JIRA-31 --parent JIRA-20 2>&1)"; rc=$?
{ [[ $rc -eq 0 ]] && grep -q "parent → JIRA-20" <<<"$out"; } \
  && ok "edit --parent sets and reports the read-back result" || no "edit --parent rc=$rc out=$out"
after1="$(count 'PUT /rest/api/2/issue/JIRA-31$')"
[[ "$after1" -gt "$b" ]] && ok "edit --parent sent exactly one PUT" || no "no PUT sent for edit --parent"

out="$(run --write edit JIRA-31 --parent JIRA-20 2>&1)"; rc=$?
{ [[ $rc -eq 0 ]] && grep -q "nothing to change" <<<"$out" && [[ "$(count 'PUT /rest/api/2/issue/JIRA-31$')" == "$after1" ]]; } \
  && ok "a repeated identical --parent is a no-op (no PUT)" || no "edit --parent not idempotent"

run --write edit JIRA-31 --no-parent >/dev/null 2>&1
after2="$(count 'PUT /rest/api/2/issue/JIRA-31$')"
got="$(run get JIRA-31 --format json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["parent"])')"
[[ "$got" == "None" ]] && ok "edit --no-parent clears the parent" || no "--no-parent left parent='$got'"
out="$(run --write edit JIRA-31 --no-parent 2>&1)"; rc=$?
{ [[ $rc -eq 0 ]] && grep -q "nothing to change" <<<"$out" && [[ "$(count 'PUT /rest/api/2/issue/JIRA-31$')" == "$after2" ]]; } \
  && ok "a repeated --no-parent is a no-op — the mock would 500 a redundant null" || no "repeated --no-parent sent a PUT"

b="$(count 'PUT /rest/api/2/issue/JIRA-31$')"
err="$(run --write edit JIRA-31 --summary S --title T 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && [[ "$b" == "$(count 'PUT /rest/api/2/issue/JIRA-31$')" ]]; } \
  && ok "--summary and --title together is an error, no PUT" || no "summary/title conflict not rejected rc=$rc"

run --write edit JIRA-31 --title "Retire old form v2" >/dev/null 2>&1
got="$(run get JIRA-31 --format json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["summary"])')"
[[ "$got" == "Retire old form v2" ]] && ok "--title is an alias for --summary" || no "--title gave summary='$got'"

err="$(run --write edit JIRA-31 --due 2026-02-30 2>&1 >/dev/null)"; rc=$?
[[ $rc -eq 1 ]] && ok "an invalid calendar date is rejected" || no "bad date rc=$rc"

run --write edit JIRA-31 --due 2026-10-01 >/dev/null 2>&1
got="$(run get JIRA-31 --format json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["due"])')"
[[ "$got" == "2026-10-01" ]] && ok "--due sets the due date" || no "--due gave due='$got'"
run --write edit JIRA-31 --no-due >/dev/null 2>&1
got="$(run get JIRA-31 --format json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["due"])')"
[[ "$got" == "None" ]] && ok "--no-due clears the due date" || no "--no-due left due='$got'"

err="$(run --write edit JIRA-31 --parent JIRA-31 2>&1 >/dev/null)"; rc=$?
[[ $rc -eq 1 ]] && ok "edit refuses an issue as its own parent" || no "self-parent accepted"

err="$(run --write edit JIRA-31 2>&1 >/dev/null)"; rc=$?
[[ $rc -eq 1 ]] && ok "edit with no flags is an error" || no "no-op edit accepted"

# One journal entry per `edit` call, covering every field it changed — so a single
# undo restores all three together, whatever JIRA-31's state happened to be before.
before="$(run get JIRA-31 --format json 2>/dev/null)"
run --write edit JIRA-31 --parent JIRA-20 --title "Renamed via edit" --due 2026-11-01 >/dev/null 2>&1
run --write undo --issue JIRA-31 >/dev/null 2>&1
after="$(run get JIRA-31 --format json 2>/dev/null)"
[[ "$before" == "$after" ]] \
  && ok "undo restores parent, summary and due together from one edit" \
  || no "undo of a combined edit did not fully restore: before=$before after=$after"

# JIRA-3's PUT handler always 204s a `parent` write without applying it
# (JRACLOUD-78657) — edit's read-back guard must catch that, not report success.
b="$(count 'PUT /rest/api/2/issue/JIRA-3$')"
err="$(run --write edit JIRA-3 --parent JIRA-10 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 3 ]] && grep -q "read-back disagrees" <<<"$err" \
  && [[ "$(count 'PUT /rest/api/2/issue/JIRA-3$')" -gt "$b" ]]; } \
  && ok "edit detects a PUT that 204s without applying the change" || no "read-back guard rc=$rc err=$err"
got="$(run get JIRA-3 --format json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin)["parent"])')"
[[ "$got" == "None" ]] && ok "the sabotaged parent write really did not take effect" || no "JIRA-3 parent unexpectedly set to '$got'"

echo "== test 15: epic — dependency-sorted children, cycles, --open, --max =="
tsv="$(run epic JIRA-10 --format tsv --output - 2>/dev/null)"
order="$(echo "$tsv" | perl -F'\t' -lane 'print $F[2]' | paste -sd, -)"
[[ "$order" == "JIRA-11,JIRA-12,JIRA-14,JIRA-13,JIRA-16,JIRA-15" ]] \
  && ok "epic orders children: Blocks/Used/Depends/Follows all respected, tie-break by Rank" \
  || no "epic order: $order"

levels="$(echo "$tsv" | perl -F'\t' -lane 'print $F[1]' | paste -sd, -)"
[[ "$levels" == "0,1,0,2,0,1" ]] && ok "epic levels are the longest-path wave numbers" || no "epic levels: $levels"

echo "$tsv" | perl -F'\t' -lane 'print "$F[2]\t$F[6]"' | grep -qP '^JIRA-13\t(JIRA-12,JIRA-14|JIRA-14,JIRA-12)$' \
  && ok "epic 'after' lists both predecessors of a multi-parent child" || no "JIRA-13 after column wrong: $(echo "$tsv" | perl -F'\t' -lane 'print if $F[2] eq "JIRA-13"')"

json="$(run epic JIRA-10 --format json --output - 2>/dev/null)"
python3 -c 'import json,sys; json.load(sys.stdin)' <<<"$json" \
  && ok "epic --format json is valid JSON" || no "epic json unparseable"
python3 -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d["cycles"]==[] else 1)' <<<"$json" \
  && ok "epic JIRA-10 reports no cycles" || no "epic JIRA-10 wrongly reported a cycle"

echo "$json" >"$TMP/epic10.json"
python3 - "$TMP/epic10.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
by_key = {c["key"]: c for c in d["children"]}
j11, j15 = by_key["JIRA-11"], by_key["JIRA-15"]
rel11 = [l for l in j11["links"] if l["type"] == "Relates"]
ok = bool(rel11) and rel11[0]["key"] == "JIRA-15"
ok = ok and "JIRA-15" not in j11["after"] and "JIRA-11" not in j15["after"]
sys.exit(0 if ok else 1)
PY
rc=$?
[[ $rc -eq 0 ]] && ok "'Relates' is shown but does not affect the topological order" || no "Relates leaked into ordering"

text="$(run epic JIRA-10 --format text 2>/dev/null)"
grep -q "blocks JIRA-2 (outside epic, To Do)" <<<"$text" \
  && ok "an outside-epic link is shown with its status and marked 'outside epic'" || no "outside-epic link not rendered: $text"

open_order="$(run epic JIRA-10 --format tsv --open --output - 2>/dev/null | perl -F'\t' -lane 'print $F[2]' | paste -sd, -)"
[[ "$open_order" == "JIRA-11,JIRA-12,JIRA-14,JIRA-13,JIRA-15" ]] \
  && ok "--open drops the Done child and its edge, re-leveling what depended on it" \
  || no "--open order: $open_order"

err="$(run epic JIRA-20 --format tsv 2>&1 >/dev/null)"
cyc_levels="$(run epic JIRA-20 --format tsv --output - 2>/dev/null | perl -F'\t' -lane 'print $F[1]' | sort -u)"
{ [[ "$cyc_levels" == "cycle" ]] && grep -q "dependency cycle among" <<<"$err"; } \
  && ok "a real 2-cycle is reported as a cycle, not silently ordered" || no "cycle handling broke: levels=$cyc_levels err=$err"

err="$(run epic JIRA-1 --format tsv 2>&1 >/dev/null)"
grep -q "not an Epic" <<<"$err" && ok "epic on a non-Epic key warns but still lists" || no "no non-Epic warning: $err"

err="$(run epic JIRA-10 --format tsv --max 2 2>&1 >/dev/null)"
# No --output here (unlike elsewhere in this file): "-" is byte-exact with no added
# trailing newline, which would make `wc -l` undercount by one against a 2-line body.
n="$(run epic JIRA-10 --format tsv --max 2 2>/dev/null | wc -l | tr -d ' ')"
{ grep -q -- "--max" <<<"$err" && [[ "$n" == "2" ]]; } \
  && ok "--max caps the children and warns about truncation" || no "--max: n=$n err=$err"

echo "== test 16: flag / unflag — mandatory comment, idempotence, undo =="
# Expected values come from the Jira wire format (the multi-checkbox field 'Flagged' is
# written as [{"value":"Impediment"}] and cleared with []) and from the rules of the
# change request: the comment is mandatory unless --no-comment says otherwise, a flag that
# is already in the wanted state writes nothing, undo restores the field only.
# Contribution: new feature, no coverage gap closed.
FF=customfield_10021
cposts(){ count "POST /rest/api/2/issue/$1/comment"; }
puts(){ count "PUT /rest/api/2/issue/$1\$"; }
# Last PUT body's value for the Flagged field on issue $1, as compact JSON.
lastflagput(){
  python3 - "$BODYLOG" "$1" "$FF" <<'PY'
import json, sys
log, key, ff = sys.argv[1:4]
last = None
for line in open(log):
    r = json.loads(line)
    if r["method"] == "PUT" and r["path"].endswith("/issue/" + key) and ff in ((r["body"] or {}).get("fields") or {}):
        last = r["body"]["fields"][ff]
print(json.dumps(last, separators=(",", ":")))
PY
}
isflagged(){ run get "$1" --format json 2>/dev/null | python3 -c 'import json,sys; print(json.load(sys.stdin).get("flagged"))'; }
entries(){ run undo --list --issue "$1" 2>/dev/null | grep -c . || true; }

err="$(run flag JIRA-40 "reason" 2>&1 >/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q "Refusing to run 'flag'" <<<"$err" && [[ "$(puts JIRA-40)" == "0" ]]; } \
  && ok "flag without --write is refused (no PUT)" || no "flag gating rc=$rc"

[[ "$(isflagged JIRA-40)" == "False" ]] && ok "get reports flagged=false on an unflagged ticket" || no "get flagged: $(isflagged JIRA-40)"

err="$(run --write flag JIRA-40 2>&1 >/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q -- "--no-comment" <<<"$err" && [[ "$(puts JIRA-40)" == "0" ]] && [[ "$(cposts JIRA-40)" == "0" ]]; } \
  && ok "flag without a comment text is refused and names --no-comment (no PUT, no POST)" || no "mandatory comment rc=$rc err=$err"
err="$(run --write flag JIRA-40 "   " 2>&1 >/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && [[ "$(puts JIRA-40)" == "0" ]]; } \
  && ok "a whitespace-only comment counts as missing (no PUT)" || no "whitespace comment accepted rc=$rc"
err="$(run --write flag JIRA-40 "reason" --no-comment 2>&1 >/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && [[ "$(puts JIRA-40)" == "0" ]]; } \
  && ok "text together with --no-comment is an error (no PUT)" || no "text + --no-comment accepted rc=$rc"
err="$(run --write flag JIRA-40 --bogus "reason" 2>&1 >/dev/null </dev/null)"; rc=$?
[[ $rc -eq 1 ]] && ok "flag rejects an unknown flag" || no "unknown flag accepted rc=$rc"

REASON="Blocked on team X approval. Remove when JIRA-123 is done; re-check on 2026-12-15."
cid="$(run --write flag JIRA-40 "$REASON" 2>/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$cid" =~ ^[0-9]+$ ]]; } && ok "flag with a comment succeeds; stdout is only the comment id ($cid)" || no "flag rc=$rc cid='$cid'"
[[ "$(isflagged JIRA-40)" == "True" ]] && ok "get reports flagged=true after flag" || no "flag did not stick: $(isflagged JIRA-40)"
[[ "$(lastflagput JIRA-40)" == '[{"value":"Impediment"}]' ]] \
  && ok "flag PUTs [{value: Impediment}] to the field found by the exact name 'Flagged'" || no "flag PUT body: $(lastflagput JIRA-40)"
body="$(run comment-get JIRA-40 "$cid" --output - 2>/dev/null)"
{ [[ "$body" == "(flag) Flag added"* ]] && grep -qF -- "$REASON" <<<"$body"; } \
  && ok "comment starts with '(flag) Flag added' and carries the caller's text" || no "flag comment body: $body"

p0="$(puts JIRA-40)"; c0="$(cposts JIRA-40)"; e0="$(entries JIRA-40)"
run --write flag JIRA-40 "again" >/dev/null 2>&1 </dev/null; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$(puts JIRA-40)" == "$p0" ]] && [[ "$(cposts JIRA-40)" == "$c0" ]] && [[ "$(entries JIRA-40)" == "$e0" ]]; } \
  && ok "flag on an already flagged ticket is a no-op: no PUT, no comment, no journal entry" || no "second flag wrote something rc=$rc"

err="$(run --write unflag JIRA-40 2>&1 >/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && [[ "$(isflagged JIRA-40)" == "True" ]]; } \
  && ok "unflag without a comment is refused; the flag stays" || no "unflag mandatory comment rc=$rc"

ucid="$(run --write unflag JIRA-40 "Approval arrived, JIRA-123 done." 2>/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$(isflagged JIRA-40)" == "False" ]] && [[ "$(lastflagput JIRA-40)" == "[]" ]]; } \
  && ok "unflag clears the field with PUT []" || no "unflag rc=$rc flagged=$(isflagged JIRA-40) put=$(lastflagput JIRA-40)"
[[ "$(run comment-get JIRA-40 "$ucid" --output - 2>/dev/null)" == "(flagoff) Flag removed"* ]] \
  && ok "unflag comment starts with '(flagoff) Flag removed'" || no "unflag comment body wrong"

p0="$(puts JIRA-40)"; c0="$(cposts JIRA-40)"
run --write unflag JIRA-40 "again" >/dev/null 2>&1 </dev/null; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$(puts JIRA-40)" == "$p0" ]] && [[ "$(cposts JIRA-40)" == "$c0" ]]; } \
  && ok "unflag on an unflagged ticket is a no-op (no PUT, no comment)" || no "second unflag wrote something rc=$rc"

run undo --list --issue JIRA-40 2>/dev/null | grep -q "unflag" && run undo --list --issue JIRA-40 2>/dev/null | grep -q "flag" \
  && ok "undo --list shows flag and unflag entries" || no "journal lacks flag entries"
msg="$(run --write undo --issue JIRA-40 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$(isflagged JIRA-40)" == "True" ]] && grep -q "$ucid" <<<"$msg" && grep -q "comment-rm" <<<"$msg"; } \
  && ok "undo of unflag re-flags, keeps the comment and names it with the comment-rm hint" || no "undo unflag rc=$rc msg=$msg"
run --write undo --issue JIRA-40 >/dev/null 2>&1
[[ "$(isflagged JIRA-40)" == "False" ]] && ok "undo of flag clears the field again" || no "undo of flag: $(isflagged JIRA-40)"
run --write undo --issue JIRA-40 >/dev/null 2>&1; rc=$?
[[ $rc -eq 4 ]] && ok "journal is exhausted after both undos (exit 4)" || no "extra undo rc=$rc"
[[ "$(cposts JIRA-40)" == "$((c0))" ]] && ok "undo posted no comment" || no "undo posted a comment"

c0="$(cposts JIRA-40)"
out="$(run --write flag JIRA-40 --no-comment 2>/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 0 ]] && [[ -z "$out" ]] && [[ "$(isflagged JIRA-40)" == "True" ]] && [[ "$(cposts JIRA-40)" == "$c0" ]]; } \
  && ok "--no-comment flags without posting a comment" || no "--no-comment rc=$rc out='$out'"

printf 'Waiting for vendor; remove when the patch ships.\n' >"$TMP/flag-reason.txt"
run --write flag JIRA-41 --file "$TMP/flag-reason.txt" >/dev/null 2>&1 </dev/null; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$(isflagged JIRA-41)" == "True" ]]; } \
  && ok "an already flagged fixture ticket stays flagged; --file text is accepted (no-op)" || no "flag --file rc=$rc"
uc="$(printf 'Vendor patch shipped.' | run --write unflag JIRA-41 - 2>/dev/null)"; rc=$?
{ [[ $rc -eq 0 ]] && [[ "$(isflagged JIRA-41)" == "False" ]] && [[ "$(run comment-get JIRA-41 "$uc" --output - 2>/dev/null)" == *"Vendor patch shipped."* ]]; } \
  && ok "unflag reads the comment from stdin ('-')" || no "unflag stdin rc=$rc"
fc="$(run --write flag JIRA-41 --file "$TMP/flag-reason.txt" 2>/dev/null </dev/null)"
{ [[ "$(isflagged JIRA-41)" == "True" ]] && [[ "$(run comment-get JIRA-41 "$fc" --output - 2>/dev/null)" == *"remove when the patch ships."* ]]; } \
  && ok "flag reads the comment from --file" || no "flag --file did not post the file's text"

err="$(run --write flag JIRA-42 "reason" 2>&1 >/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 3 ]] && [[ "$(isflagged JIRA-42)" == "True" ]] && grep -qi "comment" <<<"$err" && grep -q "comment JIRA-42" <<<"$err"; } \
  && ok "a failed comment POST after a successful flag exits 3 and says how to add the comment" || no "comment failure rc=$rc err=$err"
run undo --list --issue JIRA-42 2>/dev/null | grep -q "flag" \
  && ok "the flag is journaled although the comment failed" || no "no journal entry for JIRA-42"

# JIRA-43's PUT 204s without storing the field: the read-back guard must say so.
err="$(run --write flag JIRA-43 "reason" 2>&1 >/dev/null </dev/null)"; rc=$?
{ [[ $rc -eq 3 ]] && grep -q "read-back disagrees" <<<"$err" && [[ "$(cposts JIRA-43)" == "0" ]]; } \
  && ok "flag detects a PUT that 204s without storing the field; no comment is posted" || no "flag read-back guard rc=$rc err=$err"

echo "== test: components (create --component, edit --component, components) =="
# Oracle for this block: Jira's REST API v2 takes `components` as a list of {"name": ...}, lists a
# project's components at GET /project/<KEY>/components as {id, name}, and answers 400 for a name
# the project does not have. The requirement (user request of 2026-12-04): create and edit must
# be able to set a component, because neither could before. The mock holds two components,
# Alpha and Beta Team; nothing here is read from the client's own output except where a case
# says so.
lastbody(){  # <METHOD> <path regex>: the components of the last matching request body, as JSON
  python3 -I - "$BODYLOG" "$1" "$2" <<'PY'
import json, re, sys
rows = [json.loads(l) for l in open(sys.argv[1]) if l.strip()]
hit = [r for r in rows if r["method"] == sys.argv[2] and re.search(sys.argv[3], r["path"])]
print(json.dumps(((hit[-1]["body"] or {}).get("fields") or {}).get("components")) if hit else "NO-REQUEST")
PY
}
out="$(run components PROJ 2>/dev/null)"; rc=$?
[[ $rc -eq 0 && "$out" == $'10001\tAlpha\n10002\tBeta Team' ]] \
  && ok "components lists the project's components (id, name)" || no "components rc=$rc out=$out"

ck="$(run --write create --summary C1 --component alpha --component 'beta team' 2>"$TMP/ec1")"; rc=$?
{ [[ $rc -eq 0 && "$ck" == PROJ-* ]] && [[ "$(lastbody POST '^/rest/api/2/issue$')" == '[{"name": "Alpha"}, {"name": "Beta Team"}]' ]]; } \
  && ok "create --component sends the project's exact names (matched without regard to case)" || no "create --component rc=$rc body=$(lastbody POST '^/rest/api/2/issue$') err=$(<"$TMP/ec1")"
err="$(run --write edit "$ck" --component Alpha --component 'Beta Team' 2>&1 >/dev/null)"
grep -q "already at the requested value for components" <<<"$err" \
  && ok "the created ticket really holds both components (a repeat edit is a no-op)" || no "components not stored on create: $err"

before="$(count 'POST /rest/api/2/issue$')"
err="$(run --write create --summary C2 --component Gamma 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q "Unknown component" <<<"$err" && grep -q "Available: Alpha, Beta Team" <<<"$err" \
  && [[ "$(count 'POST /rest/api/2/issue$')" == "$before" ]]; } \
  && ok "create with an unknown component is refused (exit 1), lists the valid ones, creates nothing" || no "unknown component rc=$rc err=$err"

run --write edit "$ck" --component Alpha >/dev/null 2>"$TMP/ec2"; rc=$?
{ [[ $rc -eq 0 && "$(lastbody PUT "/issue/$ck\$")" == '[{"name": "Alpha"}]' ]]; } \
  && ok "edit --component replaces the set" || no "edit --component rc=$rc body=$(lastbody PUT "/issue/$ck\$") err=$(<"$TMP/ec2")"

run --write edit "$ck" --no-component >/dev/null 2>"$TMP/ec3"; rc=$?
{ [[ $rc -eq 0 && "$(lastbody PUT "/issue/$ck\$")" == '[]' ]]; } \
  && ok "edit --no-component clears the set" || no "edit --no-component rc=$rc body=$(lastbody PUT "/issue/$ck\$")"

run --write undo --issue "$ck" >/dev/null 2>"$TMP/ec4"; rc=$?
err="$(run --write edit "$ck" --component Alpha 2>&1 >/dev/null)"
{ [[ $rc -eq 0 ]] && grep -q "already at the requested value for components" <<<"$err"; } \
  && ok "undo restores the components from before the edit" || no "undo components rc=$rc err=$err"

before="$(count "PUT /rest/api/2/issue/$ck\$")"
err="$(run --write edit "$ck" --component Gamma 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q "Unknown component" <<<"$err" && [[ "$(count "PUT /rest/api/2/issue/$ck\$")" == "$before" ]]; } \
  && ok "edit with an unknown component is refused (exit 1) and sends no PUT" || no "edit unknown rc=$rc err=$err"

err="$(run --write edit "$ck" --component Alpha --no-component 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q "mutually exclusive" <<<"$err"; } \
  && ok "--component with --no-component is refused" || no "component exclusion rc=$rc err=$err"

out2="$(run components 2>/dev/null)"
[[ "$out2" == "$out" ]] && ok "components without an argument uses JIRA_PROJECT_KEY" || no "components default project: $out2"

out="$(run --write create --summary components-lost --component Alpha 2>"$TMP/ec5")"; rc=$?
{ [[ $rc -eq 3 && "$out" == PROJ-* ]] && grep -q "components were not stored" "$TMP/ec5"; } \
  && ok "create detects components that Jira dropped: exit 3, and the key is still printed" || no "create read-back rc=$rc out=$out err=$(<"$TMP/ec5")"

err="$(run --write edit JIRA-64 --component Alpha 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 3 ]] && grep -q "read-back disagrees" <<<"$err" && grep -q "components" <<<"$err"; } \
  && ok "edit detects a components write that Jira 204s without storing" || no "components read-back rc=$rc err=$err"

echo "== test: default components for create (JIRA_DEFAULT_COMPONENTS | jira_default_components) =="
# Oracle for this block: the user's request of 2026-12-08. A project can have default
# components, stored in SOPS as JSON {"PROJ": ["Name", ...]}. create without --component sets
# them; --component replaces them; --no-component switches them off; a project without an
# entry has none. A broken or unusable default is an error and creates nothing, so it can
# never look like "no default". The mock's components (Alpha, Beta Team) stand in for real ones.
POSTS='POST /rest/api/2/issue$'
DEF='{"PROJ":["alpha"],"OTHER":["Beta Team"]}'

ck="$(JIRA_DEFAULT_COMPONENTS="$DEF" run --write create --summary D1 2>"$TMP/ed1")"; rc=$?
{ [[ $rc -eq 0 && "$ck" == PROJ-* ]] && [[ "$(lastbody POST '^/rest/api/2/issue$')" == '[{"name": "Alpha"}]' ]] \
  && grep -q "default from \$JIRA_DEFAULT_COMPONENTS" "$TMP/ed1"; } \
  && ok "create without --component sets the project's default (exact name) and says where it came from" || no "default rc=$rc body=$(lastbody POST '^/rest/api/2/issue$') err=$(<"$TMP/ed1")"

JIRA_DEFAULT_COMPONENTS="$DEF" run --write create --summary D2 --component 'Beta Team' >/dev/null 2>"$TMP/ed2"; rc=$?
{ [[ $rc -eq 0 && "$(lastbody POST '^/rest/api/2/issue$')" == '[{"name": "Beta Team"}]' ]]; } \
  && ok "--component replaces the default" || no "explicit over default rc=$rc body=$(lastbody POST '^/rest/api/2/issue$') err=$(<"$TMP/ed2")"

JIRA_DEFAULT_COMPONENTS="$DEF" run --write create --summary D3 --no-component >/dev/null 2>"$TMP/ed3"; rc=$?
{ [[ $rc -eq 0 && "$(lastbody POST '^/rest/api/2/issue$')" == 'null' ]]; } \
  && ok "create --no-component sends no components" || no "no-component rc=$rc body=$(lastbody POST '^/rest/api/2/issue$') err=$(<"$TMP/ed3")"

JIRA_DEFAULT_COMPONENTS="$DEF" run --write create --summary D4 --project OTHER >/dev/null 2>"$TMP/ed4"; rc=$?
{ [[ $rc -eq 0 && "$(lastbody POST '^/rest/api/2/issue$')" == '[{"name": "Beta Team"}]' ]]; } \
  && ok "the default follows --project, not JIRA_PROJECT_KEY" || no "default per project rc=$rc body=$(lastbody POST '^/rest/api/2/issue$') err=$(<"$TMP/ed4")"

JIRA_DEFAULT_COMPONENTS='{"ELSE":["Alpha"]}' run --write create --summary D5 >/dev/null 2>"$TMP/ed5"; rc=$?
{ [[ $rc -eq 0 && "$(lastbody POST '^/rest/api/2/issue$')" == 'null' ]]; } \
  && ok "a project without an entry gets no components" || no "no entry rc=$rc body=$(lastbody POST '^/rest/api/2/issue$') err=$(<"$TMP/ed5")"

mkdir -p "$TMP/sopsdef"; printf '%s\n' '{"PROJ":["Alpha","Beta Team"]}' >"$TMP/sopsdef/jira_default_components"
SOPS_SECRETS_DIR="$TMP/sopsdef" run --write create --summary D6 >/dev/null 2>"$TMP/ed6"; rc=$?
{ [[ $rc -eq 0 && "$(lastbody POST '^/rest/api/2/issue$')" == '[{"name": "Alpha"}, {"name": "Beta Team"}]' ]] \
  && grep -q "default from file $TMP/sopsdef/jira_default_components" "$TMP/ed6"; } \
  && ok "the default is read from the file jira_default_components" || no "file default rc=$rc body=$(lastbody POST '^/rest/api/2/issue$') err=$(<"$TMP/ed6")"

SOPS_SECRETS_DIR="$TMP/sopsdef" JIRA_DEFAULT_COMPONENTS='{"PROJ":["Alpha"]}' run --write create --summary D7 >/dev/null 2>&1
{ [[ "$(lastbody POST '^/rest/api/2/issue$')" == '[{"name": "Alpha"}]' ]]; } \
  && ok "the environment variable overrides the file" || no "env over file body=$(lastbody POST '^/rest/api/2/issue$')"

for bad in '{"PROJ":["Alpha"' '["Alpha"]' '{"PROJ":"Alpha"}' '{"PROJ":["Alpha",""]}'; do
  before="$(count "$POSTS")"
  err="$(JIRA_DEFAULT_COMPONENTS="$bad" run --write create --summary D8 2>&1 >/dev/null)"; rc=$?
  { [[ $rc -eq 2 && "$(count "$POSTS")" == "$before" ]] && grep -q 'JIRA_DEFAULT_COMPONENTS' <<<"$err" && ! grep -q 'Alpha' <<<"$err"; } \
    && ok "an unusable default ($bad) is refused with exit 2, names the source, leaks no value, creates nothing" || no "bad default '$bad' rc=$rc err=$err"
done

before="$(count "$POSTS")"
err="$(JIRA_DEFAULT_COMPONENTS='{"PROJ":["Gamma"]}' run --write create --summary D9 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 && "$(count "$POSTS")" == "$before" ]] && grep -q "Unknown component" <<<"$err" \
  && grep -q 'JIRA_DEFAULT_COMPONENTS' <<<"$err" && grep -q -- '--no-component' <<<"$err"; } \
  && ok "a default naming an unknown component is refused (exit 1), names the source and the way out, creates nothing" || no "unknown default rc=$rc err=$err"

err="$(run --write create --summary D10 --component Alpha --no-component 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q "mutually exclusive" <<<"$err"; } \
  && ok "create: --component with --no-component is refused" || no "create exclusion rc=$rc err=$err"

echo "== test: gateway route for a scoped token =="
# Oracle for this block: the token is scoped and works only at <gateway>/ex/jira/<cloudId>,
# never at the site (measured 2026-12-04: site /rest/api/2/myself 401, gateway 200; stated by
# the user the same day). One mock plays both: the SITE is 127.0.0.1 and the GATEWAY is
# localhost; with --require-gateway it answers 401 to every REST call outside
# /ex/jira/<tenant>/, and it serves /_edge/tenant_info on the site host only. Nothing below
# is read from the client's own output.
TENANT="11111111-2222-4333-8444-555555555555"   # test fixture, no real tenant
OTHER="99999999-8888-4777-8666-555555555555"    # another valid UUID: the wrong tenant
start_mock(){  # <name> <flags...>  -> sets <name>_PID, <name>_BASE; logs in $TMP/<name>.*
  local n="$1"; shift
  : >"$TMP/$n.req"; : >"$TMP/$n.body"; rm -f "$TMP/$n.port"
  python3 "$HERE/mock_server.py" "$TMP/$n.port" "$TMP/$n.req" "$TMP/$n.body" "$@" &
  eval "${n}_PID=$!"
  for _ in $(seq 1 50); do [[ -s "$TMP/$n.port" ]] && break; sleep 0.1; done
  eval "${n}_BASE=http://127.0.0.1:\$(cat \"$TMP/$n.port\" 2>/dev/null)"
}
start_mock GW --require-gateway
start_mock BAD --require-gateway --tenant-id=not-a-uuid
start_mock NOLOOK --require-gateway --no-tenant-info
GW_HOST="http://localhost:${GW_BASE##*:}"       # the gateway side of the same mock
gw(){ # the client against the gateway-only mock; each case passes its own GW_CACHE
  JIRA_URL="$GW_BASE" JIRA_API_ROUTE=gateway JIRA_GATEWAY_URL="$GW_HOST" \
    JIRA_CACHE_DIR="${GW_CACHE:?each gateway case needs its own cache dir}" "$CLIENT" "$@"
}
gcount(){ grep -c "$1" "$TMP/GW.req" 2>/dev/null || true; }
lookups(){ gcount '^GET /_edge/tenant_info'; }

GW_CACHE="$TMP/gc-a"
out="$(gw whoami 2>"$TMP/gw.err")"; rc=$?
{ [[ $rc -eq 0 ]] && grep -q "acc-self" <<<"$out"; } \
  && ok "whoami works against a gateway-only site (scoped token)" || no "gateway whoami rc=$rc err=$(<"$TMP/gw.err")"
{ [[ "$(gcount "^GET /ex/jira/$TENANT/rest/api/2/myself")" == "1" ]] && [[ "$(gcount '^GET /rest/api/2/')" == "0" ]]; } \
  && ok "the REST call goes to /ex/jira/<cloudId>/, never to the bare site path" || no "gateway path wrong: $(<"$TMP/GW.req")"
# (the Cloud ID lookup went to the site host: the gateway host answers 404 to tenant_info,
# so a client that asked the gateway would have failed above)

n1="$(lookups)"
gw whoami >/dev/null 2>&1; rc=$?
{ [[ $rc -eq 0 && "$n1" == "1" && "$(lookups)" == "1" ]] && [[ "$(gcount "^GET /ex/jira/$TENANT/rest/api/2/myself")" == "2" ]]; } \
  && ok "second run: Cloud ID from the cache (no new lookup) and the call still succeeds" || no "cache: rc=$rc lookups $n1 -> $(lookups)"

GW_CACHE="$TMP/gc-env"; n0="$(lookups)"
JIRA_CLOUD_ID="$TENANT" gw whoami >/dev/null 2>&1; rc=$?
{ [[ $rc -eq 0 && "$(lookups)" == "$n0" ]]; } \
  && ok "JIRA_CLOUD_ID skips the tenant_info lookup" || no "JIRA_CLOUD_ID rc=$rc lookups $n0 -> $(lookups)"

# Oracle: the token is scoped, so with NO route setting the client must already use the
# gateway. `env -u` removes the suite-wide JIRA_API_ROUTE=site.
env -u JIRA_API_ROUTE JIRA_URL="$GW_BASE" JIRA_GATEWAY_URL="$GW_HOST" JIRA_CACHE_DIR="$TMP/gc-default" \
  "$CLIENT" whoami >/dev/null 2>&1; rc=$?
[[ $rc -eq 0 ]] && ok "the default route is the gateway (no JIRA_API_ROUTE set)" || no "default route rc=$rc"

# Oracle: measured 2026-12-04, a real attachment's `content` URL is already a gateway URL
# (<gateway>/ex/jira/<cloudId>/rest/api/<n>/attachment/content/<id>) and answers 303 to a
# media host. The client must follow it.
GW_CACHE="$TMP/gc-att"
out="$(gw download JIRA-62 g.bin --output - 2>"$TMP/gw.err")"; rc=$?
{ [[ $rc -eq 0 && "$out" == "media-bytes" ]] \
  && [[ "$(gcount "^GET /ex/jira/$TENANT/rest/api/2/attachment/content/9003")" == "1" ]] \
  && [[ "$(gcount '^GET /media/9003')" == "1" ]]; } \
  && ok "an attachment download follows the gateway URL and its 303 to the media host" || no "gateway attachment rc=$rc err=$(<"$TMP/gw.err")"

# Oracle: the Cloud ID names a tenant (internal infrastructure, repository rule
# third-party-data), so nothing the client prints may contain it. Gateway URLs do contain
# it, so the listing and the error text show <cloudId> instead.
out="$(gw attachments JIRA-62 2>/dev/null)"; rc=$?
{ [[ $rc -eq 0 ]] && grep -q "<cloudId>/rest/api/2/attachment/content/9003" <<<"$out" && ! grep -q "$TENANT" <<<"$out"; } \
  && ok "the attachment listing masks the Cloud ID in the content URL" || no "attachments listing rc=$rc out=$out"
err="$(gw download JIRA-63 gone.bin --output - 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -ne 0 ]] && grep -q "<cloudId>" <<<"$err" && ! grep -q "$TENANT" <<<"$err"; } \
  && ok "an error about a gateway URL masks the Cloud ID" || no "error text rc=$rc err=$err"

# Oracle (a design safeguard, NOT measured: the real gateway returns gateway URLs, see
# above): an absolute URL that continues the site URL is sent through the gateway too.
out="$(gw download JIRA-60 note.txt --output - 2>"$TMP/gw.err")"; rc=$?
{ [[ $rc -eq 0 && "$out" == "attachment-bytes" ]] \
  && [[ "$(gcount "^GET /ex/jira/$TENANT/secure/attachment/9001/note.txt")" == "1" ]] \
  && [[ "$(gcount '^GET /secure/attachment')" == "0" ]]; } \
  && ok "a site-style attachment URL is rewritten onto the gateway (safeguard)" || no "attachment download rc=$rc err=$(<"$TMP/gw.err")"

# Oracle: an absolute URL counts as "on the site" only when it continues the site URL at a
# path boundary. With a site URL ending in /jira, /jira2/... is another path: it is sent as
# written (the gateway-only mock answers 401, so exit 3) and never rewritten to /ex/jira/<id>2/.
err="$(JIRA_URL="$GW_BASE/jira" JIRA_CLOUD_ID="$TENANT" JIRA_API_ROUTE=gateway JIRA_GATEWAY_URL="$GW_HOST" \
  JIRA_CACHE_DIR="$TMP/gc-look" "$CLIENT" download JIRA-61 x.txt --output - 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 3 ]] && [[ "$(gcount '^GET /jira2/secure/attachment/9002/x.txt')" == "1" ]] \
  && [[ "$(gcount "^GET /ex/jira/${TENANT}2")" == "0" ]]; } \
  && ok "a URL under a lookalike path of the site is not rewritten onto the gateway" || no "lookalike path rc=$rc err=$err req=$(<"$TMP/GW.req")"

# Oracle: an upload is a REST call like any other, so a scoped token needs it at the gateway.
printf 'abc' >"$TMP/up.txt"
GW_CACHE="$TMP/gc-up"
out="$(gw --write attach JIRA-60 "$TMP/up.txt" 2>"$TMP/gw.err")"; rc=$?
{ [[ $rc -eq 0 ]] && grep -q "9100" <<<"$out" \
  && [[ "$(gcount "^POST /ex/jira/$TENANT/rest/api/2/issue/JIRA-60/attachments")" == "1" ]] \
  && [[ "$(gcount '^POST /rest/api/2/issue/JIRA-60/attachments')" == "0" ]]; } \
  && ok "an attachment upload goes through the gateway" || no "gateway upload rc=$rc err=$(<"$TMP/gw.err")"

err="$(JIRA_URL="$GW_BASE" JIRA_API_ROUTE=site JIRA_CACHE_DIR="$TMP/gc-site" "$CLIENT" whoami 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 3 ]] && grep -q "route:        site" <<<"$err" && grep -q "only work through the gateway" <<<"$err"; } \
  && ok "route=site against a scoped-token site: exit 3, and the message names the route and the fix" || no "site route rc=$rc err=$err"

# Oracle: a valid UUID of the wrong tenant also ends in 401. The message must name where
# the Cloud ID came from (never the ID itself) and the classic-token switch.
err="$(GW_CACHE="$TMP/gc-wrong" JIRA_CLOUD_ID="$OTHER" gw whoami 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 3 ]] && grep -q 'cloud id:     \$JIRA_CLOUD_ID' <<<"$err" && grep -q "JIRA_API_ROUTE=site" <<<"$err" \
  && ! grep -q "$OTHER" <<<"$err"; } \
  && ok "401 at the gateway names the Cloud ID source and the classic-token switch, not the ID" || no "wrong tenant rc=$rc err=$err"

err="$(JIRA_URL="$BAD_BASE" JIRA_API_ROUTE=gateway JIRA_GATEWAY_URL="http://localhost:${BAD_BASE##*:}" JIRA_CACHE_DIR="$TMP/gc-bad" "$CLIENT" whoami 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 3 ]] && grep -q "not a UUID" <<<"$err" && ! grep -q "not-a-uuid" <<<"$err"; } \
  && ok "a malformed Cloud ID from the site is an API error (exit 3) and its value is not echoed" || no "bad tenant id rc=$rc err=$err"

err="$(GW_CACHE="$TMP/gc-envbad" JIRA_CLOUD_ID="not-a-uuid-env" gw whoami 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 2 ]] && grep -q "not a UUID" <<<"$err" && ! grep -q "not-a-uuid-env" <<<"$err"; } \
  && ok "a malformed JIRA_CLOUD_ID is refused (exit 2) and its value is not echoed" || no "bad JIRA_CLOUD_ID rc=$rc err=$err"

err="$(JIRA_URL="$NOLOOK_BASE" JIRA_API_ROUTE=gateway JIRA_GATEWAY_URL="http://localhost:${NOLOOK_BASE##*:}" JIRA_CACHE_DIR="$TMP/gc-nolook" "$CLIENT" whoami 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 3 ]] && grep -q "JIRA_CLOUD_ID" <<<"$err"; } \
  && ok "a failed Cloud ID lookup exits 3 and names JIRA_CLOUD_ID as the way out" || no "failed lookup rc=$rc err=$err"

# Oracle: the cache is a convenience, never a trust anchor: a damaged or tampered file
# falls back to a fresh lookup and is replaced by a valid one.
mkdir -p "$TMP/gc-corrupt"; printf '{not json' >"$TMP/gc-corrupt/cloud-ids.json"
GW_CACHE="$TMP/gc-corrupt"; n0="$(lookups)"
gw whoami >/dev/null 2>&1; rc=$?
{ [[ $rc -eq 0 && "$(lookups)" == "$((n0+1))" ]] && python3 -c 'import json,sys; json.load(open(sys.argv[1]))' "$TMP/gc-corrupt/cloud-ids.json"; } \
  && ok "a corrupt cache file is replaced by a fresh lookup" || no "corrupt cache rc=$rc lookups $n0 -> $(lookups)"

mkdir -p "$TMP/gc-tamper"; printf '{"%s": "x/../../y"}' "$GW_BASE" >"$TMP/gc-tamper/cloud-ids.json"
GW_CACHE="$TMP/gc-tamper"; n0="$(lookups)"
gw whoami >/dev/null 2>&1; rc=$?
{ [[ $rc -eq 0 && "$(lookups)" == "$((n0+1))" ]] && ! grep -q '/ex/jira/x/' "$TMP/GW.req"; } \
  && ok "a cache entry that is not a UUID is ignored (fresh lookup, never put into a URL)" || no "tampered cache rc=$rc lookups $n0 -> $(lookups)"

err="$(JIRA_API_ROUTE=bogus "$CLIENT" whoami 2>&1 >/dev/null)"; rc=$?
{ [[ $rc -eq 1 ]] && grep -q "JIRA_API_ROUTE" <<<"$err"; } \
  && ok "an unknown JIRA_API_ROUTE is refused (exit 1)" || no "bogus route rc=$rc err=$err"

echo
echo "== results: $pass passed, $fail failed =="
[[ $fail -eq 0 ]]
