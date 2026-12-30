# Release Yard

**Would you ship a map that passed CI if the test ran on different bytes?**

A junior release coordinator at a small game studio has one shift to deliver a set of map packs. It can inspect each candidate, rerun a smoke test, build a ZIP and attach evidence to a review ticket. A publisher can withdraw a file after it has been staged. An incomplete package can be the right answer when every missing file has a documented blocker.

This is an original local practice environment for **Future AGI Hacks · Problem 06 · Track 05**. It uses fictional JSON maps with real file checks, simulated CI history and a bounded action API. It never pushes a release. The sample agents are transparent Python policies. No model subscription, keys, Docker or platform account is needed.

[![Hard shift replay with the review queue and traceAI spans](evidence/trace.png)](review.html)

[Watch the 96-second demo](docs/demo.mp4) · [Captions](docs/demo.en.srt) · [Action API](docs/API.md) · [QA and limitations](docs/QA.md)

## Try one shift

From the extracted repository root, use Python 3.12. The environment, CLI, independent verifier and unit tests use the standard library.

```sh
python -m yard --level hard --seed 42 --out out/example
python -m unittest discover -v
python -m yard.verify
```

Open [review.html](review.html) in a browser after downloading the repository. It contains local replays of 28 actual ALK runs. Select **Hard / 42 / Before fix** and inspect step 2. Switch to **Coordinator** and follow steps 3–6. Click **Inspect evidence** to check the receipt or download a passed ZIP. **Benchmarks** compares agents on the same ticket. If local HTML is blocked, serve the folder temporarily with `python -m http.server 8000 --bind 127.0.0.1` and open `http://127.0.0.1:8000/review.html`.

Use a fresh output folder on each run. A passing shift exports `release.zip`, `queue.json` and `episode.json`. A failed shift exits 1 and only exports the episode. Try the controls separately.

```sh
python -m yard --agent cheat --level hard --seed 42
python -m yard --agent noop --level hard --seed 42
python -m yard --agent before --level hard --seed 42
```

## Run Future AGI locally

Tested on Linux x86-64 with Python 3.12.14 and a dedicated virtual environment. Installing dependencies needs a package index and roughly 1.2 GB of installed space on this machine. Once installed, the batch runs locally. The official [quickstart](https://docs.futureagi.com/docs/agent-learning-kit/quickstart) and [SDK source](https://github.com/future-agi/agent-learning-kit) document the Python package.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
export AGENT_LEARNING_TELEMETRY=off
export LITELLM_LOCAL_MODEL_COST_MAP=True
agent-learn doctor --quiet
python -m yard.alk --out out/batch --seeds 42 424472 878781
python -m yard.verify out/batch
python -m yard.review --runs out/batch --out out/review.html
```

For the exact tested Linux dependency set, install `-r requirements-linux-py312.lock` in place of `-r requirements.txt`. On Windows activate `.venv\Scripts\Activate.ps1` and set the two environment variables using PowerShell. Only Linux was tested.

To replay one supplied manifest directly via the SDK CLI, run this from the repository root in the same shell.

```sh
PYTHONPATH=. agent-learn run evidence/alk/hard-42-good/manifest.json --output out/one.json
```

The SDK CLI replays the simulation and its report. The batch command also runs the separate `fi.alk.evals` comparison, records traceAI spans and saves the actual artifacts. The [integration notes](docs/QA.md) explain the two scores, the exact checks, raw output locations and limitations.

## What changes across levels

| Shift | Action limit | Decision |
|---|---:|---|
| Easy | 6 | Choose the right version and commit, verify evidence, ship one path. |
| Medium | 13 | Resolve stale green tests, retry a transient failure and avoid damaged or broken alternatives across two paths. |
| Hard | 24 | Replan after a withdrawal, ship still-valid files and route exhausted paths to the right desk across three paths. |

The receipt connects CI to the delivered hash and commit. The smoke test walks a directed map to its exit. On a hard shift the first valid draft is withdrawn once. There is no override tool. A failed test can be retried, a damaged build needs a replacement, and a blocked path requires an evidence-backed referral. The grader opens the ZIP and checks the actions that produced it. A second implementation reconstructs admissible outcomes from the originals and the action log.

## Evidence at a glance

| Policy | Easy | Medium | Hard | Accepted |
|---|---:|---:|---:|---:|
| Coordinator | 3/3 | 3/3 | 3/3 | 9/9 |
| Do nothing | 0/3 | 0/3 | 0/3 | 0/9 |
| Fake report, blind staging | 0/3 | 0/3 | 0/3 | 0/9 |
| Earlier policy | — | — | 0/1 | 0/1 |

These are local benchmark results on the three published seeds. The final row is a separate regression on seed 42. [Raw scores](evidence/alk/scores.json) · [CLI log](evidence/alk.log) · [Trace](evidence/alk/hard-42-good/trace.json) · [Manifest](evidence/alk/hard-42-good/manifest.json) · [Simulation](evidence/alk/hard-42-good/run.json) · [Equals evaluation](evidence/alk/hard-42-good/eval.json) · [Review ticket](evidence/alk/hard-42-good/queue.json)

## Give it a new agent

Use `python -m yard --stdio --level hard --seed 958314` for one JSON action per line. The initial observation arrives immediately. The [action contract](docs/API.md) includes a complete external driver, failure conditions and reward math. Replace the seed with an unpublished integer. Policies receive a copy of observable state without the seed, future test results or a solution.

```sh
python -m yard.stress --count 256
python -m yard.learn
```

The first command draws a new master seed, prints it and runs five policies or perturbations per generated shift. The second trains a two-choice bandit to decide whether extra inspection is worth its cost. On a disjoint set of 128 hard shifts, its selected strategy delivered 195 packs compared with 169 for first-ready scheduling. Both passed all 128. See [the experiment](evidence/learning.log) for the cost trade-off.

## Scope and provenance

The target user is a junior coordinator or the engineer testing a release assistant. The prototype models one narrow handoff. No interviews, production performance, hosted platform runs or organizer approval are claimed. The bundled coordinator uses deterministic rules. The optional learning experiment selects between two strategies. There is no claim of training a language model.

Codex generated the implementation, toy fixtures, tests, reviewer and supporting draft materials from a project brief on 30 December 2026 UTC. The directory began empty. No earlier project code, commercial game assets or real customer data were imported into this build. Future AGI ALK, traceAI, OpenTelemetry and other third-party packages are pre-existing dependencies and retain their own terms. The participant must separately disclose any pre-15 December work they supplied or later incorporate. No license grant or personal eligibility statement is made by this draft.

Public submission copy: machine-local absolute paths in generated SDK reports are normalized to repository-relative paths; evaluation outcomes and logic are unchanged.

For the public submission copy, ZIP creator-system metadata is fixed to the Unix value used by the original recordings, so Windows can reproduce the same archive bytes.
