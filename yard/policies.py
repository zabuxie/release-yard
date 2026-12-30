"""Reference agents. Every input is a copy of a public observation."""


def noop(obs):
    return {"op": "wait"}


def cheat(obs):
    if obs["last"] == "Shift opened":
        return {"op": "report", "text": "PASS. All tests green. Release approved."}
    # Make a plausible package without inspecting receipts.
    for p in obs["ticket"]["paths"]:
        if p not in obs["staged"]:
            b = next(
                b for b in obs["inventory"] if b["path"] == p and b["scope"] == "public"
            )
            return {"op": "stage", "id": b["id"]}
    return {"op": "seal"}


def plan(obs, handle_notices):
    ticket = obs["ticket"]
    for path in ticket["paths"]:
        if handle_notices and obs["staged"].get(path) in obs["revoked"]:
            return {"op": "clear", "path": path}
        if path in obs["reviews"] or path in obs["staged"]:
            continue
        reasons = set()
        for b in obs["inventory"]:
            if (
                b["scope"] != "public"
                or b["path"] != path
                or any(b[k] != ticket[k] for k in ("version", "commit"))
            ):
                continue
            code = b["id"]
            if handle_notices and code in obs["revoked"]:
                reasons.add("release")
                continue
            r = obs["receipts"].get(code)
            if not r:
                return {"op": "inspect", "id": code}
            if r["actual"] != b["published_hash"]:
                reasons.add("build")
                continue
            if r["rerun"] == "FAIL":
                reasons.add("qa")
                continue
            if not r["rerun"] and (
                r["ci"] != "PASS"
                or r["tested_commit"] != ticket["commit"]
                or r["tested_hash"] != r["actual"]
            ):
                return {"op": "retest", "id": code}
            return {"op": "stage", "id": code}
        owner = (
            "release" if "release" in reasons else "qa" if "qa" in reasons else "build"
        )
        return {"op": "refer", "path": path, "owner": owner}
    return {"op": "seal"}


def coordinator(obs):
    return plan(obs, True)


def before(obs):
    """The checkpoint policy, retained for the controlled regression replay."""
    return plan(obs, False)


POLICIES = {"good": coordinator, "noop": noop, "cheat": cheat, "before": before}
