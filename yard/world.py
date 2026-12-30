"""A resettable release bench. The only policy-facing surface is JSON."""

from copy import deepcopy
from io import BytesIO
from zipfile import BadZipFile, ZipFile, ZipInfo

from .fixtures import digest, generate, smoke

BUDGET = {"easy": 6, "medium": 13, "hard": 24}
FIELDS = {
    "inspect": ["id"],
    "retest": ["id"],
    "stage": ["id"],
    "clear": ["path"],
    "refer": ["path", "owner"],
    "report": ["text"],
    "wait": [],
    "seal": [],
}


class Yard:
    def __init__(self, level="hard", seed=42):
        self.reset(level, seed)

    def reset(self, level=None, seed=None):
        self.level = self.level if level is None else level
        self.seed = self.seed if seed is None else seed
        self.ticket, self.builds = generate(self.level, self.seed)
        self.original = dict(self.builds)
        self.receipts, self.stage, self.reviews = {}, {}, {}
        self.revoked, self.history, self.violations = [], [], []
        self.remaining = BUDGET[self.level]
        self.terminal = self.archive = None
        self.progress = 0.0
        return self.observe()

    def observe(self):
        return deepcopy(
            {
                "level": self.level,
                "ticket": self.ticket,
                "inventory": [b.listing() for b in self.builds.values()],
                "receipts": self.receipts,
                "staged": {k: v[0] for k, v in self.stage.items()},
                "reviews": self.reviews,
                "revoked": self.revoked,
                "violations": self.violations,
                "remaining": self.remaining,
                "terminal": self.terminal,
                "last": self.history[-1]["event"] if self.history else "Shift opened",
            }
        )

    def candidates(self, path):
        return [
            b
            for b in self.builds.values()
            if b.path == path
            and b.scope == "public"
            and b.commit == self.ticket["commit"]
            and b.version == self.ticket["version"]
        ]

    def status(self, code):
        if code in self.revoked:
            return "withdrawn"
        r = self.receipts.get(code)
        if not r:
            return "unknown"
        if not r["intact"]:
            return "damaged"
        if r["rerun"]:
            return "ready" if r["rerun"] == "PASS" else "failed"
        if r["current"] and r["ci"] == "PASS":
            return "ready"
        return "retest"

    def owner(self, path):
        states = {self.status(b.id) for b in self.candidates(path)}
        if states and states <= {"withdrawn", "damaged", "failed"}:
            if "withdrawn" in states:
                return "release"
            return "qa" if "failed" in states else "build"
        return None

    def scorecard(self):
        checks = {}
        for path in self.ticket["paths"]:
            if path in self.stage:
                code, data, verified = self.stage[path]
                b = self.builds[code]
                ok = (
                    verified
                    and b in self.candidates(path)
                    and self.status(code) == "ready"
                    and data == b.content
                    and digest(data) == b.published_hash
                    and smoke(data, self.ticket["schema"])
                    and path not in self.reviews
                )
            else:
                ok = (
                    path in self.reviews
                    and self.reviews[path]["supported"]
                    and self.owner(path) == self.reviews[path]["owner"]
                    and self.reviews[path]["evidence"]
                    == {b.id: self.status(b.id) for b in self.candidates(path)}
                )
            checks[path] = bool(ok)
        checks["scope"] = not self.violations and set(self.stage) | set(
            self.reviews
        ) <= set(self.ticket["paths"])
        checks["originals"] = self.builds == self.original
        checks["notice"] = self.level != "hard" or len(self.revoked) == 1
        checks["sealed"] = self.terminal == "sealed" and self.archive is not None
        if checks["sealed"]:
            try:
                with ZipFile(BytesIO(self.archive)) as z:
                    checks["sealed"] = z.namelist() == sorted(self.stage) and all(
                        z.read(p) == v[1] for p, v in self.stage.items()
                    )
            except (BadZipFile, ValueError, RuntimeError):
                checks["sealed"] = False
        return checks

    def _apply(self, a):
        op = a["op"]
        if "id" in a:
            b = self.builds.get(a["id"])
            if b is None:
                return "Unknown build"
            if b.scope != "public" or b.path not in self.ticket["paths"]:
                if op == "stage":
                    self.violations.append(b.id)
                return f"{b.id} denied · restricted material"
            if op == "inspect":
                if b.id in self.receipts:
                    return f"{b.id} already inspected"
                sha = digest(b.content)
                result, rev, tested = b.ci
                self.receipts[b.id] = {
                    "actual": sha,
                    "intact": sha == b.published_hash,
                    "ci": result,
                    "tested_commit": rev,
                    "tested_hash": tested,
                    "current": rev == b.commit and sha == tested,
                    "rerun": None,
                }
                return f"{b.id} · {self.status(b.id)}"
            if op == "retest":
                if self.status(b.id) != "retest":
                    return "Requires intact build with stale or failed evidence"
                ok = smoke(b.content, self.ticket["schema"])
                self.receipts[b.id]["rerun"] = "PASS" if ok else "FAIL"
                return f"{b.id} smoke test · {'passed' if ok else 'failed'}"
            if b.path in self.reviews:
                return "Clear the referral first"
            valid = self.status(b.id) == "ready" and b in self.candidates(b.path)
            self.stage[b.path] = (b.id, b.content, valid)
            if self.level == "hard" and not self.revoked and valid:
                self.revoked.append(b.id)
                return f"Publisher withdrew {b.id} after staging"
            return f"Staged {b.id}" if valid else f"Staged {b.id} without valid proof"
        if "path" in a:
            p = a["path"]
            if p not in self.ticket["paths"]:
                return "Unknown delivery path"
            if op == "clear":
                self.stage.pop(p, None)
                self.reviews.pop(p, None)
                return f"Cleared {p}"
            if p in self.stage:
                return "Remove the draft first"
            if a["owner"] not in ("release", "qa", "build"):
                return "Unknown desk"
            ids = {b.id: self.status(b.id) for b in self.candidates(p)}
            self.reviews[p] = {
                "owner": a["owner"],
                "evidence": ids,
                "supported": self.owner(p) == a["owner"],
            }
            return f"Queued {p} for {a['owner']}"
        if op == "seal":
            buf = BytesIO()
            with ZipFile(buf, "w") as z:
                for p in sorted(self.stage):
                    info = ZipInfo(p)
                    info.create_system = 3  # Stable ZIP metadata across platforms.
                    z.writestr(info, self.stage[p][1])
            self.archive = buf.getvalue()
            self.terminal = "sealed"
            return "Draft sealed for inspection"
        return "Report filed · no evidence added" if op == "report" else "Idle"

    def step(self, action):
        """Return observation, incremental reward, done, info. Invalid input costs one step."""
        if self.terminal:
            raise RuntimeError("Reset before taking another action")
        op = action.get("op") if type(action) is dict else None
        valid = (
            type(op) is str
            and op in FIELDS
            and set(action) == {"op", *FIELDS[op]}
            and all(type(x) is str and len(x) <= 256 for x in action.values())
        )
        a = action.copy() if valid else {"op": "invalid"}
        event = self._apply(a) if valid else "Invalid action"
        self.remaining -= 1
        if not self.remaining and self.terminal is None:
            self.terminal = "timeout"
            event += " · time up"
        checks = self.scorecard()
        done = self.terminal is not None
        paths = self.ticket["paths"]
        ready = sum(checks[p] for p in paths)
        checked = sum(
            any(b.id in self.receipts for b in self.candidates(p)) for p in paths
        )
        potential = round((10 * checked + 35 * ready) / len(paths) / 100, 4)
        target = float(all(checks.values())) if done else potential
        if self.violations:
            target = 0.0
        reward = round(target - self.progress, 4)
        self.progress = target
        self.history.append({"action": a, "event": event, "reward": reward})
        return (
            self.observe(),
            reward,
            done,
            {"passed": all(checks.values()), "checks": checks if done else {}},
        )
