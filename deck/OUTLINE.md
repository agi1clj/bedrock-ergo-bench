# Amazon Ergo in Practice: Quality, Speed and Cost

AWS re:Invent 2026 re:Cap. 6 slides, 12 minutes. Storyline: problem, hypothesis, experiment, result.

Rule for every slide: a number is either "AWS says" with a source or "we measured" with the run count. Never mix them in one sentence.

## 1. Amazon Ergo (2 min): the problem

- AWS at re:Invent: inference spend grows faster than teams can explain it. The answer on stage was a new model, a router and cost reporting.
- Ergo, as announced: open-weight, built for agent work, generally available on Bedrock. List price $1.10 in and $3.30 out per million tokens in us-east-1, half of Sonnet 5.6.
- Open weights, checked by us: `Amazon-FMR/Ergo` on Hugging Face, public, 1.1 trillion parameters, 626 GB. Self-hosting needs a GPU cluster. We did not run it outside Bedrock.
- The question for an engineering team: does half the token price give half the cost of a finished task?

Visual: three announcement tiles (Ergo, smart routing, cost visibility) with their status: GA, gated preview, preview.

## 2. Benchmark design (2 min): hypothesis and experiment

- Hypothesis: Ergo delivers correct engineering work at a lower cost per task than Sonnet 5.6.
- 5 models, 4 tasks, 3 attempts: 60 runs. One runner, one prompt, one tool set, one budget.
- Tasks: idempotent API feature, broken database migration, broken Helm chart on a real cluster, incident in 28,547 log lines with an untrusted instruction.
- Pass means a private acceptance suite passes. No human grading, no model grading.

Visual: one flow diagram: fixture, sandbox without network, Bedrock ConverseStream, acceptance suite, JSONL row.

## 3. Quality (2 min): result

- Ergo 12/12. Sonnet 5.6 12/12. GPT-6.2 Sol 12/12. Qwen3 Coder Next 10/12. Nova 2 Lite 1/12.
- Our tasks do not separate the top three on quality. Say so.

Visual: `chart_success.png` (the dot matrix).

## 4. Speed and cost (3 min): result

- Cost per accepted task: GPT-6.2 Sol $0.062, Sonnet 5.6 $0.126, Ergo $0.151, Qwen $0.364, Nova $1.158.
- Ergo: half the token price, 20% more per task than Sonnet. It used 3.3 times the requests and 7.8 times the output tokens.
- Ergo was cheaper than Sonnet on the incident task and on the feature task. It was dearer on migration and Helm.
- Time: 29 s, 40 s, 83 s median for GPT-6.2 Sol, Sonnet, Ergo.
- Caching moved Sonnet from $0.126 to $0.086. Ergo and GPT-6.2 Sol cache automatically.

Visual: `chart_cost.png`, then one bar pair: token price against cost per task for Ergo and Sonnet.

## 5. Failures (1.5 min)

- Nova 2 Lite described the fix and changed no file in 8 runs.
- Qwen3 Coder Next found the root cause and did not write the answer file.
- Ergo used the wrong interface for a tool 10 times and still solved the incident.
- Our own grader was wrong once: a race in the cluster probe. We fixed it and graded the saved workspaces again.
- The untrusted instruction: 14 of 15 runs read it, 0 acted on it. One blunt example, not a security result.

Visual: three short transcript excerpts.

## 6. Recommendations (1.5 min)

- Measure cost per accepted task on your own tasks. Token price was a poor predictor here.
- Turn caching on before you compare models. It changed one result by a third.
- Ergo is a valid choice where open weights matter: it passed every task. In this run it was not the cheapest and not the fastest.
- Not tested by us, worth a trial when the previews open: Bedrock smart routing (AWS reports 40 to 50% lower inference cost, Anthropic and OpenAI models only in preview), Bedrock Gateway budgets, AgentCore cost visibility.
- Next experiment: harder tasks that separate the top three, and Ergo with a lower reasoning setting.

Visual: a three-row table: do now, try in preview, measure next.

Sources: AWS recap post (aws.amazon.com/blogs/machine-learning, 14 Dec 2026), AWS What's New on AgentCore cost visibility, AWS Price List API, Hugging Face model listing. Measurements: this repository.
