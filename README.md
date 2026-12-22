# TokenPilot Experiments

Benchmark tasks, runners, and analysis for TokenPilot, a cache-efficient context management system for long-running LLM agents.

This repository contains experiment code only. The runtime and plugin source remain in [LightRSI](https://github.com/zjunlp/LightRSI).

## Layout

```text
benchmarks/
├── pinchbench/       # PinchBench tasks, runners, graders, and analysis
└── claw-eval/        # Claw-Eval tasks, runners, vendored services, plugins
profiles/
├── pinchbench/
└── claw-eval/        # baseline/TokenPilot x isolated/continuous defaults
runtime/              # local LightRSI development-runtime bridge
```

Each benchmark has the same two method families and two session modes:

| Method | Meaning |
| :-- | :-- |
| `baseline` | OpenClaw without the TokenPilot runtime features |
| `tokenpilot` | OpenClaw with the TokenPilot runtime/plugin enabled |

| Session mode | Meaning |
| :-- | :-- |
| `isolated` | Each task starts from a fresh session |
| `continuous` | Tasks run through a shared continuing session |

## Data and TokenPilot Results

Benchmark assets and TokenPilot experiment records are available on Google Drive:

- [Shared folder](https://drive.google.com/drive/folders/1AeMW693aMhyBKscUDbaxnrXfvE8aSBXg)
- [Benchmark data](https://drive.google.com/drive/folders/1UvKMp4QwdLg2Ge4Me83tYAQ8FKs_P2zZ)
- [TokenPilot results](https://drive.google.com/drive/folders/1xKAidAzAEp30vtO3CvaH8hV2PqaiYfSR)

The results folder contains TokenPilot records for PinchBench and Claw-Eval under both `isolated` and `continuous` modes:

```text
result/
├── claw-eval/
│   ├── isolated/tokenpilot/
│   └── continuous/tokenpilot/
└── pinchbench/
    ├── isolated/tokenpilot/
    └── continuous/tokenpilot/
```

The JSON files contain per-task results and recorded usage; transcript and call-level fields vary by file. See the benchmark READMEs below for setup and execution instructions.

## Resource Usage Correction

We identified an aggregation error in the PinchBench isolated results.
The recorded cost is corrected from $3.22 to $3.69.

For Claw-Eval continuous, eight tasks lack raw transcripts.
Excluding these tasks, the verifiable subset costs $10.24; the paper reports $10.58 for all tasks.

For Claw-Eval isolated, output usage is corrected from 0.239M to 0.238M; the cost remains $2.27.

Please use the following resource statistics instead of the corresponding paper entries.
Missing records are excluded, not treated as zero consumption.
Original logs are retained unchanged.

### Updated TokenPilot Resource Statistics

Tokens are reported in millions.
Costs use the paper's pricing.

| Benchmark | Mode | Cache Hit (M) | Cache Miss (M) | Output (M) | Cost ($) | Coverage |
|---|---|---:|---:|---:|---:|---|
| PinchBench | Isolated | 11.635 | 2.089 | 0.278 | 3.69 | Available usage; incomplete |
| PinchBench | Continuous | 8.551 | 1.549 | 0.219 | 2.79 | Recorded usage |
| Claw-Eval | Isolated | 4.436 | 1.154 | 0.238 | 2.27 | 161 tasks |
| Claw-Eval | Continuous | 19.620 | 9.749 | 0.323 | 10.24 | 153/161 tasks |

Incomplete coverage figures are not full-run costs and should not be directly compared with full-coverage results.

## Development Setup

The current development workflow uses a local LightRSI checkout rather than an npm package. Set the runtime explicitly:

```bash
export TOKENPILOT_RUNTIME_ROOT=/path/to/LightRSI
```

The runtime bridge installs the plugin with the checked-out LightRSI release installer and records the selected runtime path in the command output. The experiment repository never copies or vendors the LightRSI plugin source.

Required model configuration is supplied through environment variables or a local, ignored `.env` file. Use the templates under `profiles/` as the starting point; never commit API keys.

## Official Entrypoints

PinchBench:

```bash
bash benchmarks/pinchbench/scripts/run_baseline.sh \
  --session-mode isolated --suite automated-only

bash benchmarks/pinchbench/scripts/run_method.sh \
  --session-mode isolated --suite automated-only
```

Claw-Eval:

```bash
bash benchmarks/claw-eval/scripts/run_baseline.sh \
  --scope suite --suite T001zh_email_triage --session-mode isolated

bash benchmarks/claw-eval/scripts/run_method.sh \
  --scope suite --suite T001zh_email_triage --session-mode isolated \
  --profile plugin
```

Add `--session-mode continuous` to run the continuous variants. Results are written below each benchmark's ignored `save/` directory and should be organized as `save/{baseline,tokenpilot}/{isolated,continuous}/`.

Benchmark-specific data requirements and commands are documented in:

- [PinchBench README](benchmarks/pinchbench/README.md)
- [Claw-Eval README](benchmarks/claw-eval/README.md)
- [runtime development guide](runtime/README.md)

## Provenance

This repository is a clean snapshot of the experiment surface formerly stored under `LightRSI/experiments`. The new repository intentionally does not carry the LightRSI commit history.
