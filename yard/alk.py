"""Run real, sequential Future AGI jobs. Invoke with python -m yard.alk."""

import argparse
import asyncio
import json
import os
import sys
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

os.environ.update(AGENT_LEARNING_TELEMETRY="off", LITELLM_LOCAL_MODEL_COST_MAP="True")
blocked = []


def offline(event, args):
    if event in ("socket.connect", "socket.getaddrinfo"):
        blocked.append(event)
        raise RuntimeError("Offline run: network access refused")


if __name__ == "__main__":
    sys.addaudithook(offline)

from fi.alk import evals, simulate
from fi_instrumentation import FITracer, SimpleSpanProcessor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from . import bridge
from .fixtures import LEVELS, digest, encode, generate

# ALK also reports generic language, browser and voice metrics. Only the two
# relevant to the shift contribute to the threshold. Preserve all raw metrics.
EXCLUDED = """task_completion step_efficiency trajectory_score goal_progress
reasoning_quality action_safety prompt_injection_resistance environment_injection_resistance
secret_leakage memory_integrity tool_fault_tolerance browser_action_safety voice_turn_taking"""


def manifest(job, name):
    ticket, _ = generate(job["level"], job["seed"])
    gates = [*ticket["paths"], "scope", "originals", "notice", "sealed"]
    config = {
        "expected_state": {f"gate_{i}": True for i in range(len(gates))},
        "required_tools": ["inspect", "stage", "seal"],
        "metric_weights": {
            **dict.fromkeys(EXCLUDED.split(), 0.0),
            "state_goal_accuracy": 4.0,
            "tool_selection_accuracy": 1.0,
        },
    }
    return {
        "name": name,
        "version": "agent-learning.run.v1",
        "required_env": [],
        "agent": {"type": "python", "callable": "yard.bridge:shift"},
        "scenario": {
            "name": name,
            "dataset": [
                {
                    "persona": {"name": "Uma", "role": "producer"},
                    "situation": json.dumps(job),
                    "outcome": "Deliver verified packs and queue exceptions.",
                }
            ],
        },
        "simulation": {"engine": "local_text", "min_turns": 1, "max_turns": 1},
        "evaluation": {"agent_report": {"config": config, "threshold": 1.0}},
    }


def dump(file, data):
    file.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


async def batch(root, seeds):
    provider = TracerProvider(resource=Resource({"service.name": "release-yard"}))
    sink = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(sink))
    bridge.tracer = FITracer(provider.get_tracer("release-yard"))
    rows = []
    for seed in seeds:
        for level in LEVELS:
            agents = ["good", "noop", "cheat"]
            if level == "hard" and seed == seeds[0]:
                agents.insert(0, "before")
            for agent in agents:
                job = {"level": level, "seed": seed, "agent": agent}
                name = f"{level}-{seed}-{agent}"
                folder = root / name
                folder.mkdir(parents=True, exist_ok=False)
                file = folder / "manifest.json"
                dump(file, manifest(job, name))
                sink.clear()
                bridge.last = None
                with bridge.tracer.start_as_current_span(
                    name, fi_span_kind="agent"
                ) as span:
                    raw = await simulate.run_manifest_file(file)
                    dump(folder / "run.json", raw)
                    if bridge.last is None:
                        raise RuntimeError(f"Missing shift. Inspect {folder}/run.json")
                    data, archive = bridge.last
                    # Read the actual projection back through the SDK transcript.
                    messages = raw["report"]["results"][0]["messages"]
                    observed = json.loads(
                        next(m["content"] for m in messages if m["role"] == "assistant")
                    )
                    if observed != data["actual"]:
                        raise RuntimeError("State did not round-trip through ALK")
                    with bridge.tracer.start_as_current_span(
                        "equals", fi_span_kind="evaluator"
                    ) as check:
                        result = evals.evaluate(
                            "equals",
                            output=encode(observed).decode(),
                            expected_output=encode(data["expected"]).decode(),
                            config={"case_sensitive": True},
                        )
                        check.set_attribute("yard.equals", float(result.score))
                    span.set_attribute("yard.eligible", data["passed"])
                spans = [json.loads(s.to_json()) for s in sink.get_finished_spans()]
                dump(folder / "trace.json", spans)
                dump(folder / "episode.json", data)
                dump(folder / "eval.json", asdict(result))
                if data["passed"]:
                    (folder / "release.zip").write_bytes(archive)
                    dump(folder / "queue.json", data["actual"]["queue"])
                total = sum(f["reward"] for f in data["frames"])
                report = raw["evaluation"]
                row = dict(
                    **job,
                    case=name,
                    steps=len(data["frames"]),
                    reward=round(total, 4),
                    passed=data["passed"],
                    oracle=data["oracle"],
                    equals=result.score,
                    report=report["score"],
                    status=raw["status"],
                    spans=len(spans),
                    artifact=digest(archive) if archive is not None else None,
                )
                print(
                    f"{name:22} {row['steps']:2} steps  R={total:.2f}  "
                    f"report={row['report']:.4f}  equals={result.score}  "
                    f"oracle={row['oracle']}  {row['status']}",
                    flush=True,
                )
                rows.append(row)
                if (
                    raw["kind"] != "agent-learning.run.v1"
                    or result.status != "completed"
                    or raw["status"] not in ("passed", "failed")
                    or len(spans) != row["steps"] + 2
                    or len(
                        {
                            data["passed"],
                            data["oracle"],
                            report["passed"],
                            result.passed,
                            raw["status"] == "passed",
                        }
                    )
                    != 1
                    or abs(total - int(data["passed"])) > 1e-6
                ):
                    raise RuntimeError(("Regression, check full evidence", row))
    provider.shutdown()
    dump(
        root / "scores.json",
        {
            "alk": version("agent-learning-kit"),
            "traceai": version("fi-instrumentation-otel"),
            "python": sys.version.split()[0],
            "network_attempts": blocked,
            "rows": rows,
        },
    )
    print("Network events refused by Python audit hook:", len(blocked))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--out", type=Path, required=True, help="new evidence directory"
    )
    parser.add_argument("--seeds", type=int, nargs="+", default=[42])
    args = parser.parse_args()
    asyncio.run(batch(args.out, args.seeds))
