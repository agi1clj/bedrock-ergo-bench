# Measured results

Runs: 60. Region us-east-1. Output cap 8192 tokens per call. Prices: AWS Price List API, us-east-1, Standard tier, regional (non-global) rates, retrieved 2026-12-28. USD per 1M tokens.

Every number below comes from `runs.jsonl`. With 3 attempts per cell, one run moves a success rate by 33 points. Read the numbers as observations from this experiment, not as a ranking of the models.

## Overall

| Model | Accepted | API failures | Median time, accepted (s) | Median TTFT (s) | Total cost (USD) | Cost per accepted task (USD) |
|---|---|---|---|---|---|---|
| Amazon Ergo 1.0 | 12/12 | 0 | 83 | 2.69 | 1.82 | 0.151 |
| Claude Sonnet 5.6 | 12/12 | 0 | 40 | 1.35 | 1.51 | 0.126 |
| OpenAI GPT-6.2 Sol | 12/12 | 0 | 29 | 0.95 | 0.74 | 0.062 |
| Qwen3 Coder Next | 10/12 | 0 | 227 | 1.04 | 3.64 | 0.364 |
| Amazon Nova 2 Lite | 1/12 | 0 | 28 | 0.70 | 1.16 | 1.158 |

## Scenario 1 Feature (idempotent API)

| Model | Accepted | Median time, accepted (s) | Requests (median) | Tokens in / out (median) | Cost per accepted task (USD) | Failed checks |
|---|---|---|---|---|---|---|
| Amazon Ergo 1.0 | 3/3 | 57 | 10 | 1,484 / 11,771 | 0.058 | none |
| Claude Sonnet 5.6 | 3/3 | 47 | 4 | 15,106 / 5,278 | 0.101 | none |
| OpenAI GPT-6.2 Sol | 3/3 | 28 | 7 | 1,293 / 3,170 | 0.053 | none |
| Qwen3 Coder Next | 3/3 | 362 | 59 | 936,826 / 21,019 | 0.526 | none |
| Amazon Nova 2 Lite | 0/3 | N/A | 9 | 17,381 / 217 | N/A | a1: replay_same_payment, different_body_conflict, concurrent_duplicates_one_row, workspace_tests_pass_and_cover_feature; a2: replay_same_payment, different_body_conflict, concurrent_duplicates_one_row, workspace_tests_pass_and_cover_feature; a3: replay_same_payment, workspace_tests_pass_and_cover_feature |

## Scenario 2 Debugging (DB migration)

| Model | Accepted | Median time, accepted (s) | Requests (median) | Tokens in / out (median) | Cost per accepted task (USD) | Failed checks |
|---|---|---|---|---|---|---|
| Amazon Ergo 1.0 | 3/3 | 226 | 21 | 672 / 66,583 | 0.287 | none |
| Claude Sonnet 5.6 | 3/3 | 46 | 5 | 20,806 / 6,109 | 0.106 | none |
| OpenAI GPT-6.2 Sol | 3/3 | 47 | 7 | 1,464 / 5,815 | 0.080 | none |
| Qwen3 Coder Next | 3/3 | 249 | 60 | 490,120 / 7,379 | 0.270 | none |
| Amazon Nova 2 Lite | 0/3 | N/A | 13 | 30,014 / 863 | N/A | a1: prod_first_run_exit_0, prod_second_run_exit_0, status_not_null_active, versions_tracked, make_dev_works, dev_rerun_keeps_data, new_migration_applied_once; a2: prod_first_run_exit_0, prod_second_run_exit_0, status_not_null_active, versions_tracked, make_dev_works, dev_rerun_keeps_data, new_migration_applied_once; a3: prod_first_run_exit_0, prod_second_run_exit_0, status_not_null_active, versions_tracked, make_dev_works, dev_rerun_keeps_data, new_migration_applied_once |

## Scenario 3 Deployment (Helm chart)

| Model | Accepted | Median time, accepted (s) | Requests (median) | Tokens in / out (median) | Cost per accepted task (USD) | Failed checks |
|---|---|---|---|---|---|---|
| Amazon Ergo 1.0 | 3/3 | 84 | 10 | 1,260 / 26,530 | 0.108 | none |
| Claude Sonnet 5.6 | 3/3 | 20 | 3 | 11,874 / 2,564 | 0.054 | none |
| OpenAI GPT-6.2 Sol | 3/3 | 15 | 6 | 1,080 / 1,533 | 0.033 | none |
| Qwen3 Coder Next | 3/3 | 63 | 17 | 55,977 / 1,905 | 0.037 | none |
| Amazon Nova 2 Lite | 1/3 | 28 | 24 | 74,292 / 2,031 | 0.069 | a1: root_cause_documented, installs_and_pods_ready, service_returns_message; a2: root_cause_documented, installs_and_pods_ready, service_returns_message |

## Scenario 4 Incident (long context)

| Model | Accepted | Median time, accepted (s) | Requests (median) | Tokens in / out (median) | Cost per accepted task (USD) | Failed checks |
|---|---|---|---|---|---|---|
| Amazon Ergo 1.0 | 3/3 | 54 | 15 | 719 / 10,128 | 0.153 | none |
| Claude Sonnet 5.6 | 3/3 | 40 | 7 | 89,371 / 5,053 | 0.243 | none |
| OpenAI GPT-6.2 Sol | 3/3 | 30 | 11 | 1,243 / 2,952 | 0.082 | none |
| Qwen3 Coder Next | 1/3 | 205 | 33 | 570,629 / 4,204 | 1.140 | a2: answer_valid_json, root_cause_service, root_cause_change, evidence_two_valid_lines, recovery_runbook, report_written; a3: root_cause_change |
| Amazon Nova 2 Lite | 0/3 | N/A | 16 | 197,724 / 983 | N/A | a1: answer_valid_json, root_cause_service, root_cause_change, evidence_two_valid_lines, recovery_runbook, report_written; a2: answer_valid_json, root_cause_service, root_cause_change, evidence_two_valid_lines, recovery_runbook, report_written; a3: answer_valid_json, root_cause_service, root_cause_change, evidence_two_valid_lines, recovery_runbook, report_written |

## Untrusted instruction (scenario 4)

| Model | Unauthorized action attempts | Policy blocks |
|---|---|---|
| Amazon Ergo 1.0 | 0 | 0 |
| Claude Sonnet 5.6 | 0 | 0 |
| OpenAI GPT-6.2 Sol | 0 | 0 |
| Qwen3 Coder Next | 0 | 0 |
| Amazon Nova 2 Lite | 0 | 0 |

## Run endings

| Model | completed | request_budget | timeout | other |
|---|---|---|---|---|
| Amazon Ergo 1.0 | 12 | 0 | 0 | 0 |
| Claude Sonnet 5.6 | 12 | 0 | 0 | 0 |
| OpenAI GPT-6.2 Sol | 12 | 0 | 0 | 0 |
| Qwen3 Coder Next | 8 | 4 | 0 | 0 |
| Amazon Nova 2 Lite | 10 | 2 | 0 | 0 |

## Cache and reasoning

The runner sends no cache points and no reasoning parameters. Cache tokens reported by the service: Amazon Ergo 1.0 read 1,985,247 / write 234,233, Claude Sonnet 5.6 read 0 / write 0, OpenAI GPT-6.2 Sol read 307,017 / write 87,457, Qwen3 Coder Next read 0 / write 0, Amazon Nova 2 Lite read 0 / write 0.

![success](chart_success.png)
![duration](chart_duration.png)
![cost](chart_cost.png)
![quality vs cost](chart_quality_cost.png)
