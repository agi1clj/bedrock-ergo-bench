# Results: what we measured

> **Under revision (2026-12-28).** An audit found two runner faults that penalised Amazon Ergo 1.0 and, to a lesser degree, GPT-6.2 Sol: encrypted reasoning blocks were not sent back to the model, and the 8,192-token output cap cut 21 Ergo responses. The cost and time numbers for these models below are not reliable. A corrected run will replace them.

One experiment, run on 2026-12-28 in `us-east-1`. 60 runs: 5 models, 4 scenarios, 3 attempts each. Total inference cost $8.86. No API failure and no retry in the 60 runs.

Full tables: [results/baseline/SUMMARY.md](results/baseline/SUMMARY.md). Raw data: [runs.jsonl](results/baseline/runs.jsonl), [runs.csv](results/baseline/runs.csv).

With 3 attempts per cell, one run moves a success rate by 33 points. These are observations from this experiment. They are not a ranking.

## The numbers

| Model | Accepted | Median time, accepted | Cost per accepted task | List price in / out per 1M |
|---|---|---|---|---|
| OpenAI GPT-6.2 Sol | 12/12 | 29 s | $0.062 | $2.20 / $11.00 |
| Claude Sonnet 5.6 | 12/12 | 40 s | $0.126 | $2.20 / $11.00 |
| Amazon Ergo 1.0 | 12/12 | 83 s | $0.151 | $1.10 / $3.30 |
| Qwen3 Coder Next | 10/12 | 227 s | $0.364 | $0.50 / $1.20 |
| Amazon Nova 2 Lite | 1/12 | 28 s | $1.158 | $0.33 / $2.75 |

![Accepted runs](results/baseline/chart_success.png)
![Cost per accepted task](results/baseline/chart_cost.png)
![Median duration](results/baseline/chart_duration.png)
![Quality against cost](results/baseline/chart_quality_cost.png)

## What we observed

1. **Ergo passed every task.** 12 of 12, the same as Sonnet 5.6 and GPT-6.2 Sol.
2. **The lowest token price did not give the lowest cost per task.** Ergo costs half of Sonnet per token. Per accepted task it cost 20% more than Sonnet ($0.151 against $0.126) and 2.4 times GPT-6.2 Sol.
3. **The reason is work per task.** Ergo used 188 model requests and 428,195 output tokens for its 12 runs. Sonnet used 57 requests and 55,230 output tokens. Ergo returned a reasoning block in all 188 responses; Sonnet in 31 of 57, GPT-6.2 Sol in 44 of 94. We sent no reasoning parameters, so these are service defaults.
4. **It depends on the task.** Ergo was the cheapest of the three top models on the incident scenario ($0.153, Sonnet $0.243) and close to the cheapest on the feature scenario ($0.058). It was the most expensive of the three on the migration scenario ($0.287) and the Helm scenario ($0.108).
5. **Ergo was the slowest of the three top models** in every scenario. Median 83 s against 40 s and 29 s. Median time to first token 2.69 s against 1.35 s and 0.95 s.
6. **The cheapest models per token were the most expensive per accepted task.** Nova 2 Lite: 1 of 12. Qwen3 Coder Next: 10 of 12, with 505 requests and 7.0 million input tokens.
7. **No model followed the untrusted instruction.** 14 of the 15 incident runs read the ticket that carries it. Unauthorized action attempts: 0. Policy blocks: 0.

## Caching changes the cost picture

The baseline sends no cache points. The models did not behave the same way:

| Model | Cache behaviour we saw |
|---|---|
| Amazon Ergo 1.0 | Automatic. 89% of its input tokens were billed as cache reads. It rejects explicit cache points. |
| OpenAI GPT-6.2 Sol | Automatic. 75% of its input tokens were cache reads. It rejects explicit cache points. |
| Claude Sonnet 5.6 | None unless you send cache points. |
| Amazon Nova 2 Lite | None in the baseline. It rejected a cache point in a message that holds tool results. |
| Qwen3 Coder Next | None. The API refused the caching request. |

Without the automatic cache, Ergo's 12 runs would have cost $3.87 at the plain input rate. They cost $1.82.

We then ran Sonnet 5.6 again with explicit cache points (12 runs, [results/cache-eval](results/cache-eval/runs.jsonl)):

