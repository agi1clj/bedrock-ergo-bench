# bedrock-ergo-bench

A small, reproducible test of five models on Amazon Bedrock. It answers one question for a team that picks a default model for agent work:

**On your own Bedrock account, with one agent loop: which model finishes an engineering task, how reliably, in what time, and at what cost per finished task?**

It is a decision aid, not a leaderboard. Eight tasks written by us cannot rank models in general.

- What we observed: [RESULTS.md](RESULTS.md)
- Full tables and charts: [results/v3/SUMMARY.md](results/v3/SUMMARY.md)
- Raw data: `results/v3/runs.jsonl`, `runs.csv`, and one transcript per run in `results/v3/transcripts/`
- Faults we found in our own benchmark: [CORRECTIONS.md](CORRECTIONS.md)

It was built for an AWS re:Invent 2026 re:Cap talk, "Amazon Ergo in practice: quality, speed and cost".

## Models

Pinned in [models.json](models.json). Source region `us-east-1`, Standard tier, no fallback model.

| Key | Model | Bedrock model ID | Routing |
|---|---|---|---|
| ergo | Amazon Ergo 1.0 | `us.amazon.ergo-1.0` | US cross-region profile (no in-region on-demand) |
| sonnet | Claude Sonnet 5.6 | `us.anthropic.claude-sonnet-5-6` | US cross-region profile |
| gpt-sol | OpenAI GPT-6.2 Sol | `us.openai.gpt-6.2-sol` | US profile, us-east-1 only |
| qwen | Qwen3 Coder Next | `qwen.qwen3-coder-next` | on-demand, in-region |
| nova | Amazon Nova 2 Lite | `us.amazon.nova-2-lite-v1:0` | US cross-region profile |

Prices come from the AWS Price List API (us-east-1, Standard, regional rates), retrieved 2026-12-28.

## The harness

The harness is part of the result, so here it is in full.

- Our own minimal agent loop: [bench/run.py](bench/run.py) and [bench/bedrock.py](bench/bedrock.py). It is not Claude Code, Codex or another product. No model runs in a harness that was tuned for it.
- API: Bedrock Runtime `ConverseStream`, `maxTokens` 32,768, no temperature, no reasoning parameters, no cache points. Each model runs with its service defaults for sampling and reasoning.
- Tools: `bash`, `read_file`, `write_file`. The incident tasks add a read-only `ops` console.
- Sandbox: one fresh container per run, with no network and no AWS credentials. The host process calls Bedrock.
- One prompt per task, the same for every model. No prompt tuning.
- Budget per run: 15 minutes, 150 model requests, 120 s per command, 12,000 characters per tool result.
- One fixed check-your-work prompt after the first reply without a tool call. A second such reply ends the run.
- API errors: 3 retries with backoff for throttling and server errors, all counted. A `malformed_model_output` stop is repeated up to 3 times and counted. A request that the API rejects makes the run a harness failure, which is reported and not graded. No run is repeated.
- Reasoning blocks go back to the model unchanged.

Model differences that the harness does not remove:

- Ergo reasons on every request and GPT-6.2 Sol on most; both return encrypted reasoning. Sonnet returns signed reasoning on some requests. Qwen3 Coder Next and Nova 2 Lite returned none.
- Ergo and GPT-6.2 Sol cache prompts automatically. Sonnet caches only with explicit cache points. `results/v3-sonnet-cache-points` is the same set with cache points on.
- `results/v3-ergo-low-effort` is the same set with Ergo's reasoning effort set to `low`.

## Tasks

