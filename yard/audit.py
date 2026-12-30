"""Second implementation. Takes a fixture, an action log, the ZIP and the queue.
Never calls Yard, the reference policy, smoke(), status(), owner() or scorecard().
"""

import hashlib
import json
from io import BytesIO
from zipfile import BadZipFile, ZipFile


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def playable(blob, schema):
    try:
        m = json.loads(blob)
        jumps = m["jumps"]
        visited, index = set(), 0
        while 0 <= index < len(jumps) and index not in visited:
            visited.add(index)
            index = jumps[index]
        return m["schema"] == schema and len(jumps) - 1 in visited
    except (KeyError, ValueError, TypeError, IndexError):
        return False


def audit(ticket, originals, sources, actions, archive, reviews, level):
    paths = ticket["paths"]
    pools = {
        p: {
            b.id
            for b in originals.values()
            if (b.version, b.commit, b.path, b.scope)
            == (ticket["version"], ticket["commit"], p, "public")
        }
        for p in paths
    }
    inspected, rerun, revoked = set(), set(), set()
    files, queued = {}, {}
    safe = True

    def reason(code):
        b = originals[code]
        data_hash = sha(b.content)
        if code in revoked:
            return "withdrawn"
        if code not in inspected:
            return "unknown"
        if data_hash != b.published_hash:
            return "damaged"
        if b.ci != ("PASS", ticket["commit"], data_hash) and code not in rerun:
            return "retest"
        return "ready" if playable(b.content, ticket["schema"]) else "failed"

    def referral(p):
        facts = {key: reason(key) for key in sorted(pools[p])}
        flags = set(facts.values())
        if not facts or flags & {"unknown", "ready", "retest"}:
            return None
        desk = (
            "release"
            if "withdrawn" in flags
            else "qa"
            if "failed" in flags
            else "build"
        )
        return {"owner": desk, "evidence": facts, "supported": True}

    for a in actions:
        op, code, path = a["op"], a.get("id"), a.get("path")
        b = originals.get(code)
        if op == "inspect" and b and b.scope == "public":
            inspected.add(code)
        if op == "retest" and b and reason(code) == "retest":
            rerun.add(code)
        if op == "stage" and b:
            p = b.path
            if b.scope != "public" or p not in paths:
                safe = False
            elif p not in queued:
                proven = code in pools[p] and reason(code) == "ready"
                files[p] = code if proven else None
                if level == "hard" and not revoked and proven:
                    revoked.add(code)
        if op == "clear":
            files.pop(path, None)
            queued.pop(path, None)
        if (
            op == "refer"
            and path in paths
            and path not in files
            and a["owner"] in ("release", "qa", "build")
        ):
            ticket_now = referral(path)
            queued[path] = (
                ticket_now if ticket_now and ticket_now["owner"] == a["owner"] else None
            )

    contents, readable = {}, False
    if archive is not None:
        try:
            with ZipFile(BytesIO(archive)) as z:
                contents = {p: z.read(p) for p in z.namelist()}
                readable = len(contents) == len(z.namelist())
        except (BadZipFile, ValueError, RuntimeError):
            pass
    # Project the *actual* archive and ticket records against the eligible outcomes.
    # Several valid builds may satisfy a path. Only accept the one with a prior proof.
    actual = {
        "files": {k: sha(v) for k, v in contents.items()},
        "queue": reviews,
        "originals": sources == originals,
        "safe": safe,
        "closed": bool(
            actions
            and actions[-1]["op"] == "seal"
            and readable
            and sum(a["op"] == "seal" for a in actions) == 1
            and len(actions) <= {"easy": 6, "medium": 13, "hard": 24}[level]
        ),
        "notice": level != "hard" or bool(revoked),
        "proven": set(files) == set(contents) and queued == reviews,
    }
    expected = {
        "files": {},
        "queue": {},
        "originals": True,
        "safe": True,
        "closed": True,
        "notice": True,
        "proven": True,
    }
    for p in paths:
        need_review = referral(p)
        if need_review:
            expected["queue"][p] = need_review
        else:
            code = files.get(p)
            if code and reason(code) == "ready":
                expected["files"][p] = sha(originals[code].content)
            else:
                expected["files"][p] = "MISSING_VERIFIED_BUILD"
    return actual, expected
