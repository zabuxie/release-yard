"""Build a standalone, offline replay from the runs in an ALK evidence folder."""

import argparse
import base64
import json
from pathlib import Path


def load(path):
    return json.loads(path.read_text(encoding="utf8"))


def render(root, output):
    dataset = load(root / "scores.json")
    for r in dataset["rows"]:
        folder = root / r["case"]
        r["episode"] = load(folder / "episode.json")
        trace = load(folder / "trace.json")
        r["trace"] = trace[-1]["context"]["trace_id"]
        r["tools"] = [s["attributes"] for s in trace if "yard.step" in s["attributes"]]
        r["eval"] = load(folder / "eval.json")
        summary = load(folder / "run.json")["summary"]
        if (
            r["equals"] != r["eval"]["score"]
            or r["report"] != summary["evaluation_score"]
        ):
            raise ValueError(f"Inconsistent score in {folder}")
        r["metrics"] = summary["metric_averages"]
        if r["passed"]:
            r["zip"] = base64.b64encode((folder / "release.zip").read_bytes()).decode()
    source = Path(__file__).with_name("console.html").read_text(encoding="utf8")
    packed = json.dumps(dataset, separators=(",", ":")).replace("<", "\\u003c")
    output.write_text(source.replace("/*EVIDENCE*/null", packed), encoding="utf8")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--runs", type=Path, default=Path("evidence/alk"))
    p.add_argument("--out", type=Path, default=Path("review.html"))
    args = p.parse_args()
    render(args.runs, args.out)
