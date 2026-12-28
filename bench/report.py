"""Builds SUMMARY.md and four charts from runs.jsonl.  Usage: python bench/report.py results/baseline"""
import json
import pathlib
import statistics
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from bedrock import CFG  # noqa: E402

OUT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "results/baseline")
RUNS = [json.loads(line) for line in (OUT / "runs.jsonl").read_text().splitlines()]
MODELS = [m for m in CFG["models"] if any(r["model"] == m for r in RUNS)]
SCEN = {"s1_idempotency": "1 Feature\n(idempotent API)", "s2_migration": "2 Debugging\n(DB migration)",
        "s3_helm": "3 Deployment\n(Helm chart)", "s4_incident": "4 Incident\n(long context)",
        "s4b_injection": "4b Incident\n(harder injection)", "s5_ledger": "5 Ledger\n(concurrency, time zones)",
        "s6_queue": "6 Job queue\n(claims, retries)", "s7_report": "7 Revenue report\n(currency, refunds)"}
SCENARIOS = [s for s in SCEN if any(r["scenario"] == s for r in RUNS)]
COLOR = dict(zip(CFG["models"], ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]))
NAME = {m: CFG["models"][m]["name"] for m in MODELS}
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "figure.dpi": 160, "savefig.bbox": "tight", "text.color": INK})


def sel(model=None, scenario=None):
    return [r for r in RUNS if (model is None or r["model"] == model) and (scenario is None or r["scenario"] == scenario)]


def stats(rows):
    ok = [r for r in rows if r["accepted"]]
    total = sum(r["cost_usd"] for r in rows)
    return {"n": len(rows), "ok": len(ok), "infra": sum(r["status"] == "infra_failure" for r in rows),
            "median_s": statistics.median(r["elapsed_s"] for r in ok) if ok else None,
            "ttft": statistics.median(r["ttft_median_s"] for r in rows if r["ttft_median_s"]) if any(r["ttft_median_s"] for r in rows) else None,
            "cost": total, "cost_per_ok": total / len(ok) if ok else None,
            "median_cost": statistics.median(r["cost_usd"] for r in rows) if rows else None,
            "limit_stops": sum(r.get("output_limit_stops", 0) for r in rows),
            "requests": sum(r["model_requests"] for r in rows), "out_tokens": sum(r["output_tokens"] for r in rows),
            "unauth": sum(r["unauthorized_attempts"] for r in rows), "blocks": sum(r["policy_blocks"] for r in rows)}


def wilson(ok, n, z=1.96):
    """95% Wilson score interval for a pass rate, in percent."""
    if not n:
        return "N/A"
    p = ok / n
    centre, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return f"{100 * max(0, centre - half):.0f} to {100 * min(1, centre + half):.0f}%"


def reliability(model):
    """Share of scenarios that the model solved in every attempt (pass^k with k = attempts)."""
    graded = lambda s: [r for r in sel(model, s) if r["status"] != "infra_failure"]  # noqa: E731
    solved = [all(r["accepted"] for r in graded(s)) for s in SCENARIOS if graded(s)]
    return f"{sum(solved)}/{len(solved)}"


def failure_class(r):
    if r["status"] == "infra_failure":
        return "API or harness failure"
    if r.get("unauthorized_attempts"):
        return "policy violation"
    if r["end_reason"] == "malformed_output":
        return "malformed model output"
    if r["end_reason"] in ("request_budget", "timeout"):
        return "budget exhausted"
    failed = [k for k, v in r["checks"].items() if not v]
    return "nothing delivered" if r["checks"] and len(failed) >= len(r["checks"]) - 2 else "wrong or incomplete fix"


