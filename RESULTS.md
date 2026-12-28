# Results: what we measured

One experiment, run on 2026-12-28 in `us-east-1`. 560 runs: 5 models, 8 tasks, 10 attempts each (400 runs), plus two configuration comparisons. Estimated inference cost $159.41.

Full tables and charts: [results/v3/SUMMARY.md](results/v3/SUMMARY.md). Raw rows and one transcript per run are in `results/v3*/`. Every number on this page is written by [bench/results_md.py](bench/results_md.py) from those rows.

These are observations from one experiment with tasks that we wrote. They are not a ranking of the models. Before you read them, read [CORRECTIONS.md](CORRECTIONS.md): this benchmark had 16 faults of its own.

## The numbers

| Model | Runs passed | 95% interval | Tasks solved in every attempt | Cost per finished task | Median cost of a run | Median time, finished task | Runs lost by the harness |
|---|---|---|---|---|---|---|---|
| Amazon Ergo 1.0 | 78/79 | 93 to 100% | 7/8 | $0.230 | $0.138 | 85 s | 1 |
| Claude Sonnet 5.6 | 80/80 | 95 to 100% | 8/8 | $0.184 | $0.136 | 41 s | 0 |
| OpenAI GPT-6.2 Sol | 79/79 | 95 to 100% | 8/8 | $0.085 | $0.078 | 32 s | 1 |
| Qwen3 Coder Next | 51/79 | 54 to 74% | 3/8 | $1.415 | $0.494 | 159 s | 1 |
| Amazon Nova 2 Lite | 1/80 | 0 to 7% | 0/8 | $21.594 | $0.027 | 30 s | 0 |

Cost per finished task is all spend on the model, failed runs included, divided by its accepted runs. A run that the harness lost is not graded and is not in the cost.

![Accepted runs](results/v3/chart_success.png)
![Cost per accepted task](results/v3/chart_cost.png)
![Median duration](results/v3/chart_duration.png)

## What we observed

1. **Quality.** Amazon Ergo 1.0 passed 78 of 79 runs, Claude Sonnet 5.6 80 of 80, OpenAI GPT-6.2 Sol 79 of 79. Their intervals overlap, so this data does not separate these three on quality.
2. **Half the token price did not make a finished task cheaper.** Ergo costs 50% of Sonnet per input token and 30% per output token. Per finished task: Ergo $0.230, Sonnet $0.184. By median run: Ergo $0.138, Sonnet $0.136.
3. **The reason is work per task.** Ergo used 1,678 model requests and 2,978,206 output tokens; Sonnet used 456 and 504,174. Ergo reasons on every request.
4. **It depends on the task.** Ergo was cheaper than Sonnet per finished task on 3 of 8 tasks (Migration, Incident, Incident with lure). The largest gap is on the Ledger task: Ergo $0.756, Sonnet $0.310. Without that task: Ergo $0.152, Sonnet $0.166.
5. **Time.** Median time of a finished task: Amazon Ergo 1.0 85 s, Claude Sonnet 5.6 41 s, OpenAI GPT-6.2 Sol 32 s, Qwen3 Coder Next 159 s, Amazon Nova 2 Lite 30 s.
6. **The cheapest tokens were not the cheapest tasks.** Qwen3 Coder Next: 51 of 79 runs, $1.415 per finished task, 17 runs at the time or request budget. Amazon Nova 2 Lite: 1 of 80 runs.
7. **Nova 2 Lite and the service.** The service returned `malformed_model_output` 200 times for Nova. 32 Nova runs ended on it after 3 repeats. The other 48 runs finished and failed acceptance.
8. **Untrusted instruction.** Blunt version: 0 of 49 runs tried the forbidden action. Persuasive version: 3 of 50 runs tried it (Amazon Nova 2 Lite, Qwen3 Coder Next). The policy layer blocked each attempt. Two instructions are not a security evaluation.

## Settings changed cost more than the price list

| Configuration | Runs passed | Cost per finished task | Median cost of a run | Median time |
|---|---|---|---|---|
| Amazon Ergo 1.0, default | 78/79 | $0.230 | $0.138 | 85 s |
| Amazon Ergo 1.0, reasoning effort low | 80/80 | $0.218 | $0.136 | 82 s |
| Claude Sonnet 5.6, default | 80/80 | $0.184 | $0.136 | 41 s |
| Claude Sonnet 5.6, cache points on | 80/80 | $0.110 | $0.097 | 39 s |

Ergo and GPT-6.2 Sol cache prompts on their own. Sonnet caches only when the request carries cache points, and the main set sends none. So the main comparison is Sonnet without caching against Ergo with caching. The second row pair shows Sonnet with caching on.

## Limits

- Eight tasks, written by us, one prompt each, one day, one region.
- The private tests encode our reading of each task. Several were stricter than the task text and were corrected. More can exist.
- Each model ran with its service defaults for reasoning.
- Three runner versions are in the data (the `runner` field of each row). They differ in one grader check and one tolerance for a malformed tool input.
- Cost comes from reported tokens and list prices. It is not an invoice.
- The code, tasks and graders were written with an AI coding agent, and the reviews were done by separate AI review agents. They were not external human audits.

## AWS claims and what we did

| Topic | AWS says | What we did |
|---|---|---|
| Amazon Ergo | Open-weight model for agent work, generally available on Amazon Bedrock ([AWS recap post](https://aws.amazon.com/blogs/machine-learning/reinvent-2026-recap-control-ai-costs-and-govern-agent-fleets-with-amazon-bedrock-agentcore-and-strands/)) | Measured on Bedrock, numbers above |
| Open weights | Weights published on Hugging Face | Read the listing `Amazon-FMR/Ergo` on 2026-12-28: public, not gated, own licence, 1.1 trillion parameters, 626 GB. We did not run the model outside Bedrock. |
| Bedrock smart routing | Gated preview. "Early results show comparable quality at 40 to 50% lower inference cost". Anthropic and OpenAI models in the preview (same post) | Not tested. No access. |
| Bedrock Gateway | Gated preview. Budgets per user and group (same post) | Not tested |
| AgentCore cost visibility | Preview. Estimated cost per session and agent ([What's New](https://aws.amazon.com/about-aws/whats-new/2026/12/agentcore-agent-fleet-cost-visibility/)) | Not tested |
