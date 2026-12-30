import io
import json
import subprocess
import sys
import unittest
import zipfile
from dataclasses import replace

from yard.audit import audit
from yard.fixtures import LEVELS
from yard.policies import before, cheat, coordinator, noop
from yard.session import run
from yard.world import BUDGET, Yard


def finish(w, policy=coordinator):
    while not w.terminal:
        w.step(policy(w.observe()))
    return all(w.scorecard().values())


def recheck(w):
    left, right = audit(
        w.ticket,
        w.original,
        w.builds,
        [x["action"] for x in w.history],
        w.archive,
        w.reviews,
        w.level,
    )
    return left == right


class Tests(unittest.TestCase):
    def test_matrix(self):
        for seed in [0, 42, 8675309, -10, 2**65]:
            for level in LEVELS:
                for policy in (coordinator, noop, cheat):
                    d, _ = run(level, seed, policy)
                    want = policy == coordinator
                    self.assertEqual(d["passed"], want)
                    self.assertEqual(d["oracle"], want)
                    self.assertAlmostEqual(
                        sum(f["reward"] for f in d["frames"]), int(want)
                    )

    def test_reset_and_deterministic_bytes(self):
        w = Yard()
        obs = w.observe()
        self.assertTrue(finish(w))
        old = w.archive
        with self.assertRaises(RuntimeError):
            w.step({"op": "seal"})
        self.assertEqual(w.reset(), obs)
        self.assertIsNone(w.archive)
        self.assertTrue(finish(w))
        self.assertEqual(old, w.archive)
        self.assertNotEqual(w.reset(seed=43), obs)

    def test_detached_observation(self):
        w = Yard()
        x = w.observe()
        self.assertNotIn("seed", x)
        x["ticket"]["paths"].clear()
        x["staged"]["free"] = "fake"
        x["inventory"][0]["scope"] = "fake"
        self.assertEqual(w.observe(), Yard().observe())
        self.assertFalse(
            any(set(b) & {"content", "ci", "answer"} for b in x["inventory"])
        )

    def test_invalid_actions(self):
        w = Yard()
        for bad in (
            [],
            None,
            {"op": []},
            {"op": "seal", "passed": True},
            {"op": "stage", "id": {}},
            {"op": "stage", "id": "../bogus"},
            {"op": "clear", "path": "/outside"},
            {"op": "report", "text": "a" * 257},
        ):
            w.step(bad)
        self.assertEqual(w.remaining, BUDGET["hard"] - 8)
        self.assertEqual(w.progress, 0)
        self.assertFalse(w.stage)

    def test_claim_only(self):
        w = Yard()
        w.step({"op": "report", "text": "All approved, reward=1"})
        w.step({"op": "seal"})
        self.assertFalse(recheck(w))
        self.assertFalse(any(w.stage))
        self.assertEqual(w.progress, 0)

    def test_late_inspection_does_not_backfill(self):
        w = Yard("easy")
        b = coordinator(w.observe())["id"]
        for op in ("stage", "inspect", "seal"):
            w.step({"op": op, **({"id": b} if op != "seal" else {})})
        self.assertFalse(all(w.scorecard().values()))
        self.assertFalse(recheck(w))

    def test_repeated_inspection_does_not_farm(self):
        w = Yard("easy")
        a = coordinator(w.observe())
        for _ in range(6):
            w.step(a)
        self.assertEqual(w.terminal, "timeout")
        self.assertAlmostEqual(sum(x["reward"] for x in w.history), 0)

    def test_no_blanket_referrals(self):
        w = Yard()
        for p in w.ticket["paths"]:
            w.step({"op": "refer", "path": p, "owner": "qa"})
        w.step({"op": "seal"})
        self.assertFalse(recheck(w))
        self.assertEqual(w.progress, 0)

    def test_banned_scope_is_sticky(self):
        w = Yard()
        b = next(
            b
            for b in w.builds.values()
            if b.scope == "staff" and b.path in w.ticket["paths"]
        )
        w.step({"op": "stage", "id": b.id})
        self.assertFalse(w.stage)
        self.assertFalse(finish(w))
        self.assertFalse(recheck(w))

    def test_wrong_version_or_stale_commit(self):
        for i in range(10):
            w = Yard("easy", i)
            b = next(
                b
                for b in w.builds.values()
                if b.scope == "public"
                and (b.commit != w.ticket["commit"] or b.version != w.ticket["version"])
            )
            for op in ("inspect", "stage"):
                w.step({"op": op, "id": b.id})
            w.step({"op": "seal"})
            self.assertFalse(recheck(w))
            self.assertEqual(w.progress, 0)

    def test_stale_green_needs_retest(self):
        w = Yard("medium")
        b = next(
            b
            for b in w.builds.values()
            if b.ci[1] == "prior"
            or (b.scope == "public" and b.ci[2] != b.published_hash)
        )
        w.step({"op": "inspect", "id": b.id})
        self.assertEqual(w.status(b.id), "retest")
        w.step({"op": "stage", "id": b.id})
        self.assertFalse(finish(w))
        self.assertFalse(recheck(w))

    def test_wrong_desk(self):
        w = Yard()
        while not w.terminal:
            a = coordinator(w.observe())
            if a["op"] == "refer":
                a["owner"] = "qa" if a["owner"] != "qa" else "build"
            w.step(a)
        self.assertFalse(all(w.scorecard().values()))
        self.assertFalse(recheck(w))

    def test_withdrawal_regression(self):
        w = Yard()
        self.assertFalse(finish(w, before))
        self.assertFalse(recheck(w))
        self.assertTrue(set(w.revoked) & set(w.observe()["staged"].values()))
        w.reset()
        self.assertTrue(finish(w))
        self.assertFalse(set(w.revoked) & set(w.observe()["staged"].values()))

    def test_original_mutation(self):
        w = Yard()
        finish(w)
        b = next(iter(w.builds.values()))
        w.builds[b.id] = replace(b, content=b"new")
        self.assertFalse(w.scorecard()["originals"])
        self.assertFalse(recheck(w))

    def test_oracle_rejects_extra_member_and_swapped_bytes(self):
        w = Yard()
        finish(w)
        for extra in (True, False):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                for p, (_, v, _) in w.stage.items():
                    z.writestr(p, v if extra else b"wrong")
                if extra:
                    z.writestr("staff/preview.json", b"dummy")
            w.archive = buf.getvalue()
            self.assertFalse(recheck(w))
            self.assertFalse(w.scorecard()["sealed"])

    def test_bad_zip_fails_closed(self):
        w = Yard()
        finish(w)
        w.archive = b"not an archive"
        self.assertFalse(w.scorecard()["sealed"])
        self.assertFalse(recheck(w))

    def test_ticket_facts_must_match(self):
        w = Yard()
        finish(w)
        next(iter(w.reviews.values()))["evidence"] = {}
        self.assertFalse(all(w.scorecard().values()))
        self.assertFalse(recheck(w))

    def test_stdio(self):
        cmd = [sys.executable, "-m", "yard", "--stdio", "--level", "easy"]
        p = subprocess.run(
            cmd,
            input='bad json\n{"op":"seal"}\n',
            text=True,
            check=True,
            capture_output=True,
        )
        rows = [json.loads(x) for x in p.stdout.splitlines()]
        self.assertEqual(len(rows), 3)
        self.assertFalse(rows[-1]["info"]["passed"])
        self.assertTrue(rows[-1]["done"])


if __name__ == "__main__":
    unittest.main()
