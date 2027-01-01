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

Sign in to Hugging Face and accept the non-commercial use restriction to access [ArcFog/rvm-forecast-2026](https://huggingface.co/datasets/ArcFog/rvm-forecast-2026).

Download `readings.parquet`, `status.parquet`, `lifecycle.parquet`, `metadata.parquet` and `manifest.json` into `data/release`. The trainer checks all four Parquet checksums before training. Keep data and outputs outside version control.

```sh
uv run python train.py data/release runs/experiment-1
```

## scikit-learn example

Predict whether a compartment will reach 100% before its next drop within 30 minutes. This example needs the real v2 release with opening hours.

```sh
uv sync --extra sklearn
OMP_NUM_THREADS=3 uv run --extra sklearn python sklearn_example.py data/release runs/sklearn
uv run --extra sklearn python -m unittest
```

Use a fresh output directory. The script writes a local joblib model with feature order and threshold and a metrics file with the manifest hash, UTC split boundaries, validation threshold and held-out results. The model predicts compartment risk. The site's status-model loader expects a different format.

The example uses 15-minute origins and up to one hour of recent readings. It adds time since a drop, cumulative growth and reading frequency by local hour, and the schedule known at the origin. A first recorded 100% reading or drop resolves the target. Otherwise a reading at or within an hour after the deadline supports a negative label. We exclude unresolved outcomes. The published dataset provides collection timestamps, so a fill and clearing between polls may go unseen.

The final 13 full UTC days and the partial day at the cutoff supply eight days for fitting, three for threshold selection and the remaining period for testing. The first two splits reserve 90 minutes for follow-up. Each classifier selects a threshold targeting 41% recall on validation data.

### Results on the 31 December 2026 release

The test used 263,278 scored windows from 29 December 00:00 UTC, including 6,236 positives. Another 9,744 outcomes were unknown. The manifest SHA-256 is `c3b1e893592f85e9dc1f0bde3a3e1cbf85d56ebd4f6f98fda43fe4e39dde9470`.

| Method | Threshold | Precision | Recall | Average precision | ROC AUC |
|---|---:|---:|---:|---:|---:|
| LightGBM | 23.7% | 38.1% | 43.9% | 0.353 | 0.949 |
| scikit-learn histogram boosting | 24.3% | 38.5% | 42.6% | 0.348 | 0.949 |
| Current fill | 90% | 30.1% | 44.4% | 0.213 | 0.917 |

The LightGBM comparison comes from the separate [LightGBM example](https://github.com/arcfog/rvm-forecast/tree/example/lightgbm-fill-risk) using the same data and splits. Only load joblib files you created or trust. Compare them across additional weeks before selecting one for deployment.

- [Dataset schema and limitations](DATA.md)
- [What we tried and what to test next](EXPERIMENTS.md)
- [Model contract and site integration](MODEL.md)

## What to submit

Include your code, exact input manifest hash, time split, prediction horizon, feature definitions, baseline comparison and metrics. Report missing outcomes, performance on machines that were not already full, and per-machine coverage. Explain what happens for a new machine and when its readings are stale. Include an inference artifact only if the site can validate its format. Never send credentials, raw API responses, or internal logs.

The synthetic demo is a plumbing test. Its scores have no real-world interpretation.
