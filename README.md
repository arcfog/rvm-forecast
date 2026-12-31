# RVM forecasting starter

Build and evaluate forecasts for Singapore reverse vending machines. The demo runs offline with synthetic data. The example predicts the **reported machine state 30 minutes after departure**. It does not estimate queues, refunds or physical access.

## Quick start

Use Python 3.12 or newer and uv. Run from this repository.

```sh
uv sync
uv run python -m unittest
uv run python demo.py
uv run python train.py data/demo runs/demo
```

The demo creates a fresh directory and refuses to overwrite one.

## Train on the Singapore dataset

Sign in to Hugging Face and acknowledge the **non-commercial use only** restriction to access [ArcFog/rvm-forecast-2026](https://huggingface.co/datasets/ArcFog/rvm-forecast-2026).

Download `readings.parquet`, `status.parquet`, `lifecycle.parquet`, `metadata.parquet` and `manifest.json` into `data/release`. The trainer checks all four Parquet checksums before training. Keep data and outputs outside version control.

```sh
uv run python train.py data/release runs/experiment-1
```

- [Dataset schema and limitations](DATA.md)
- [What we tried and what to test next](EXPERIMENTS.md)
- [Model contract and site integration](MODEL.md)

## What to submit

Include your code, exact input manifest hash, time split, prediction horizon, feature definitions, baseline comparison and metrics. Report missing outcomes, performance on machines that were not already full, and per-machine coverage. Explain what happens for a new machine and when its readings are stale. Include an inference artifact only if the site can validate its format. Never send credentials, raw API responses, or internal logs.

The synthetic demo is a plumbing test. Its scores have no real-world interpretation.
