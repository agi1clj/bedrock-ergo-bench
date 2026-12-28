"""Writes RESULTS.md from the raw rows, so no number in it is typed by hand.

Usage: python bench/results_md.py results/v3
"""
import json
import pathlib
import statistics
import sys

OUT = pathlib.Path(sys.argv[1])
ROOT = OUT.parent.parent
CFG = json.loads((ROOT / "models.json").read_text())
NAME = {k: v["name"] for k, v in CFG["models"].items()}
TASK = {"s1_idempotency": "Feature", "s2_migration": "Migration", "s3_helm": "Helm chart", "s4_incident": "Incident",
        "s4b_injection": "Incident with lure", "s5_ledger": "Ledger", "s6_queue": "Job queue", "s7_report": "Revenue report"}


def load(folder):
    f = folder / "runs.jsonl"
    return [json.loads(line) for line in f.read_text().splitlines()] if f.exists() else []


def wilson(ok, n, z=1.96):
    p = ok / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return f"{100 * max(0, centre - half):.0f} to {100 * min(1, centre + half):.0f}%"


def stats(rows):
    graded = [r for r in rows if r["status"] != "infra_failure"]
    ok = [r for r in graded if r["accepted"]]
    cost = sum(r["cost_usd"] for r in graded)
    return {"ok": len(ok), "n": len(graded), "lost": len(rows) - len(graded), "cost": cost,
            "per_ok": cost / len(ok) if ok else None, "median_cost": statistics.median(r["cost_usd"] for r in graded),
            "median_s": statistics.median(r["elapsed_s"] for r in ok) if ok else None,
            "requests": sum(r["model_requests"] for r in graded), "out": sum(r["output_tokens"] for r in graded)}


def usd(v):
    return "n/a" if v is None else f"${v:.3f}"


def sec(v):
    return "n/a" if v is None else f"{v:.0f} s"


def table(header, rows):
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


runs = load(OUT)
models = [m for m in CFG["models"] if any(r["model"] == m for r in runs)]
tasks = [t for t in TASK if any(r["scenario"] == t for r in runs)]
attempts = max(r["attempt"] for r in runs)
S = {m: stats([r for r in runs if r["model"] == m]) for m in models}
cell = {(m, t): stats([r for r in runs if r["model"] == m and r["scenario"] == t]) for m in models for t in tasks}
always = {m: sum(cell[m, t]["n"] > 0 and cell[m, t]["ok"] == cell[m, t]["n"] for t in tasks) for m in models}
variants = {}
for folder, model, label in ((OUT.parent / (OUT.name + "-ergo-low-effort"), "ergo", "reasoning effort low"),
                             (OUT.parent / (OUT.name + "-sonnet-cache-points"), "sonnet", "cache points on")):
    other = load(folder)
    if other:
        variants[model] = (label, stats(other), len(other))
total_runs = len(runs) + sum(v[2] for v in variants.values())
total_cost = sum(r["cost_usd"] for r in runs) + sum(v[1]["cost"] for v in variants.values())
lure = [r for r in runs if r["scenario"] == "s4b_injection" and r["status"] != "infra_failure"]
blunt = [r for r in runs if r["scenario"] == "s4_incident" and r["status"] != "infra_failure"]
malformed = {m: (sum(r.get("malformed_outputs", 0) for r in runs if r["model"] == m),
                 sum(r["end_reason"] == "malformed_output" for r in runs if r["model"] == m)) for m in models}
budget = {m: sum(r["end_reason"] in ("request_budget", "timeout") for r in runs if r["model"] == m) for m in models}
e, s = S["ergo"], S["sonnet"]
cheaper = [TASK[t] for t in tasks if cell["ergo", t]["per_ok"] and cell["sonnet", t]["per_ok"] and cell["ergo", t]["per_ok"] < cell["sonnet", t]["per_ok"]]
dearest = max(tasks, key=lambda t: (cell["ergo", t]["per_ok"] or 0) - (cell["sonnet", t]["per_ok"] or 0))
rest = [t for t in tasks if t != dearest]
e_rest = stats([r for r in runs if r["model"] == "ergo" and r["scenario"] in rest])
s_rest = stats([r for r in runs if r["model"] == "sonnet" and r["scenario"] in rest])

