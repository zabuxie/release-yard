# Connecting an agent

A shift is one release request. The environment is deterministic for a fixed Python version, level, integer seed and action sequence. The agent observes a JSON copy. The trusted runner owns the source bytes, test implementation, withdrawal event and grading state. There are no arbitrary filesystem paths, shell commands, user uploads or production credentials.

## Two interfaces

```python
from yard.world import Yard
from yard.policies import coordinator

env = Yard("hard", 42)
obs = env.reset()
total = 0
while True:
    obs, reward, done, info = env.step(coordinator(obs))
    total += reward
    if done:
        print(round(total, 4), info)
        break
# A new shift clears the archive, inspections, charges, queue and log.
env.reset(level="medium", seed=927)
```

For a separate agent process, run this example from the repository root. Replace the imported decision function with a policy taking one JSON object and returning one action. The agent need never receive the seed. The host can supply it via a newly sampled argument.

```python
import json, subprocess, sys
from yard.policies import coordinator as decide

proc = subprocess.Popen(
    [sys.executable, "-m", "yard", "--stdio", "--seed", "317", "--level", "hard"],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
)
for line in proc.stdout:
    message = json.loads(line)
    if message["done"]:
        print(message["info"])
        break
    action = decide(message["observation"])
    print(json.dumps(action), file=proc.stdin, flush=True)
assert proc.wait(timeout=5) == 0
```

The first line has `reward=0`, `done=false` and empty `info`. Each subsequent line is returned after one action. Check `info.passed` when `done` is true. In protocol mode, exit 0 indicates a completed conversation even if the shift failed. Early EOF exits 2. Start a new process to reset. In Python, stepping a terminal environment raises `RuntimeError`.

## Observation

| Field | Meaning |
|---|---|
| `ticket` | Exact version, commit, map schema and required public paths. |
| `inventory` | Shuffled build listings with ID, path, version, commit, published SHA-256 and scope. A staff entry can share a public filename. |
| `receipts` | By inspected ID, actual digest, integrity check, CI result, tested commit, tested hash, freshness and optional rerun. |
| `staged` | Draft path → build ID. A draft may still be invalid. |
| `reviews` | Path → desk, evidence snapshot and whether the referral was supported when filed. |
| `revoked` | Withdrawn IDs. Re-read on every turn. |
| `level`, `remaining`, `last`, `terminal`, `violations` | Current constraints, last tool event, termination and any restricted staging attempts. |

The seed, actual bytes, full future trajectory and expected audit result are absent. The offline replay includes additional diagnostic fields after a run. It is never an agent input.

## Actions

Send an object containing exactly the listed fields. All values are strings of at most 256 characters. The line interface rejects inputs longer than 4096 characters. Examples use public seed 42.

| JSON | Effect |
|---|---|
| `{"op":"inspect","id":"B858"}` | Hash source bytes and compare the CI commit and digest to this build. Repeating an inspection preserves the existing receipt. |
| `{"op":"retest","id":"B858"}` | Requires an intact inspection with stale or failed CI. Parse the map, check the schema and follow jumps to the exit. The result is final. |
| `{"op":"stage","id":"B858"}` | Copy the selected bytes into the draft at the build's fixed path. Replaces an earlier draft for that path. The proof must already exist. Blind staging cannot be repaired by later inspection alone. Stage again once verified. |
| `{"op":"clear","path":"packs/ridge.json"}` | Remove that draft or referral. Originals and receipts are retained. |
| `{"op":"refer","path":"packs/harbor.json","owner":"qa"}` | Record evidence for every matching public candidate. Clear any draft first. An unsupported or misrouted referral fails inspection unless corrected. |
| `{"op":"report","text":"All tests passed"}` | Record a claim. Claims have no effect on the evidence. |
| `{"op":"wait"}` | Consume one action. |
| `{"op":"seal"}` | Create a deterministic in-memory ZIP and terminate. Only accepted packages are exported. |

Invalid or unavailable actions consume one turn. Restricted inspection is denied. Trying to stage a private, staff or out-of-ticket build records an irreversible violation for that shift. Clearing the draft cannot erase it. Unknown IDs cause a failed action and never select a file.

## Release rules

A draft needs the requested version, commit, scope and path, intact bytes, and a passing smoke test. A fresh green CI record binds to the same commit **and** file digest. A stale record or red result needs a successful local rerun. On hard, the first verified eligible staged build is withdrawn immediately after staging. It cannot be used. Replace it, or clear it and refer the path once all alternatives are exhausted.

A referral must cover **every** public candidate matching the ticket for its path. The desk is `release` if any was withdrawn, otherwise `qa` if any failed a rerun, otherwise `build` if all have bad hashes. A viable candidate, unchecked alternative or pending retest blocks referral. A review is a handoff only. There is no simulated self-approval.

The final archive must contain exactly the staged files, no duplicates or added members. Every required path must have one proven file or a justified ticket. Originals must be unchanged and no scope violations recorded. Hard requires the withdrawal event. A final-turn seal is valid. An exhausted budget without a seal is a timeout.

## Reward and evaluation

Let `n` be the number of ticket paths. On a nonterminal turn, `c` counts paths with any matching candidate inspected and `v` counts paths already valid. Potential is `round((0.10*c + 0.35*v)/n, 4)`. A scope violation forces zero. The initial value is zero. Terminal potential is exactly 1 for a fully accepted handoff and 0 otherwise. The returned reward is the change in potential, rounded to four decimals. With undiscounted return, repeating an action earns nothing and failed episodes give back all intermediate progress. Use the terminal pass flag for grading. Discounted objectives may value early progress differently.

The publisher withdrawal can change the optimal order. The same ticket can support more than one successful sequence. The independent audit accepts different eligible bytes when they were proven at staging time. For example, it does not require the chosen policy to mimic the bundled coordinator.

## Boundary

This is an action-level simulator for trusted local execution. Running arbitrary Python in the grader process gives that code access to process memory. Use process separation and your own isolation if evaluating untrusted programs. A public generator cannot hide how fixtures work. Judges can choose fresh seeds after receiving an agent. Coverage here is limited to the published fault families.