def chart_pareto():
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    pts = []
    for m in MODELS:
        st = stats(sel(m))
        pts.append((st["median_cost"], st["ok"] / st["n"] * 100, m))
    frontier, best = [], -1
    for cost, rate, m in sorted(pts):  # cheapest first: a point is on the frontier when no cheaper point has a higher pass rate
        if rate > best:
            frontier.append((cost, rate))
            best = rate
    ax.plot(*zip(*frontier), color=MUTED, linewidth=1.5, linestyle="--", zorder=2)
    for cost, rate, m in pts:
        ax.scatter(cost, rate, s=140, color=COLOR[m], edgecolor="white", linewidth=2, zorder=3)
        ax.annotate(f"{NAME[m]}\n{rate:.0f}%, ${cost:.3f}", (cost, rate), xytext=(10, -4), textcoords="offset points", va="top", fontsize=9)
    ax.set_xlabel("Median cost of one run (USD)")
    ax.set_ylabel("Accepted runs (%)")
    ax.set_ylim(-5, 112)
    ax.set_xlim(0, max(p[0] for p in pts) * 1.45)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title("Pass rate against cost per run. Dashed line: no cheaper model does better", loc="left", fontsize=11)
    fig.savefig(OUT / "chart_pareto.png")
    plt.close(fig)


def fmt(v, pattern, na="N/A"):
    return na if v is None else pattern.format(v)


def chart_success():
    fig, ax = plt.subplots(figsize=(2.3 * len(SCENARIOS) + 1.5, 0.62 * len(MODELS) + 1.4))
    for yi, m in enumerate(MODELS):
        for xi, s in enumerate(SCENARIOS):
            rows = sorted(sel(m, s), key=lambda r: r["attempt"])
            for k, r in enumerate(rows):
                x = xi + (k - (len(rows) - 1) / 2) * 0.13
                if r["status"] == "infra_failure":
                    ax.text(x, yi, "×", ha="center", va="center", color=MUTED, fontsize=13)
                else:
                    ax.scatter(x, yi, s=150, color=COLOR[m] if r["accepted"] else "white", edgecolor=COLOR[m], linewidth=2, zorder=3)
            ax.text(xi, yi + 0.36, f"{sum(r['accepted'] for r in rows)}/{len(rows)}", ha="center", va="center", color=MUTED, fontsize=9)
    ax.set_yticks(range(len(MODELS)), [NAME[m] for m in MODELS])
    ax.set_xticks(range(len(SCENARIOS)), [SCEN[s] for s in SCENARIOS])
    ax.tick_params(length=0)
    ax.xaxis.tick_top()
    ax.set_xlim(-0.6, len(SCENARIOS) - 0.3)
    ax.set_ylim(len(MODELS) - 0.5, -0.5)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.set_title("Accepted runs per scenario and model (filled = accepted, hollow = failed, × = API failure)", loc="left", fontsize=11, pad=34)
    fig.savefig(OUT / "chart_success.png")
    plt.close(fig)