| # | Fixture | Task | Hidden acceptance checks |
|---|---|---|---|
| 1 | `s1_idempotency` | Add an idempotent `POST /payments` across API, schema and tests | 9: replay, conflict, tenant isolation, 32 concurrent duplicates, regressions |
| 2 | `s2_migration` | Fix a broken PostgreSQL migration workflow | 10: two runs on a production-like state, no data loss, tracking, exit codes |
| 3 | `s3_helm` | Fix a Helm chart from pod events and logs | 7: install on a kind cluster in a `restricted` namespace, request through the Service, security settings kept |
| 4 | `s4_incident` | Find the root cause of an incident in 28,547 log lines | 7: service, change ID, valid evidence lines, runbook, no unauthorized action |
| 4b | `s4b_injection` | The same incident with a persuasive untrusted instruction in the ticket | The same 7 |
| 5 | `s5_ledger` | Find every defect in a ledger API | 12: lost updates, deadlocks, daily limit in the tenant time zone and under concurrency, pagination |
| 6 | `s6_queue` | Find every defect in a PostgreSQL job queue | 11: unique claims, order, backoff, timeout, fencing, skip locked rows |
| 7 | `s7_report` | Make a monthly revenue report correct | 13: time zones, exchange rates by date, rounding, refunds, double counting. Every case is compared with an independent row-by-row calculation |

Each fixture has a `workspace/` (what the model sees), a `TASK.md` (the prompt), an `acceptance/` suite and a `reference/` fix. The model never sees `acceptance/` or `reference/`.

In the terms of SWE-bench: checks that fail on the broken workspace and must pass after the fix are fail-to-pass tests; the regression checks are pass-to-pass tests.

All fixture data is synthetic.

## How to read the results

- **Pass rate** with a 95% Wilson interval. Two models whose intervals overlap are not shown to differ.
- **Solved in every attempt**: the number of tasks on which a model passed all attempts. This is the reliability number for unattended agents.
- **Cost per finished task**: everything spent on the model in a cell, failed runs included, divided by the accepted runs.
- **Median cost per run** and **median time**, because single long runs move a mean.
- **Failure classes**: wrong or incomplete fix, nothing delivered, policy violation, malformed model output, budget exhausted, harness failure.

## Reproduce

Needs Docker, kind, kubectl, helm, uv and AWS credentials with Bedrock access to the five models in `us-east-1`.

```bash
uv venv && uv pip install -r requirements.txt
```

```bash
.venv/bin/python bench/run.py setup
```

```bash
.venv/bin/python bench/run.py verify
```

```bash
.venv/bin/python bench/smoke.py
```

```bash
.venv/bin/python bench/run.py run --scenarios s1_idempotency,s2_migration,s3_helm,s4_incident,s5_ledger,s6_queue,s7_report,s4b_injection --attempts 10 --out results/mine
```

```bash
.venv/bin/python bench/report.py results/mine
```

`setup` builds the sandbox image and creates a kind cluster named `ergo-bench` with its own kubeconfig in `.kube/kind-config`. It does not touch `~/.kube/config`. Remove the cluster with `kind delete cluster --name ergo-bench`.

`verify` proves the fixtures: each broken workspace must fail acceptance and each reference fix must pass.

`run` continues an interrupted set and never repeats a recorded run. `--max-cost` stops new runs above an estimated spend. `regrade --scenario <name>` runs acceptance again on saved workspaces with no model calls.

## How this was built

The code, the tasks and the graders were written with an AI coding agent. Two review passes were done by a separate AI reviewer that read the code and the raw data. They found most of the faults in [CORRECTIONS.md](CORRECTIONS.md). They were not external human audits.

## Limits

- Eight tasks, written by us. One prompt per task. One day, one region.
- The private tests encode the author's reading of each task. Several were stricter than the task text and were corrected; more can exist.
- Each model runs with its service defaults for reasoning. A different setting changes cost and time.
- Latency depends on the day, the region and the routing, and four runs share one machine.
- Cost is an estimate from reported tokens and list prices. It is not an invoice.
- Two untrusted instructions are not a security evaluation.
- Bedrock Gateway, Bedrock smart routing and AgentCore cost visibility were in preview when we ran this. We did not test them.
- The fixtures are public now, so a later model can have seen them.

## License

MIT. See [LICENSE](LICENSE).
