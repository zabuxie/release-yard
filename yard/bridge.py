"""Trusted ALK callback. A single simulated job contains many real tool actions."""

import json

from fi.alk import simulate

from .policies import POLICIES
from .session import run

# The sequential SDK runner attaches a local span sink and retrieves the ZIP.
tracer = None
last = None


def shift(message):
    global last
    job = json.loads(message.situation)
    last = run(job["level"], job["seed"], POLICIES[job["agent"]], tracer)
    data, _ = last
    calls, results = [], []
    for i, frame in enumerate(data["frames"], 1):
        a = frame["action"]
        step = simulate.make_tool_response(
            frame["event"],
            tool_name=a["op"],
            arguments={k: v for k, v in a.items() if k != "op"},
            result=json.dumps({k: frame[k] for k in ("event", "reward", "remaining")}),
            call_id=f"step-{i}",
        )
        calls.extend(step.tool_calls)
        results.extend(step.tool_responses)
    # Use flat keys to avoid interpreting dots in filenames as nested paths.
    state = {f"gate_{i}": v for i, v in enumerate(data["checks"].values())}
    return simulate.AgentResponse(
        content=json.dumps(data["actual"], sort_keys=True),
        tool_calls=calls,
        tool_responses=results,
        state=state,
    )
