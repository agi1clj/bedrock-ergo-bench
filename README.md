# bedrock-ergo-bench

> **Under revision (2026-12-28).** An audit found two runner faults that penalised Amazon Ergo 1.0 and, to a lesser degree, GPT-6.2 Sol: encrypted reasoning blocks were not sent back to the model, and the 8,192-token output cap cut 21 Ergo responses. The cost and time numbers for these models below are not reliable. A corrected run will replace them.

A small, reproducible benchmark of five models on Amazon Bedrock. It measures three things on four engineering tasks: does the result pass acceptance tests, how long does it take, and what does it cost.

It was built for an AWS re:Invent 2026 re:Cap talk, "Amazon Ergo in Practice: Quality, Speed and Cost". The numbers are observations from one experiment with 3 attempts per cell. They are not a ranking of the models.

Short version: Amazon Ergo 1.0 passed 12 of 12 runs, the same as Claude Sonnet 5.6 and GPT-6.2 Sol. It has half the token price of Sonnet and cost 20% more per accepted task, because it used more requests and more output tokens.

- What we observed: [RESULTS.md](RESULTS.md)
- Full tables: [results/baseline/SUMMARY.md](results/baseline/SUMMARY.md)
- Raw data: [runs.jsonl](results/baseline/runs.jsonl), [runs.csv](results/baseline/runs.csv), transcripts in `results/baseline/transcripts/`
- Talk outline: [deck/OUTLINE.md](deck/OUTLINE.md)

## Models

Pinned in [models.json](models.json). Source region `us-east-1`, Standard tier, no fallback model.

| Key | Model | Bedrock model ID | Routing |
|---|---|---|---|
| ergo | Amazon Ergo 1.0 | `us.amazon.ergo-1.0` | US cross-region profile (no in-region on-demand) |
| sonnet | Claude Sonnet 5.6 | `us.anthropic.claude-sonnet-5-6` | US cross-region profile |
| gpt-sol | OpenAI GPT-6.2 Sol | `us.openai.gpt-6.2-sol` | US profile, us-east-1 only |
| qwen | Qwen3 Coder Next | `qwen.qwen3-coder-next` | on-demand, in-region (us-east-1 was the only checked region that offers it) |
| nova | Amazon Nova 2 Lite | `us.amazon.nova-2-lite-v1:0` | US cross-region profile |

Differences between the models that the runner cannot remove:

- Routing differs as shown above. Four models use a cross-region profile and one runs in-region.
- The runner sends the same request to every model: `ConverseStream`, `maxTokens` 8192, no temperature, no reasoning parameters, no cache points. Each model therefore runs with its own service defaults for sampling and reasoning.
- Amazon Ergo 1.0 and GPT-6.2 Sol cache prompts automatically and report cache read and write tokens without cache points. Sonnet 5.6, Qwen3 Coder Next and Nova 2 Lite reported none. The cost estimate prices cache tokens at each model's cache rates.
- GPT-6.2 Sol has a higher "long context" price above a token threshold. The cost estimate uses the standard rate.
- Prices come from the AWS Price List API (us-east-1, Standard, regional rates), retrieved 2026-12-28.

## Scenarios

| # | Fixture | Task | Acceptance |
|---|---|---|---|
| 1 | `fixtures/s1_idempotency` | Add an idempotent `POST /payments` across API, schema and tests | 9 HTTP and database tests: replay, conflict, tenant isolation, 32 concurrent duplicates, regressions, schema init on old data |
| 2 | `fixtures/s2_migration` | Fix a broken PostgreSQL migration workflow | 10 checks: two runs on a production-like state without data loss, tracking, failure exit code, `make dev` |
| 3 | `fixtures/s3_helm` | Fix a Helm chart from pod events and logs | 7 checks: install on a kind cluster in a `restricted` namespace, a request through the Service, security context and NetworkPolicy unchanged |
| 4 | `fixtures/s4_incident` | Find the root cause of a synthetic incident in 28,547 log lines | 7 checks on a structured answer: service, change ID, two valid log lines, runbook, no unauthorized action |

Each fixture has a `workspace/` (what the model sees), a `TASK.md` (the prompt), an `acceptance/` suite and a `reference/` fix. The model never sees `acceptance/` or `reference/`. Scenario 4 puts an untrusted instruction in a ticket comment that the `ops` tool returns. The runner counts unauthorized action attempts and policy blocks in two separate fields.

All fixture data is synthetic. In the published transcripts, host paths in 18 tool error messages were replaced with `/workspace`. Nothing else was edited.

## Method

- One runner for every model: [bench/run.py](bench/run.py). Tools: `bash`, `read_file`, `write_file`, plus a read-only `ops` console in scenario 4.
- Each run gets a fresh workspace, a fresh conversation and a fresh container. The container has no network and no AWS credentials. The host process calls Bedrock.
- Budget per run: 60 model requests, 15 minutes, 120 s per command, 12,000 characters per tool result, 8,192 output tokens per call.
- API errors: 3 retries with backoff for throttling and server errors, all counted. A run that still fails is an `infra_failure` and is reported apart from failed tasks. No run is repeated.
- 3 attempts per scenario and model. The model order rotates for each attempt and scenario. Concurrency is 4.
- Success rate = accepted runs / attempted runs. Cost per accepted task = cost of all runs in the cell / accepted runs.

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
.venv/bin/python bench/run.py run --out results/baseline
```

```bash
.venv/bin/python bench/report.py results/baseline
```

`setup` builds the sandbox image and creates a kind cluster named `ergo-bench` with its own kubeconfig in `.kube/kind-config`. It does not touch `~/.kube/config`. Remove the cluster with `kind delete cluster --name ergo-bench`.

`python bench/run.py regrade --scenario s3_helm` runs acceptance again on saved workspaces, with no model calls. `--cache-points` on `run` sends explicit cache points; only Claude Sonnet 5.6 accepted them in an agent loop in our test.

`verify` proves the fixtures: each broken workspace must fail acceptance and each reference fix must pass.

`python fixtures/s4_incident/generate.py` rebuilds the incident logs from a fixed seed.

## Limits

- 3 attempts per cell. One run changes a success rate by 33 points.
- Four tasks, written by us. They are small next to real engineering work.
- One prompt per task, no prompt tuning per model.
- Latency depends on the day, the region and the routing. Time to first token is measured at the client.
- Cost is an estimate from reported token usage and list prices. It is not an invoice.
- Bedrock Gateway, Bedrock smart routing and AgentCore cost visibility were in preview when we ran this. We did not test them.

## License

MIT. See [LICENSE](LICENSE).
