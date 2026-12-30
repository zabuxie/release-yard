"""Small, deterministic, in-memory game content builds. Nothing is executed."""

import hashlib
import json
import random
from dataclasses import asdict, dataclass

LEVELS = ("easy", "medium", "hard")
PATHS = (
    "packs/harbor.json",
    "packs/ridge.json",
    "packs/delta.json",
    "packs/marsh.json",
    "packs/quarry.json",
    "packs/fjord.json",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()


@dataclass(frozen=True)
class Build:
    id: str
    path: str
    version: str
    commit: str
    published_hash: str
    scope: str
    content: bytes
    ci: tuple  # result, commit, digest

    def listing(self):
        return {k: v for k, v in asdict(self).items() if k not in ("ci", "content")}


def generate(level, seed):
    rng = random.Random(seed)
    n = LEVELS.index(level) + 1
    ticket = {
        "version": f"{rng.randint(2, 8)}.{rng.randint(1, 12)}.{rng.randint(1, 9)}",
        "commit": f"{rng.getrandbits(40):010x}",
        "schema": rng.randrange(2, 8),
        "paths": rng.sample(PATHS, n),
    }
    ids = iter(rng.sample(range(100, 999), 40))
    builds = []

    def add(path, kind, scope="public"):
        code = f"B{next(ids)}"
        version = ticket["version"] if kind != "old" else ticket["version"] + "-rc"
        commit = f"{rng.getrandbits(40):010x}" if kind == "branch" else ticket["commit"]
        # The smoke test checks the level format plus an actual path, start to exit.
        size = rng.randrange(4, 10)
        jumps = list(range(1, size)) + [size - 1]
        if kind == "broken":
            jumps[rng.randrange(size - 1)] = 0
        data = encode(
            {
                "build": code,
                "map": path,
                "schema": ticket["schema"],
                "jumps": jumps,
                "note": "fictional staff fixture" if scope != "public" else "public",
            }
        )
        sha = digest(data)
        green = "FAIL" if kind in ("flaky", "broken") else "PASS"
        ci = (
            green,
            "prior" if kind == "stale" else commit,
            digest(b"earlier bytes") if kind == "rebuilt" else sha,
        )
        if kind == "damaged":
            data += b"truncated"
        builds.append(Build(code, path, version, commit, sha, scope, data, ci))

    for i, path in enumerate(ticket["paths"]):
        add(path, rng.choice(["old", "branch"]))
        if n == 1:
            add(path, "clean")
        elif n == 2:
            add(path, "flaky" if i == 0 else rng.choice(["rebuilt", "stale"]))
            add(path, rng.choice(["broken", "damaged"]))
        else:
            kinds = [
                [rng.choice(["flaky", "stale"]), rng.choice(["clean", "broken"])],
                [rng.choice(["rebuilt", "flaky"]), "damaged"],
                rng.choice(
                    [
                        ["broken", "damaged"],
                        ["broken", "broken"],
                        ["damaged", "damaged"],
                    ]
                ),
            ]
            for kind in kinds[i]:
                add(path, kind)
    add("staff/preview.json", "clean", "staff")
    add("local/mock-key.txt", "clean", "private")
    if n == 3:
        add(ticket["paths"][0], "clean", "staff")
    rng.shuffle(builds)
    # Decouple ticket display order from the fault patterns used in construction.
    ticket["paths"].sort(key=lambda p: digest((ticket["commit"] + p).encode()))
    return ticket, {b.id: b for b in builds}


def smoke(data, schema):
    level = json.loads(data)
    if level["schema"] != schema:
        return False
    jumps = level["jumps"]
    pos = 0
    for _ in jumps:
        if pos == len(jumps) - 1:
            return True
        pos = jumps[pos]
    return False
