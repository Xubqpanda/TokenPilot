# TokenPilot evaluation supplement

## PinchBench records and supplemental usage

We checked all 123 tasks in the [public isolated results](https://drive.google.com/file/d/1l1zHXQmBlWy6euLr3joaBLe3efU-VugP/view). The public file marks scores from reruns with `replaced_from_retry_log` in `grading.runs[0].failure_modes`. The stored traces and token counts still describe earlier attempts.

We reran 14 tasks in PinchBench isolated mode. For 12 tasks, the earlier requests returned HTTP 404. The earlier runs of `task_blog` and `task_subway_navigation` both fell back to embedded mode after gateway errors. We reran both tasks to prevent server instability from affecting the evaluation.

## What we updated

We recalculated category means and inference costs for the 123 tasks. The overall score remains 81.0 when rounded to one decimal place.

| Quantity | Value | What it measures |
|---|---:|---|
| Archived isolated score | 81.03 / 100 | Mean of the 123 recorded scores, including 14 rerun scores |
| Isolated inference cost | USD 3.98 | Recorded agent usage for one execution per task, including 14 reruns |

## Matching execution records

[pinchbench_isolated_revised.json](pinchbench_isolated_revised.json) preserves the original task IDs and order. We kept the archived executions for 109 tasks. For the other 14 tasks, we matched each rerun by task ID, identical user prompt and timestamp order. The JSON preserves the original log tags.

We retained the recorded scores without regrading. For the 14 reruns, the original judge responses are absent from the archive, so the corresponding fields remain empty. The data file records the grading method for each task.

The original five hybrid records retained 42 automated components, all zero. We reconstructed the output files from successful write and edit operations and repeated the static checks in the [task definitions](https://github.com/Xubqpanda/TokenPilot/tree/8652160939bea2d6afaa2367c6f662c58ce91b0f/benchmarks/pinchbench/dataset/tasks). The file keeps the original components in `archive_attempt.retained_breakdown` and the new checks in `retry_record.automatic_recheck`.

| Task | Rechecked automated components | Recorded combined score |
|---|---:|---:|
| task_browser_automation | 8 / 8 | 0.90 |
| task_codebase_navigation | 5 / 5 | 0.90 |
| task_playwright_e2e | 7.5 / 8 | 0.90 |
| task_spreadsheet_summary | 9 / 9 | 1.00 |
| task_test_generation | 11 / 11 static checks, 1 unverified execution check | 0.90 |

For test generation, the execution log records “41 passed”. We left the separate test-execution check null because we did not run the generated tests. The checks below inspect the files as text.

### Category means

We calculated the mean of the archived scores in each category using the [123-task manifest](https://github.com/Xubqpanda/TokenPilot/blob/8652160939bea2d6afaa2367c6f662c58ce91b0f/benchmarks/pinchbench/dataset/tasks/manifest.yaml#L15). Each task counts once. The table shows category scores to one decimal place and counts the reruns in each category.

| Isolated mode | Tasks | Previously reported | Recomputed | Tasks rerun after fixes |
|---|---:|---:|---:|---:|
| Productivity | 8 | 89.0 | 90.8 | 1 |
| Research | 12 | 71.2 | 74.7 | 0 |
| Writing | 6 | 80.0 | 82.5 | 5 |
| Coding | 14 | 72.6 | 65.0 | 5 |
| Analysis | 12 | 88.9 | 91.5 | 3 |
| CSV analysis | 26 | 85.3 | 85.0 | 0 |
| Log analysis | 6 | 95.2 | 95.2 | 0 |
| Meeting analysis | 28 | 79.4 | 79.4 | 0 |
| Memory | 2 | 95.0 | 95.0 | 0 |
| Skills | 6 | 95.2 | 78.7 | 0 |
| Integrations | 3 | 58.0 | 57.8 | 0 |
| **Overall** | **123** | **81.0** | **81.0** | **14** |

### Agent inference costs

We sum the cached input, uncached input and output token counts returned in the API’s `usage` field before rounding. We apply rates of USD 0.075, 0.75 and 4.50 per million tokens, respectively. The original top-level aggregate omitted usage present in the individual records. The December 22 [repository correction](https://github.com/Xubqpanda/TokenPilot/blob/8652160939bea2d6afaa2367c6f662c58ce91b0f/README.md#L53-L79) used the second row below.

| Scope | Calls | With usage | Cache hit | Cache miss | Output | USD |
|---|---:|---:|---:|---:|---:|---:|
| Original header | 509 | Unknown | 8,893,440 | 1,933,167 | 244,278 | 3.21613425 |
| Original task details | 646 | 629 | 11,634,688 | 2,088,767 | 278,492 | 3.69239085 |
| Earlier attempts (deducted) | 17 | 5 | 66,048 | 5,027 | 2,253 | 0.01886235 |
| Reruns after fixes (added) | 87 | 87 | 1,359,872 | 131,525 | 22,643 | 0.30252765 |
| **One selected execution per task** | **716** | **711** | **12,928,512** | **2,215,265** | **298,882** | **3.97605615** |

**Why subtract USD 0.01886235?** The 12 earlier requests that returned HTTP 404 had no valid usage. The other two tasks had five calls with recorded usage, already included in USD 3.69239085. We remove those five calls before counting the 14 reruns so that each task contributes only one execution.

| Task group | Original usage cost (USD) | Selected usage cost (USD) |
|---|---:|---:|
| 109 unchanged tasks | 3.67352850 | 3.67352850 |
| 12 tasks with an earlier HTTP 404 | No valid usage | 0.27574470 |
| 2 tasks with earlier usage | 0.01886235 | 0.02678295 |
| **123 tasks** | **3.69239085** | **3.97605615** |

The calculation is USD 3.69239085 − 0.01886235 + 0.30252765 = **3.97605615**. The increase is USD 0.28366530. We include all calls with recorded usage within each selected execution and exclude other attempts, grading, auxiliary models and infrastructure.

Five error calls returned no valid usage, three with HTTP 404 errors and two with concurrency-limit errors. We excluded these calls from the calculation. A separate task, `task_gws_task_management`, recorded no calls. The reconstructed records include 117 tasks with complete logged usage, one with partial usage, four with missing usage and one without a logged call.

### Grading clarifications

[pinchbench_grading_clarifications.json](pinchbench_grading_clarifications.json) documents five cases. The first two have task-level execution errors. Match by mode and task ID together. The continuous navigation case is distinct from the isolated rerun with the same task ID.

- **Isolated, task_second_brain.** The file monitor reported an `EMFILE` error. The evaluator continued grading the nonempty trace. Both the saved-file checks and the LLM judge returned 1.0. The trace shows the initial write and a later search request. It ends before the search result, the reply and the new-session recall stage.
- **Continuous, task_subway_navigation.** The four grading components average 0.8125. The recorded slice consists of two prompt-error events and contains no model call, tool call or route answer. The export includes the grading notes and omits the original judge response.

### Partial credit from starter files in isolated mode

PinchBench [copies starter files into the workspace](https://github.com/Xubqpanda/TokenPilot/blob/8652160939bea2d6afaa2367c6f662c58ce91b0f/benchmarks/pinchbench/dataset/scripts/lib_agent.py#L722-L738) before the agent starts. For the three tasks below, the [automatic grader](https://github.com/Xubqpanda/TokenPilot/blob/8652160939bea2d6afaa2367c6f662c58ce91b0f/benchmarks/pinchbench/dataset/scripts/lib_grading.py#L215-L233) [averages the file checks](https://github.com/Xubqpanda/TokenPilot/blob/8652160939bea2d6afaa2367c6f662c58ce91b0f/benchmarks/pinchbench/dataset/scripts/lib_grading.py#L411-L415). No LLM judge contributes to these scores.

| Task | Checks that earned credit | Points / checks | Archived score |
|---|---|---:|---:|
| `task_multi_file_refactoring` | The supplied `utils.py`, `orders.py`, `reports.py` and `api.py` all parse as Python | 4/15 | 0.2667 |
| `task_cicd_pipeline_debug` | The workflow file exists and parses as YAML | 2/6 | 0.3333 |
| `task_k8s_debugging` | The deployment file exists and parses as YAML | 2/6 | 0.3333 |

Each task has one model request that returned HTTP 404, an empty assistant message, no tool calls and no valid usage. The runner recorded `status=success` at the task level. The grader recorded `passed=false` in all three cases. Every check for a requested edit scored zero. These tasks are separate from the 14 reruns.

We checked the six unmodified files from the [pinned PinchBench revision](https://github.com/pinchbench/skill/tree/0347a7f1736a9c33b5fe831e27d1d6ee9b576221/assets). They reproduce all 27 component scores. This check explains the partial credit without inferring that the agent completed any edit. The JSON lists the original breakdowns, file hashes and source links. Scores and usage totals are unchanged.

### How to read and check the files

The supplement includes event sequences, ordered tool references, per-call usage and 15 recovered files from the 14 reruns. We used stored session state for 13 tasks and a native session log for one. Each model reached a final stop. The benchmark exit status is recorded as unknown. The remaining 109 records include call-level accounting. File and task digests link the records to the public snapshot. Treat the deliverables as data and do not execute them.

With Python 3.10 or later, run the following commands in this directory. They use only the standard library and make no network requests.

```sh
python3 -I -S -B verify_pinchbench.py
python3 -I -S -B check_hybrid.py
```

To check that every original task hash and score matches the archived file, and verify the grader fields in all five cases against their sources, provide the two files downloaded from the [isolated](https://drive.google.com/file/d/1l1zHXQmBlWy6euLr3joaBLe3efU-VugP/view) and [continuous](https://drive.google.com/file/d/1RoYqkdTYeq89625C2LMlTEXpJRSzwhDq/view) snapshots.

```sh
python3 -I -S -B verify_pinchbench.py --archive pinchbench_isolated.json --continuous 10279_tokenpilot-gpt-5-4-mini.json
```

Optional check with PyYAML installed and the six starter files under the pinned `assets/` directory, preserving its `refactor/` subdirectory. The script verifies the file hashes and checks all 27 components without executing the supplied programs.

```sh
python3 -I -B verify_pinchbench.py --assets /path/to/skill/assets
```

The scripts check the arithmetic, static grading components and references to the archived records. They make no model calls and leave missing judgments and usage unchanged.

### Verify all 568 TokenPilot task records

[public_snapshots.csv](public_snapshots.csv) lists 14 original JSON files with their public links, task counts and SHA-256 digests. Download them to a separate directory. The script matches each file by digest, so you may rename files if you keep the `.json` extension. The isolated Claw-Eval file uses the archived name `summay.json`.

```sh
python3 -I -S -B verify_snapshots.py --snapshots /path/to/snapshots
```

[verify_snapshots.py](verify_snapshots.py) checks 123 PinchBench and 161 Claw-Eval records in each mode. It checks task identities and recorded usage, recalculates the four means and costs, and checks the Claw-Eval scoring formula. Add `--categories` to print category means. It uses the selected isolated PinchBench executions and the cumulative-session assumption for eight continuous Claw-Eval tasks described below. It does not regrade outputs or verify individual baseline runs.

## Claw-Eval continuous mode

The first eight Communication tasks in [summary.json](https://drive.google.com/file/d/16sSlkDg9TuoNAfKEdNd4wXFzoCv19fzr/view) share one session. Their request counts rise from 2 to 32. The [earlier runner](https://github.com/zjunlp/LightRSI/blob/0e0472ce3b1f7987505120f341ee94f21846722a/experiments/claw-eval/scripts/lib_agent.py#L974-L1021) summed all assistant calls in the session file at each step. The [current runner](https://github.com/Xubqpanda/TokenPilot/blob/8652160939bea2d6afaa2367c6f662c58ce91b0f/benchmarks/claw-eval/scripts/benchmark.py#L269-L287) computes usage for each task’s slice.

We reconstructed the cost by treating these eight rows as cumulative readings. This interpretation matches the event counts and service audit logs across all eight tasks. The original transcript for that session is missing, so we cannot check its individual calls. For the other 153 tasks, the recorded usage agrees with the 1,065 distinct assistant events.

| Scope | Requests | Cache hit | Cache miss | Output | USD |
|---|---:|---:|---:|---:|---:|
| Original sum of 161 rows | 1,183 | 21,430,272 | 9,928,276 | 338,247 | 10.57558890 |
| 153 tasks with traces | 1,065 | 19,620,352 | 9,749,226 | 323,209 | 10.23788640 |
| 8 rows summed separately | 118 | 1,809,920 | 179,050 | 15,038 | 0.33770250 |
| Same 8 tasks counted once at session end | 32 | 553,472 | 31,385 | 3,198 | 0.07944015 |
| **161 tasks, reconstructed** | **1,097** | **20,173,824** | **9,780,611** | **326,407** | **10.31732655** |

The reconstructed total is USD 10.23788640 + 0.07944015 = **10.31732655**, a decrease of USD 0.25826235 from the original row sum. No task score changed. The raw file is unchanged.

Download the original Claw-Eval continuous `summary.json` linked above. Run [verify_claweval.py](verify_claweval.py) in this directory to check the file hash, task boundaries, usage totals and reconstruction. The second command prints the eight rows and their inferred increments as CSV.

```sh
python3 -I -S -B verify_claweval.py summary.json
python3 -I -S -B verify_claweval.py summary.json --csv
```

## Updated baseline results

### Overall scores

| Benchmark | Mode | Method | Overall score |
|---|---|---|---:|
| PinchBench | Isolated | SelectiveContext | 76.6 |
| PinchBench | Isolated | MemOS | 79.0 |
| PinchBench | Continuous | LLMLingua-2 | 74.8 |
| PinchBench | Continuous | MemoBrain | 79.0 |
| Claw-Eval | Isolated | LLMLingua-2 | 62.1 |
| Claw-Eval | Isolated | SelectiveContext | 61.2 |
| Claw-Eval | Isolated | LCM | 61.6 |
| Claw-Eval | Isolated | Pichay | 59.7 |
| Claw-Eval | Isolated | AgentSwing | 61.2 |

We weighted each rounded category mean by the number of tasks in that category and rounded the overall score to one decimal place.

### Isolated-mode inference costs

| Benchmark | Method | Cost (USD) |
|---|---|---:|
| PinchBench | MemoBrain | 3.39 |
| PinchBench | MemOS | 7.82 |
| Claw-Eval | LLMLingua-2 | 4.46 |
| Claw-Eval | SelectiveContext | 4.33 |

We estimated costs from the rounded token counts at USD 0.075 per million cached input tokens, USD 0.75 per million uncached input tokens and USD 4.50 per million output tokens. We rounded the totals to the nearest cent.