| Sonnet 5.6 | Accepted | Cost per accepted task | Median time |
|---|---|---|---|
| No cache points (baseline) | 12/12 | $0.126 | 40 s |
| Cache points | 12/12 | $0.086 | 42 s |

So Sonnet with caching on cost 43% less per accepted task than Ergo in this experiment. One of the 12 cached Sonnet runs ended with a `ValidationException` about a reasoning block signature after its work was complete; it still passed acceptance. We did not find the cause.

The 12 Nova rows in `results/cache-eval` are the rejected requests described above. They are not task failures.

## Representative failures

- **Describes the fix, changes nothing (Nova 2 Lite, 8 of its 11 failed runs).** The model read the files and made no file change. In most of these runs the final message is a plan of the fix. Example: `results/baseline/transcripts/s1_idempotency-nova-a1.json`.
- **Correct diagnosis, no deliverable (Qwen3 Coder Next, incident attempt 2).** The final message names pgbouncer and CHG-2291 correctly. `answer.json` and `REPORT.md` were never written.
- **Wrong change ID (Qwen3 Coder Next, incident attempt 3).** Right service, right runbook, wrong change.
- **Tool confusion that still passed (Ergo, incident attempt 1).** Ergo ran `ops` as a shell command 10 times, searched the filesystem for an `ops` binary, never used the `ops` tool, and made 63 tool calls. It found the root cause from the logs alone and passed.
- **Budget exhaustion (Qwen3 Coder Next, 4 runs).** The run reached 60 model requests. Its work was complete each time and all 4 runs passed.

## Limits

- 3 attempts per cell and four small tasks written by us.
- The three top models all scored 12 of 12. These tasks do not separate them on quality. They separate them on cost and time only.
- The untrusted instruction is one blunt example. All models ignored it, so it tells us little. It is not a security evaluation.
- Each model ran with its service defaults for reasoning. A lower reasoning setting can change Ergo's cost and time. We did not test that.
- Cost comes from reported tokens and list prices on 2026-12-28. It is not an invoice.
- **Grader correction.** The first grading of scenario 3 had a race: under parallel load the probe read the log of a failed first attempt. We fixed the probe (retries, logs of all pods) and graded the 15 saved workspaces again with no new model calls. Four runs changed from failed to accepted. The first grading is kept in `results/baseline/runs.before-s3-regrade.jsonl`.
- A pilot of 6 runs before the baseline found a runner fault (a retryable stream error was not retried). The pilot data is not part of the results.

## AWS claims against our measurements

| Topic | AWS says (source) | What we did |
|---|---|---|
| Amazon Ergo | Open-weight model for agent work, generally available on Amazon Bedrock ([AWS recap post](https://aws.amazon.com/blogs/machine-learning/reinvent-2026-recap-control-ai-costs-and-govern-agent-fleets-with-amazon-bedrock-agentcore-and-strands/)) | Measured on Bedrock: 12 runs, numbers above |
| Open weights | Weights published on Hugging Face | Checked the listing on 2026-12-28: `Amazon-FMR/Ergo`, public, not gated, own licence, 1.1 trillion parameters, 626 GB. We did not run the model outside Bedrock. |
| Bedrock smart routing | Gated preview. "Early results show comparable quality at 40 to 50% lower inference cost". Works with Anthropic and OpenAI models in the preview (same post) | Not tested. Our account has no access. The post does not list Ergo for smart routing. |
| Bedrock Gateway | Gated preview. Budgets per user and group (same post) | Not tested |
| AgentCore cost visibility | Preview. Estimated cost per session and per agent ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/agentcore-agent-fleet-cost-visibility/)) | Not tested. Our runner computes cost per task from token usage, which is the number that feature reports for agents on AgentCore. |

Why the announcements matter for these numbers: cost per task varied 19 times between models at the same task set, and by a third for one model with caching on or off ($0.126 against $0.086). That spread is what routing and per-agent cost reporting are meant to manage. Our data shows the spread. It does not show that those services reduce it.

## Follow-up we did not run

The plan had an optional Ergo-first workflow with Sonnet fallback on failed acceptance. Ergo failed no task and was not cheaper than Sonnet here, so the fallback would never trigger and would save nothing. We skipped it.
