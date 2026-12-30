"""CLI and line-delimited JSON interface for external agents."""

import argparse
import json
import sys
from pathlib import Path

from .fixtures import LEVELS
from .policies import POLICIES
from .session import run
from .world import Yard


def protocol(w):
    def emit(**fields):
        print(json.dumps(fields, separators=(",", ":")), flush=True)

    emit(observation=w.observe(), reward=0.0, done=False, info={})
    for line in sys.stdin:
        try:
            a = json.loads(line) if len(line) <= 4096 else None
        except (ValueError, RecursionError):
            a = None
        obs, reward, done, info = w.step(a)
        emit(observation=obs, reward=reward, done=done, info=info)
        if done:
            return 0
    return 2


def main():
    p = argparse.ArgumentParser(description="Release Yard · local shift")
    p.add_argument("--level", choices=LEVELS, default="hard")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--agent", choices=POLICIES, default="good")
    p.add_argument("--stdio", action="store_true", help="one JSON action per line")
    p.add_argument(
        "--out", type=Path, help="new folder for replay and accepted package"
    )
    args = p.parse_args()
    if args.stdio:
        return protocol(Yard(args.level, args.seed))
    d, archive = run(args.level, args.seed, POLICIES[args.agent])
    print(f"RELEASE YARD    {args.level} / {args.seed} / {args.agent}")
    print(
        "Target",
        d["initial"]["ticket"]["version"],
        "at",
        d["initial"]["ticket"]["commit"],
    )
    for i, f in enumerate(d["frames"], 1):
        print(f"{i:02} {f['action']['op']:8} {f['reward']:+.4f}   {f['event']}")
    print(
        "PASS" if d["passed"] else "FAIL", "· oracle", d["oracle"], "·", d["terminal"]
    )
    print("ZIP", *d["actual"]["files"], "| Review", *d["actual"]["queue"])
    if args.out:
        args.out.mkdir(parents=True, exist_ok=False)
        (args.out / "episode.json").write_text(json.dumps(d, indent=2), encoding="utf8")
        if d["passed"]:
            (args.out / "release.zip").write_bytes(archive)
            (args.out / "queue.json").write_text(
                json.dumps(d["actual"]["queue"], indent=2)
            )
    return 0 if d["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
