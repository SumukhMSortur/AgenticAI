# LearnLens MLOps add-on

This is an overlay package for the existing LearnLens repository, branch
`feature/learnlens-2.0`. Extract the ZIP into the repository root and allow the
files to merge into their matching folders.

## Included

- `mlops/pipeline.py`: JSONL benchmark evaluation, quality gates, JSON report,
  optional MLflow experiment logging.
- `mlops/monitoring.py`: compares a candidate report against an approved report
  and flags metric regression.
- `tests/test_mlops_*.py`: dependency-free unit tests.
- `requirements-mlops.txt`: optional MLflow dependency.
- `.github/workflows/learnlens-mlops.yml`: CI checks on the feature branch.

## Requirements and important boundary

Run commands from the existing LearnLens repository root. The pipeline imports
`evaluate_offline` from the repository's existing `offline_evaluation.py`.
Do not remove or replace that file.

This implementation evaluates the existing retrieval/citation/refusal
behaviour. It does not train a new production ML model. Ollama is a local
inference runtime, not a trained model artifact, and the optional learner DNN /
LSTM experiments do not yet have a verified held-out validation process;
therefore they are not automatically registered or promoted in MLflow.

No reviewed baseline benchmark was available when this package was prepared.
For that reason, default quality thresholds are `0.0` and must not be treated
as meaningful release approval. Build and review a representative benchmark,
then set thresholds based on measured baseline results. Do not present sample
or fabricated records as real evaluation evidence.

## Setup

```bash
python -m pip install -r requirements-mlops.txt
```

MLflow is optional. The pipeline and tests work without it.

## Run evaluation

Prepare a JSON Lines file containing one reviewed evaluation record per line.
Supported fields include:

- `ranked_citations`
- `relevant_citations`
- `answer`
- `citations`
- `expected_source`
- `should_refuse`
- `refused`

Then run:

```bash
python -m mlops.pipeline --input path/to/benchmark.jsonl --output-dir artifacts/mlops
```

Set real quality thresholds when you have established them:

```bash
python -m mlops.pipeline \
  --input path/to/benchmark.jsonl \
  --min-mrr 0.70 \
  --min-citation-coverage 0.90 \
  --min-source-correctness 0.90 \
  --min-refusal-accuracy 0.90
```

The numbers above are command examples only, not measured LearnLens results.
Choose thresholds from your reviewed baseline and project requirements.

## Optional MLflow tracking

Start your own MLflow tracking server, then:

```bash
python -m mlops.pipeline \
  --input path/to/benchmark.jsonl \
  --tracking-uri http://127.0.0.1:5000
```

The run logs metrics, record count, Git revision, quality-gate status and the
JSON evaluation report artifact.

## Compare candidate with baseline

After you have reviewed and approved a baseline report:

```bash
python -m mlops.monitoring \
  --baseline artifacts/baseline/evaluation_report.json \
  --candidate artifacts/mlops/evaluation_report.json
```

The default maximum tolerated metric degradation is 0.05. Review and adjust
this tolerance according to the benchmark's size and stability.

## Run tests

```bash
python -m unittest discover -s tests -p "test_mlops_*.py" -v
python -m compileall -q mlops offline_evaluation.py
```

## Current scope and remaining work

Implemented: reproducible offline evaluation, JSON quality gates, optional
MLflow experiment tracking, report-to-report regression checks, unit tests and
GitHub Actions CI.

Not yet implemented: live user-traffic telemetry, feature-distribution drift
monitoring, validated model training/registry/promotion, a reviewed benchmark
dataset, and a dashboard. These require real production-like data and validated
models; they should not be simulated or claimed as completed.
