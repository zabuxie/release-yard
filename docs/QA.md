# Evidence and quality checks

Recorded 30 December 2026 UTC on Linux x86-64. Python 3.12.14, agent-learning-kit 0.3.8, fi-instrumentation-otel 1.5.2, OpenTelemetry SDK 1.42.1. All project data are synthetic. The SDK ran locally without platform credentials, remote evaluators, hosted dashboards or payment.

## What the two SDK scores measure

1. `yard/alk.py` saves one manifest per job and calls `fi.alk.simulate.run_manifest_file`. The SDK loads the Python target `yard.bridge:shift`. One simulated producer request invokes one whole multi-action shift. Each action actually runs in `Yard.step`. The bridge records the returned event and reward using ALK tool call/result pairs. Agent observation contains neither the manifest nor the expected result.
2. The adapter supplies final environment state from the trusted scorecard. For `n` paths, gates 0 through `n−1` correspond to the ticket order. The last four are scope, unchanged originals, withdrawal handled by the scenario, and a valid sealed archive. Every gate must be true. The ALK agent report weights `state_goal_accuracy` at 4 and `tool_selection_accuracy` at 1. Inspect, stage and seal are required. Threshold is 1.0. Unrelated generic text and modality metrics have zero weight or are inapplicable. Raw reports retain their findings, including language-similarity warnings for machine-readable JSON.
3. `yard/audit.py` independently folds the action log over the original fixtures, rechecks hashes and CI binding, walks the map with cycle detection, determines where referrals are justified and opens the ZIP. It constructs observed and expected records for file digests, queue contents and integrity properties. It never calls the world scorecard or the reference agent. Both graders share the same generated inputs and rules. A successful outcome can have several valid action orders.
4. `fi.alk.evals.evaluate("equals", ...)` compares the observed record read back from the ALK transcript with the audit target. Both use sorted compact JSON, case-sensitive. Zero means the handoff was different. The policy cannot put its own text into that field. The independent audit and this SDK metric use the same projections, so their agreement checks transport and comparison. The independent logic is between the world and audit.
5. A Python audit hook in the batch rejects socket connect and name resolution events. Both runs recorded zero such attempts. This is scoped evidence about these processes. `FITracer` and Future AGI's `SimpleSpanProcessor` send spans to an in-memory OpenTelemetry exporter. Each shift has a parent, one span per tool and an evaluator. No cloud trace link exists. The screenshots show the project's own viewer of that output. Bonus eligibility remains the organizer's decision.

## Reproduction record

| Check | Result | Saved evidence |
|---|---|---|
| SDK readiness | Doctor passed, zero missing modules. Dependencies consistent. | [doctor](../evidence/doctor.log), [pip check](../evidence/deps.log) |
| Clean environment | Installed the Linux lock in a second venv, tested an extracted archive and ran seeds 42 and 51191. All 19 shift outcomes and 214 spans checked. Includes 6 accepted ZIPs. | [runtime](../evidence/clean-runtime.json), [log](../evidence/clean-install.log), [scores](../evidence/clean/scores.json) |
| Standard library tests | 18 passed, covering scope, tamper, wrong desk, stale evidence, malformed inputs, repeat actions, reset and protocol | [tests](../evidence/tests.log) |
| Local ALK, run twice | 28 jobs per batch, same summary logs. 9 accepted each time. The three policies ran on 3 levels × 3 seeds, plus one regression. | [first](../evidence/alk.log), [repeat](../evidence/second-run.log) |
| SDK CLI | Hard seed 42, coordinator, passed at 1.0 | [agent-learn run output](../evidence/agent-learn-run.json) |
| Recomputed from sources | 28 episodes, 313 spans, 9 exported ZIPs matched. Trace IDs, clocks and latency are run-specific. | [first check](../evidence/replay.log), [repeat check](../evidence/second-check.log) |
| Browser | 28 selections, 9 downloaded ZIP hashes matched. Buttons, playback and 4 viewport sizes checked in headless Chromium on loopback. | [browser](../evidence/browser.log), [optional test](../tools/browser_check.py) |
| Film capture | A new ten-case SDK run on seed 42 produced 114 spans. The clip uses real command output and interactive replay. The CLI view displays process output in a local browser. English captions are burned in. No audio track. | [run](../evidence/demo-run.log), [film data](../evidence/film/scores.json), [media probe](../evidence/video.json) |

The standalone HTML was tested over a loopback server. The managed Chromium profile blocked direct `file://` navigation. Open it locally where allowed or use the README loopback command. The browser test is optional and runs in a separate environment with Playwright and Chromium installed.

## The failure that changed the policy

[The first checkpoint](../evidence/first-run.txt) accepted the first verified draft into staging and never reopened the decision. On hard seed 42, inspection established B658 was valid, then the publisher withdrew it at step 2. The old policy left it in the draft. Inspection failed the Ridge gate. The controlled re-run of this policy scored **0.8857** on the report and **0** on equals. The same failure is visible in [its trace](../evidence/alk/hard-42-before/trace.json).

The correction checks withdrawals at each decision, clears the affected draft, skips that ID and looks for another candidate. B858 had stale green evidence. A real rerun passed before stage. Both Harbor alternatives failed the map test and went to QA. [The corrected shift](../evidence/alk/hard-42-good/episode.json) shipped two packs, queued one path, preserved originals and scored **1.0000** and **1**.

![Local viewer of actual run scores, seed 42](../evidence/evals.png)

## Additional experiments outside the ALK counts

**Stress sample.** `python -m yard.stress --count 256 --master 2705477992` reproduces [the logged sample](../evidence/stress.log). Three levels each received 256 seeds sampled after implementation, with five trials per ticket. The coordinator passed 768/768. Idle, fake report, dropping a required inspection and sealing early each passed 0/768. All 3,840 trials agreed with the independent audit. The missing-proof variant removes an inspection from the accepted action sequence, retaining the stage and seal actions. This exposes cases where file bytes alone would be misleading. Omit `--master` to draw a new seed. The published samples are now public fixtures, not secret organizer tests.

**Learning.** `python -m yard.learn` runs a UCB1-style bandit over two complete scheduling policies. One stages the first verified option. The other inspects all candidates first and prioritizes the path with the most verified alternatives. The training utility for a pass is packs delivered minus actions divided by 50. Failure gives −1. This auxiliary objective never changes acceptance. Training uses hard seeds 10000–10127, then freezes the choice. On hard seeds 20000–20127, survey shipped 195 packs with 15.49 actions on average. First-ready shipped 169 with 14.69. Both passed all 128. [Learning log](../evidence/learning.log). This small synthetic experiment supports a scheduling trade-off under the modeled withdrawal rule. It does not establish production performance.

## Inspect the evidence

`evidence/alk/<level>-<seed>-<agent>/` contains the input manifest, SDK run, local equals result, OTel spans, episode and, on acceptance, the ZIP and queue. Absolute paths in the SDK's generated replay advice describe the original machine. Use the relative paths in the README on a new checkout. The score browser reads the recorded steps and downloads the accepted ZIP bytes. Rebuild it with `python -m yard.review`. The bundled verifier checks internal consistency by re-execution. It cannot authenticate an archive supplied by an adversary who also controls the source.

The simple agent is intentionally inspectable. A release script could solve this narrowly defined workflow. The environment lets a team test how other policies respond to changing evidence and partial failure before giving them release permissions. There is no claim that this task requires a language model, that every possible shortcut is blocked, or that an organizer has evaluated it.
