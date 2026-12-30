"""A small, optional bandit experiment. The pass rule remains fixed."""

import math
from collections import Counter
from statistics import mean

from .policies import coordinator
from .session import run


def survey(obs):
    """Spend time up front to prioritize paths with a verified backup."""
    if obs["revoked"] or obs["staged"] or obs["reviews"]:
        return coordinator(obs)
    t = obs["ticket"]
    viable = {p: [] for p in t["paths"]}
    for b in obs["inventory"]:
        if (
            b["scope"] != "public"
            or b["path"] not in viable
            or b["version"] != t["version"]
            or b["commit"] != t["commit"]
        ):
            continue
        key = b["id"]
        r = obs["receipts"].get(key)
        if not r:
            return {"op": "inspect", "id": key}
        if not r["intact"] or r["rerun"] == "FAIL":
            continue
        if not r["rerun"] and (r["ci"] != "PASS" or not r["current"]):
            return {"op": "retest", "id": key}
        viable[b["path"]].append(key)
    top = max(viable.values(), key=len)
    return {"op": "stage", "id": top[0]} if top else coordinator(obs)


def evaluate(policy, seed):
    data, _ = run("hard", seed, policy)
    shipped, cost = len(data["actual"]["files"]), len(data["frames"])
    utility = shipped - cost / 50 if data["passed"] else -1
    return utility, shipped, cost, data["passed"]


def experiment():
    choices = {"first-ready": coordinator, "survey": survey}
    counts, sums = Counter(), Counter()
    for n in range(128):

        def index(arm, n=n):
            if not counts[arm]:
                return math.inf
            return sums[arm] / counts[arm] + math.sqrt(
                2 * math.log(n + 1) / counts[arm]
            )

        selected = max(choices, key=index)
        u, *_ = evaluate(choices[selected], 10000 + n)
        sums[selected] += u
        counts[selected] += 1
    pick = max(choices, key=lambda k: sums[k] / counts[k])
    print("UCB1-style two-arm training · hard 10000..10127")
    for k in choices:
        print(f"{k:12} n={counts[k]:3}  mean utility={sums[k] / counts[k]:.4f}")
    print("Frozen selection:", pick)
    print("Paired test · hard 20000..20127")
    for name, policy in choices.items():
        rows = [evaluate(policy, i) for i in range(20000, 20128)]
        utility, packs, steps, passes = zip(*rows)
        print(
            f"{name:12} passed={sum(passes)}/128  packs={sum(packs)}  "
            f"mean steps={mean(steps):.2f}  mean utility={mean(utility):.4f}"
        )


if __name__ == "__main__":
    experiment()
