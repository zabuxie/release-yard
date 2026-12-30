"""Run any JSON policy and capture inputs for an independent audit."""

from contextlib import nullcontext
from copy import deepcopy

from .audit import audit
from .world import Yard


def run(level, seed, policy, tracer=None):
    w = Yard(level, seed)
    obs = initial = w.observe()
    frames = []
    while not w.terminal:
        a = policy(deepcopy(obs))
        tag = a.get("op", "invalid") if isinstance(a, dict) else "invalid"
        ctx = (
            tracer.start_as_current_span(str(tag), fi_span_kind="tool")
            if tracer
            else nullcontext()
        )
        with ctx as span:
            obs, delta, _done, info = w.step(a)
            frame = dict(
                **w.history[-1],
                remaining=w.remaining,
                progress=w.progress,
                staged=obs["staged"],
                reviews=obs["reviews"],
                revoked=obs["revoked"],
            )
            code = frame["action"].get("id")
            if code in obs["receipts"]:
                frame["receipt"] = obs["receipts"][code]
            frames.append(frame)
            if span:
                span.set_attribute("yard.step", len(frames))
                span.set_attribute("yard.event", obs["last"])
                span.set_attribute("yard.reward", delta)
    actual, expected = audit(
        w.ticket,
        w.original,
        w.builds,
        [x["action"] for x in w.history],
        w.archive,
        w.reviews,
        w.level,
    )
    data = {
        "initial": initial,
        "frames": frames,
        "terminal": w.terminal,
        "checks": info["checks"],
        "passed": info["passed"],
        "actual": actual,
        "expected": expected,
        "oracle": actual == expected,
    }
    if info["passed"] != data["oracle"]:
        raise AssertionError(("grader disagreement", data))
    return data, w.archive