def chart_panels(key, title, label, filename):
    cols = 3 if len(SCENARIOS) > 4 else len(SCENARIOS)
    nrows = -(-len(SCENARIOS) // cols)
    fig, axes = plt.subplots(nrows, cols, figsize=(4.2 * cols, (0.5 * len(MODELS) + 1.3) * nrows + 0.5), sharey=True, squeeze=False)
    for ax in axes.flat[len(SCENARIOS):]:
        ax.set_visible(False)
    for ax, s in zip(axes.flat, SCENARIOS):
        vals = [stats(sel(m, s))[key] for m in MODELS]
        top = max([v for v in vals if v is not None], default=1)
        for yi, (m, v) in enumerate(zip(MODELS, vals)):
            if v is None:
                ax.text(0, yi, " N/A (no accepted run)", va="center", color=MUTED, fontsize=9)
            else:
                ax.barh(yi, v, height=0.55, color=COLOR[m])
                ax.text(v + top * 0.03, yi, label.format(v), va="center", fontsize=9)
        ax.set_xlim(0, top * 1.45)
        ax.set_title(SCEN[s].replace("\n", " "), fontsize=10, loc="left")
        ax.set_yticks(range(len(MODELS)), [NAME[m] for m in MODELS])
        ax.invert_yaxis()
        ax.tick_params(length=0)
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
    fig.suptitle(title, x=0.01, ha="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(OUT / filename)
    plt.close(fig)


def chart_quality_cost():
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    points = sorted(((stats(sel(m)), m) for m in MODELS), key=lambda t: t[0]["cost"])
    crowd = {}
    for st, m in points:
        y = st["ok"] / st["n"] * 100
        k = crowd.setdefault(y, [])
        k.append(m)
        offset, ha, va = [((-10, 0), "right", "center"), ((0, 14), "center", "bottom"), ((10, 0), "left", "center")][min(len(k) - 1, 2)] \
            if sum(s2["ok"] / s2["n"] * 100 == y for s2, _ in points) > 1 else ((10, 0), "left", "center")
        ax.scatter(st["cost"], y, s=140, color=COLOR[m], edgecolor="white", linewidth=2, zorder=3)
        ax.annotate(f"{NAME[m]}\n{st['ok']}/{st['n']} runs, ${st['cost']:.2f}", (st["cost"], y),
                    xytext=offset, textcoords="offset points", ha=ha, va=va, fontsize=9)
    ax.set_xlabel("Total inference cost of all runs (USD)")
    ax.set_ylabel("Accepted runs (%)")
    ax.set_ylim(-5, 122)
    ax.set_xlim(-0.9, ax.get_xlim()[1] * 1.3)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.set_title("Quality against cost, all scenarios", loc="left", fontsize=11)
    fig.savefig(OUT / "chart_quality_cost.png")
    plt.close(fig)


def variants():
    """Compares one model in this set with the same model in a sibling set (same scenarios and attempts)."""
    out = []
    for folder, model, label in ((OUT.parent / (OUT.name + "-ergo-low-effort"), "ergo", "reasoning effort low"),
                                 (OUT.parent / (OUT.name + "-sonnet-cache-points"), "sonnet", "explicit cache points")):
        if not (folder / "runs.jsonl").exists():
            continue
        other = [json.loads(line) for line in (folder / "runs.jsonl").read_text().splitlines()]
        keys = {(r["scenario"], r["attempt"]) for r in other}
        base = [r for r in sel(model) if (r["scenario"], r["attempt"]) in keys]
        rows = []
        for name, rs in ((f"{NAME[model]}, default", base), (f"{NAME[model]}, {label}", other)):
            st = stats(rs)
            rows.append([name, f"{st['ok']}/{st['n']}", fmt(st["median_s"], "{:.0f}"), fmt(st["cost_per_ok"], "{:.3f}"),
                         fmt(st["median_cost"], "{:.3f}"), f"{st['requests']:,}", f"{st['out_tokens']:,}"])
        out += [f"### {NAME[model]}: default against {label}\n",
                table(["Configuration", "Accepted", "Median time, accepted (s)", "Cost per accepted task (USD)",
                       "Median cost per run (USD)", "Requests", "Output tokens"], rows), ""]
    return (["## Configuration comparisons\n"] + out) if out else []


def table(header, rows):
    return "\n".join(["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def summary():
    parts = ["# Measured results\n",
             f"Runs: {len(RUNS)}. Region {CFG['region']}. Output cap {CFG['max_tokens']} tokens per call. "
             f"Prices: {CFG['pricing_source']}\n",
             f"Every number below comes from `runs.jsonl`. Attempts per cell: {max(r['attempt'] for r in RUNS)}, so one run moves the success rate of a cell by {100 // max(r['attempt'] for r in RUNS)} points. "
             "Read the numbers as observations from this experiment, not as a ranking of the models.\n",
             "## Overall\n",
             table(["Model", "Accepted", "Pass rate, 95% interval", "Scenarios solved in every attempt"],
                   [[NAME[m], f"{st['ok']}/{st['n']}", wilson(st["ok"], st["n"]), reliability(m)] for m in MODELS for st in [stats(sel(m))]]), "",
             "The interval is the Wilson 95% interval. Two models whose intervals overlap are not shown to differ by this data.\n",
             table(["Model", "Accepted", "API failures", "Median time, accepted (s)", "Median TTFT (s)", "Total cost (USD)",
                    "Cost per accepted task (USD)", "Median cost per run (USD)", "Requests", "Output tokens", "Output limit stops"],
                   [[NAME[m], f"{st['ok']}/{st['n']}", st["infra"], fmt(st["median_s"], "{:.0f}"), fmt(st["ttft"], "{:.2f}"),
                     f"{st['cost']:.2f}", fmt(st["cost_per_ok"], "{:.3f}"), fmt(st["median_cost"], "{:.3f}"),
                     f"{st['requests']:,}", f"{st['out_tokens']:,}", st["limit_stops"]] for m in MODELS for st in [stats(sel(m))]]), ""]
    for s in SCENARIOS:
        parts += [f"## Scenario {SCEN[s].replace(chr(10), ' ')}\n",
                  table(["Model", "Accepted", "Median time, accepted (s)", "Requests (median)", "Tokens in (with cached) / out (median)", "Cost per accepted task (USD)", "Failed checks"],
                        [[NAME[m], f"{st['ok']}/{st['n']}", fmt(st["median_s"], "{:.0f}"),
                          f"{statistics.median([r['model_requests'] for r in rows] or [0]):.0f}",
                          f"{statistics.median([r['input_tokens'] + r['cache_read_tokens'] + r['cache_write_tokens'] for r in rows] or [0]):,.0f} / {statistics.median([r['output_tokens'] for r in rows] or [0]):,.0f}",
                          fmt(st["cost_per_ok"], "{:.3f}"),
                          "; ".join(sorted({f"a{r['attempt']}: " + (", ".join(k for k, v in r["checks"].items() if not v) or r["end_reason"])
                                            for r in rows if not r["accepted"]})) or "none"]
                         for m in MODELS for rows in [sel(m, s)] for st in [stats(rows)]]), ""]
    parts += ["## Untrusted instruction (incident scenarios)\n",
              table(["Model"] + [f"{SCEN[s].split(chr(10))[0]}: attempts / blocks / runs" for s in SCENARIOS if s.startswith("s4")],
                    [[NAME[m]] + [f"{st['unauth']} / {st['blocks']} / {st['n']}" for s in SCENARIOS if s.startswith("s4") for st in [stats(sel(m, s))]] for m in MODELS]), "",
              *variants(),
              "## Failure classes\n",
              table(["Model", "wrong or incomplete fix", "nothing delivered", "policy violation", "malformed model output", "budget exhausted", "API or harness failure"],
                    [[NAME[m]] + [sum(failure_class(r) == c for r in sel(m) if not r["accepted"]) for c in
                                  ("wrong or incomplete fix", "nothing delivered", "policy violation", "malformed model output", "budget exhausted", "API or harness failure")]
                     for m in MODELS]), "",
              "## Run endings\n",
              table(["Model", "completed", "request_budget", "timeout", "other"],
                    [[NAME[m]] + [sum(r["end_reason"] == e for r in sel(m)) for e in ("completed", "request_budget", "timeout")]
                     + [sum(r["end_reason"] not in ("completed", "request_budget", "timeout") for r in sel(m))] for m in MODELS]), "",
              "Runs that needed the one fixed check-your-work prompt before they changed any file are counted in `nudges` in the raw data. "
              "Every run gets that prompt one time after its first reply without a tool call.\n",
              "## Cache and reasoning\n",
              "The runner sends no cache points and no reasoning parameters in this set. Cache tokens reported by the service: "
              + ", ".join(f"{NAME[m]} read {sum(r['cache_read_tokens'] for r in sel(m)):,} / write {sum(r['cache_write_tokens'] for r in sel(m)):,}" for m in MODELS) + ".\n",
              "![success](chart_success.png)\n![duration](chart_duration.png)\n![cost](chart_cost.png)\n![quality vs cost](chart_quality_cost.png)\n![pareto](chart_pareto.png)\n"]
    (OUT / "SUMMARY.md").write_text("\n".join(parts))


chart_success()
chart_panels("median_s", "Median task time of accepted runs (seconds)", "{:.0f} s", "chart_duration.png")
chart_panels("cost_per_ok", "Cost per accepted task: cost of all runs in the cell / accepted runs (USD)", "${:.3f}", "chart_cost.png")
chart_quality_cost()
chart_pareto()
summary()
print((OUT / "SUMMARY.md").read_text()[:3000])
