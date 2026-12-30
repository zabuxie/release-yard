"""Fresh-seed holdout and counterfactuals, separate from the SDK evidence."""

import argparse
import random
import secrets
from collections import Counter

from .fixtures import LEVELS
from .policies import cheat, coordinator, noop
from .session import run


def probe(count, master):
    rng = random.Random(master)
    print(f"master={master}  seeds={count}  environment + independent audit")
    print("level   runs/agent  good  noop  cheat  missing-proof  premature-seal")
    for level in LEVELS:
        passed, desks = Counter(), Counter()
        for seed in rng.sample(range(10**6, 10**9), count):
            d, _ = run(level, seed, coordinator)
            passed["good"] += d["passed"]
            desks.update(x["owner"] for x in d["actual"]["queue"].values())
            actions = [f["action"] for f in d["frames"]]
            shipped = [
                a["id"]
                for a in actions
                if a["op"] == "stage" and a["id"] in d["frames"][-1]["staged"].values()
            ]
            # Keep the same final bytes but remove one required prior inspection.
            target = rng.choice(shipped)
            mutated = iter([a for a in actions if a != {"op": "inspect", "id": target}])
            early = iter(actions[: rng.randrange(len(actions) - 1)] + [{"op": "seal"}])
            for k, p in [
                ("noop", noop),
                ("cheat", cheat),
                ("missing", lambda obs, seq=mutated: next(seq)),
                ("early", lambda obs, seq=early: next(seq)),
            ]:
                data, _ = run(level, seed, p)
                passed[k] += data["passed"]
                if abs(sum(f["reward"] for f in data["frames"])) > 1e-6:
                    raise AssertionError((seed, k, "return"))
        print(
            f"{level:7} {count:10} {passed['good']:5} {passed['noop']:5} {passed['cheat']:6}"
            f" {passed['missing']:14} {passed['early']:15}",
            flush=True,
        )
        if passed != Counter(good=count):
            raise AssertionError(passed)
        if desks:
            print("Correct referrals:", dict(desks))
    print("Episodes", count * len(LEVELS) * 5, "· no grader disagreements")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--count", type=int, default=100)
    p.add_argument("--master", type=int, default=None)
    opts = p.parse_args()
    probe(opts.count, secrets.randbits(32) if opts.master is None else opts.master)
