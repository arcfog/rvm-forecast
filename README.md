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

## LightGBM example

Predict whether a compartment will reach 100% before its next drop within 30 minutes. This example needs the real v2 release with opening hours. On macOS, install the OpenMP runtime with `brew install libomp` if LightGBM cannot load it.

```sh
uv sync --extra lightgbm
OMP_NUM_THREADS=3 uv run --extra lightgbm python lightgbm_example.py data/release runs/lightgbm
uv run --extra lightgbm python -m unittest
```

Use a fresh output directory. The script writes a native LightGBM model and a metrics file with the manifest hash, UTC split boundaries, validation threshold and held-out results. The model predicts compartment risk and requires the feature order in `lightgbm_example.py`. The site's status-model loader expects a different format.

The example uses 15-minute origins and up to one hour of recent readings. It adds time since a drop, cumulative growth and reading frequency by local hour, and the schedule known at the origin. A first recorded 100% reading or drop resolves the target. Otherwise a reading at or within an hour after the deadline supports a negative label. We exclude unresolved outcomes. The published dataset provides collection timestamps, so a fill and clearing between polls may go unseen.

The final 13 full UTC days and the partial day at the cutoff supply eight days for fitting, three for threshold selection and the remaining period for testing. The first two splits reserve 90 minutes for follow-up. Each classifier selects a threshold targeting 41% recall on validation data.

### Results on the 31 December 2026 release

The test used 263,278 scored windows from 29 December 00:00 UTC, including 6,236 positives. Another 9,744 outcomes were unknown. The manifest SHA-256 is `c3b1e893592f85e9dc1f0bde3a3e1cbf85d56ebd4f6f98fda43fe4e39dde9470`.

| Method | Threshold | Precision | Recall | Average precision | ROC AUC |
|---|---:|---:|---:|---:|---:|
| LightGBM | 23.7% | 38.1% | 43.9% | 0.353 | 0.949 |
| scikit-learn histogram boosting | 24.3% | 38.5% | 42.6% | 0.348 | 0.949 |
| Current fill | 90% | 30.1% | 44.4% | 0.213 | 0.917 |

The two tree models perform similarly on this short test. Compare them across additional weeks before selecting one for deployment.

- [Dataset schema and limitations](DATA.md)
- [What we tried and what to test next](EXPERIMENTS.md)
- [Model contract and site integration](MODEL.md)

## What to submit

Include your code, exact input manifest hash, time split, prediction horizon, feature definitions, baseline comparison and metrics. Report missing outcomes, performance on machines that were not already full, and per-machine coverage. Explain what happens for a new machine and when its readings are stale. Include an inference artifact only if the site can validate its format. Never send credentials, raw API responses, or internal logs.

The synthetic demo is a plumbing test. Its scores have no real-world interpretation.
