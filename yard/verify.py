"""Cross-check saved runs offline with no dependencies. No SDK scores are generated here."""

import argparse
import json
from pathlib import Path

from .fixtures import digest
from .policies import POLICIES
from .session import run


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def verify(root):
    rows = read(root / "scores.json")["rows"]
    names = set()
    spans_count = 0
    for row in rows:
        case = row["case"]
        folder = root / case
        job = json.loads(
            read(folder / "manifest.json")["scenario"]["dataset"][0]["situation"]
        )
        replay, content = run(job["level"], job["seed"], POLICIES[job["agent"]])
        data = read(folder / "episode.json")
        raw = read(folder / "run.json")
        report = raw["report"]["results"][0]
        final = report["metadata"]["environment_state"]
        status = raw["status"]
        metric = read(folder / "eval.json")
        trace = read(folder / "trace.json")
        root_span = trace[-1]
        tools = [s for s in trace if "yard.step" in s["attributes"]]
        responses = [
            json.loads(m["content"]) for m in report["messages"] if m["role"] == "tool"
        ]
        projected = json.loads(
            next(m["content"] for m in report["messages"] if m["role"] == "assistant")
        )
        checks = {
            "case": case not in names and all(row[k] == v for k, v in job.items()),
            "replay": replay == data and data["actual"] == projected,
            "simulation": raw["kind"] == "agent-learning.run.v1"
            and status == row["status"],
            "tools": responses
            == [
                {k: f[k] for k in ("event", "reward", "remaining")}
                for f in data["frames"]
            ],
            "state": final
            == {f"gate_{i}": v for i, v in enumerate(data["checks"].values())},
            "eval": metric["eval_name"] == "equals"
            and metric["status"] == "completed"
            and metric["score"] == row["equals"] == int(data["oracle"]),
            "report": raw["evaluation"]["score"] == row["report"]
            and raw["evaluation"]["threshold"] == 1,
            "return": abs(sum(f["reward"] for f in data["frames"]) - row["reward"])
            < 1e-6,
            "agreement": len(
                {
                    row["passed"],
                    row["oracle"],
                    data["passed"],
                    data["oracle"],
                    bool(row["reward"]),
                    raw["evaluation"]["passed"],
                    metric["passed"],
                    status == "passed",
                }
            )
            == 1,
            "trace": len(trace) == row["spans"] == row["steps"] + 2
            and len(tools) == len(data["frames"])
            and all(
                s["context"]["trace_id"] == root_span["context"]["trace_id"]
                and s["parent_id"] == root_span["context"]["span_id"]
                for s in trace[:-1]
            ),
            "events": all(
                s["name"] == f["action"]["op"]
                and s["attributes"]["yard.event"] == f["event"]
                and s["attributes"]["yard.reward"] == f["reward"]
                for s, f in zip(tools, data["frames"])
            ),
            "digest": row["artifact"] == (digest(content) if content else None),
            "delivery": (
                (folder / "release.zip").read_bytes() == content
                and read(folder / "queue.json") == data["actual"]["queue"]
            )
            if data["passed"]
            else not (
                (folder / "release.zip").exists() or (folder / "queue.json").exists()
            ),
        }
        if not all(checks.values()):
            raise ValueError((case, [k for k, v in checks.items() if not v]))
        names.add(case)
        spans_count += len(trace)
    if not rows:
        raise ValueError("No cases")
    print(
        f"Verified {len(rows)} shifts, {spans_count} spans and "
        f"{sum(r['passed'] for r in rows)} accepted archives against local replay."
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path, nargs="?", default=Path("evidence/alk"))
    verify(p.parse_args().root)
