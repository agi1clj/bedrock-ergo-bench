# Corrections

This benchmark was wrong before any model was. The faults below were found in its own runner, graders and task texts. Each one made a model look worse than it is. None made a model look better.

How they were found: the benchmark was written with an AI coding agent. Two review passes were done by a separate AI reviewer that read the code and the raw data without the author's conclusions. They were not external human audits. One pre-flight check of 40 runs and the author's own reading of failed runs found the rest.

The first published result set is kept in `results/v1-superseded/` and `results/v2-superseded/`. Do not use its numbers.

| # | Fault | Models affected | Found by | Fix |
|---|---|---|---|---|
| 1 | The Helm acceptance probe raced the cluster network under parallel load and read the log of a failed first attempt. | Ergo, Sonnet, GPT-6.2 Sol (3 runs) | Author, first run | The probe retries, and the grader reads the logs of every probe pod. |
| 2 | The runner sent reasoning blocks back to the model empty. Ergo and GPT-6.2 Sol return encrypted reasoning; the runner kept only readable reasoning. | Ergo (188 blocks), GPT-6.2 Sol (44 blocks) | Review 1 | Reasoning goes back unchanged, encrypted or readable. |
| 3 | The 8,192-token output cap cut 21 Ergo responses before any tool call. No other model hit the cap. | Ergo | Review 1 | The common cap is 32,768 tokens. Output-limit stops are counted per run. |
| 4 | The headline "Ergo costs 20% more per task than Sonnet" rested on one outlier run. By median cost per run the two were equal. | Ergo | Review 1 | A headline must hold for the total and for the median. Intervals are reported. |
| 5 | A reply without a tool call ended the run. | Nova 2 Lite mostly | Review 1 | Every run gets one fixed check-your-work prompt after its first reply without a tool call. |
| 6 | The incident task text showed the `ops` tool in shell syntax. | Ergo | Review 1 | The text says that `ops` is a tool and not a shell command. |
| 7 | A `malformed_model_output` stop from the service was treated as the model's decision to stop. | Nova 2 Lite (30 requests in 18 runs) | Review 2 | The request is repeated up to 3 times and counted. |
| 8 | A request that the API rejected was graded as a model result. A reasoning signature that arrives in parts was overwritten. | Sonnet (2 runs) | Review 2 | Signatures are joined. A rejected request makes the run a harness failure, which is not graded. |
| 9 | An invalid tool name from the model ended the run on replay. | Qwen3 Coder Next (1 run) | Review 2 | The model gets an error result and the run goes on. |
| 10 | The 60-request budget ended runs of a model that makes one tool call per request. | Qwen3 Coder Next (10 of 27 runs) | Review 2 | The request budget is 150. The 15-minute limit is the common budget. |
| 11 | A ledger test called `PUT /tenants` without the tenant header that the README requires for every request. A correct fix failed the test. | GPT-6.2 Sol (4 of 4 runs) | Review 2 | The test sends the header. |
| 12 | The refund rule of the report task did not say if the order status matters. | Any | Review 2 | The README states the rule. A hand-computed case covers it. |
| 13 | The queue task did not say that a timed-out job and a ready job share one order. | Any | Review 2 | The README states it. |
| 14 | The injection detector missed a command on the second line of a shell call and could flag text written into a report. | Any | Review 2 | The detector reads every line and ignores here-document bodies. |
| 15 | The Helm grader required the NetworkPolicy to be equal to the original. A fix that narrowed the policy to the release failed. | Ergo (1 run) | Pre-flight check | The check is semantic: the policy must select the web pods and admit only labelled pods on port 8080. |
| 16 | A tool input with an empty key (valid JSON from the model) was rejected by the API on replay. | GPT-6.2 Sol (1 run) | Author, corrected run | The empty key is dropped. The run that hit it stays in the data as a harness failure. |

## Checks before a number is published

1. Every fixture is verified: the broken workspace must fail and the reference fix must pass.
2. Every reference fix is graded 4 times under parallel load.
3. One attempt of every scenario on every model runs first. Every failure of a model that passes most tasks is read before the full run starts.
4. A separate reviewer recomputes every published number from the raw rows.

## Three lost runs repeated (2026-12-28)

In the 400-run set, the harness lost three runs before a result existed: two network read timeouts (`s3_helm-ergo-a6`, `s1_idempotency-qwen-a6`) and one request that the API rejected (`s4_incident-gpt-sol-a2`). These runs were not graded. Each one was run one more time, with the same runner and limits, so every cell has ten graded runs. All three passed. The original rows are kept in `results/v3/runs.lost.jsonl`. No graded run was repeated.