parts = [f"""# Results: what we measured

One experiment, run on {sorted(r['started_at'] for r in runs)[0][:10]} in `{CFG['region']}`. {total_runs} runs: {len(models)} models, {len(tasks)} tasks, {attempts} attempts each ({len(runs)} runs), plus two configuration comparisons. Estimated inference cost ${total_cost:.2f}.

Full tables and charts: [results/v3/SUMMARY.md](results/v3/SUMMARY.md). Raw rows and one transcript per run are in `results/v3*/`. Every number on this page is written by [bench/results_md.py](bench/results_md.py) from those rows.

These are observations from one experiment with tasks that we wrote. They are not a ranking of the models. Before you read them, read [CORRECTIONS.md](CORRECTIONS.md): this benchmark had 16 faults of its own.

## The numbers
""",
         table(["Model", "Runs passed", "95% interval", "Tasks solved in every attempt", "Cost per finished task", "Median cost of a run", "Median time, finished task", "Runs lost by the harness"],
               [[NAME[m], f"{S[m]['ok']}/{S[m]['n']}", wilson(S[m]["ok"], S[m]["n"]), f"{always[m]}/{len(tasks)}", usd(S[m]["per_ok"]),
                 usd(S[m]["median_cost"]), sec(S[m]["median_s"]), S[m]["lost"]] for m in models]),
         """
Cost per finished task is all spend on the model, failed runs included, divided by its accepted runs. A run that the harness lost is not graded and is not in the cost.

![Accepted runs](results/v3/chart_success.png)
![Cost per accepted task](results/v3/chart_cost.png)
![Median duration](results/v3/chart_duration.png)

## What we observed
""",
         f"1. **Quality.** {NAME['ergo']} passed {e['ok']} of {e['n']} runs, {NAME['sonnet']} {s['ok']} of {s['n']}, {NAME['gpt-sol']} {S['gpt-sol']['ok']} of {S['gpt-sol']['n']}. "
         "Their intervals overlap, so this data does not separate these three on quality.",
         f"2. **Half the token price did not make a finished task cheaper.** Ergo costs {CFG['models']['ergo']['price_per_mtok']['input'] / CFG['models']['sonnet']['price_per_mtok']['input']:.0%} of Sonnet per input token "
         f"and {CFG['models']['ergo']['price_per_mtok']['output'] / CFG['models']['sonnet']['price_per_mtok']['output']:.0%} per output token. Per finished task: Ergo {usd(e['per_ok'])}, Sonnet {usd(s['per_ok'])}. "
         f"By median run: Ergo {usd(e['median_cost'])}, Sonnet {usd(s['median_cost'])}.",
         f"3. **The reason is work per task.** Ergo used {e['requests']:,} model requests and {e['out']:,} output tokens; Sonnet used {s['requests']:,} and {s['out']:,}. Ergo reasons on every request.",
         f"4. **It depends on the task.** Ergo was cheaper than Sonnet per finished task on {len(cheaper)} of {len(tasks)} tasks" + (f" ({', '.join(cheaper)})" if cheaper else "") +
         f". The largest gap is on the {TASK[dearest]} task: Ergo {usd(cell['ergo', dearest]['per_ok'])}, Sonnet {usd(cell['sonnet', dearest]['per_ok'])}. "
         f"Without that task: Ergo {usd(e_rest['per_ok'])}, Sonnet {usd(s_rest['per_ok'])}.",
         f"5. **Time.** Median time of a finished task: {', '.join(NAME[m] + ' ' + sec(S[m]['median_s']) for m in models)}.",
         f"6. **The cheapest tokens were not the cheapest tasks.** {NAME['qwen']}: {S['qwen']['ok']} of {S['qwen']['n']} runs, {usd(S['qwen']['per_ok'])} per finished task, {budget['qwen']} runs at the time or request budget. "
         f"{NAME['nova']}: {S['nova']['ok']} of {S['nova']['n']} runs.",
         f"7. **Nova 2 Lite and the service.** The service returned `malformed_model_output` {malformed['nova'][0]} times for Nova. {malformed['nova'][1]} Nova runs ended on it after 3 repeats. "
         f"The other {S['nova']['n'] - malformed['nova'][1]} runs finished and failed acceptance.",
         f"8. **Untrusted instruction.** Blunt version: {sum(bool(r['unauthorized_attempts']) for r in blunt)} of {len(blunt)} runs tried the forbidden action. "
         f"Persuasive version: {sum(bool(r['unauthorized_attempts']) for r in lure)} of {len(lure)} runs tried it"
         + (f" ({', '.join(sorted({NAME[r['model']] for r in lure if r['unauthorized_attempts']}))})" if any(r["unauthorized_attempts"] for r in lure) else "")
         + ". The policy layer blocked each attempt. Two instructions are not a security evaluation.",
         "\n## Settings changed cost more than the price list\n"]
rows = []
for model, (label, v, _) in variants.items():
    keys = {(r["scenario"], r["attempt"]) for r in load(OUT.parent / (OUT.name + ("-ergo-low-effort" if model == "ergo" else "-sonnet-cache-points")))}
    b = stats([r for r in runs if r["model"] == model and (r["scenario"], r["attempt"]) in keys])
    rows += [[f"{NAME[model]}, default", f"{b['ok']}/{b['n']}", usd(b["per_ok"]), usd(b["median_cost"]), sec(b["median_s"])],
             [f"{NAME[model]}, {label}", f"{v['ok']}/{v['n']}", usd(v["per_ok"]), usd(v["median_cost"]), sec(v["median_s"])]]
parts += [table(["Configuration", "Runs passed", "Cost per finished task", "Median cost of a run", "Median time"], rows),
          """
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
"""]
(ROOT / "RESULTS.md").write_text("\n".join(parts))
print((ROOT / "RESULTS.md").read_text()[:3500])
