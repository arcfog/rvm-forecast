"""Predict the first recorded 100% reading before a drop in the next 30 minutes."""
import argparse
import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import duckdb
import numpy as np
from lightgbm import LGBMClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from train import load

DAY = 86400
FEATURES = [
    "level", "age_minutes", "observations", "hour_change", "last_change",
    "span_minutes", "hour_sgt", "weekday_sgt", "since_drop_minutes",
    "hourly_growth", "hourly_readings", "daily_growth", "daily_drops", "open_now",
]


def access(clock, metadata):
    """Use each schedule only from its observation time onward, including overnight hours."""
    result = np.full(len(clock), np.nan)
    local = clock + 8 * 3600
    weekday = (local // DAY + 3) % 7
    minute = local % DAY // 60
    for i, (at, opens, closes) in enumerate(metadata):
        if opens is None or closes is None:
            continue
        end = metadata[i + 1][0] if i + 1 < len(metadata) else np.inf
        mask = (clock >= at) & (clock < end)
        day = weekday[mask]
        now = minute[mask]
        start = np.asarray(opens)[day]
        stop = np.asarray(closes)[day]
        prev_start = np.asarray(opens)[day - 1]
        prev_stop = np.asarray(closes)[day - 1]
        result[mask] = ((now >= start) & ((now < stop) | (stop <= start))) | (
            (prev_stop <= prev_start) & (now < prev_stop)
        )
    return result


def windows(times, levels, metadata, start, end):
    """Quarter-hour origins. Missing outcomes stay unknown, never automatic negatives."""
    ts = np.asarray(times, dtype=np.int64)
    values = np.asarray(levels, dtype=float)
    clock = np.arange(start, end - 1800, 900)
    pos = np.searchsorted(ts, clock, side="right") - 1
    keep = (pos >= 0) & (clock - ts[pos] <= 3600) & (values[pos] < 100)
    clock, pos = clock[keep], pos[keep]
    first = np.searchsorted(ts, clock - 3600)
    previous = np.maximum(first, pos - 1)
    delta = np.diff(values, prepend=values[0])
    # The first full reading or drop resolves the cycle. Otherwise require follow-up.
    event = np.flatnonzero((values == 100) | (delta < 0) | np.isnan(values))
    next_event = np.searchsorted(event, pos, side="right")
    idx = np.append(event, len(ts))[next_event]
    deadline = clock + 1800
    decisive = np.append(ts, np.inf)[idx] <= deadline
    follow = np.searchsorted(ts, deadline, side="left")
    observed = np.append(ts, np.inf)[follow] <= deadline + 3600
    labels = np.where(observed, 0., np.nan)
    labels[decisive] = (values[idx[decisive]] == 100).astype(float)
    labels[decisive & np.isnan(np.append(values, np.nan)[idx])] = np.nan

    hour = (ts + 28800) // 3600 % 24
    slot = (clock + 28800) // 3600 % 24
    days = np.maximum(1, (clock - ts[0]) / DAY)
    growth = np.nan_to_num(np.maximum(delta, 0))
    by_hour = np.zeros(len(clock))
    counts = np.zeros(len(clock))
    for h in np.unique(slot):
        mask = slot == h
        by_hour[mask] = np.cumsum(np.where(hour == h, growth, 0))[pos[mask]]
        counts[mask] = np.cumsum(hour == h)[pos[mask]]
    last_drop = np.maximum.accumulate(np.where(delta < 0, ts, -np.inf))
    x = np.column_stack([
        values[pos], (clock - ts[pos]) / 60, pos - first + 1,
        values[pos] - values[first], values[pos] - values[previous],
        (ts[pos] - ts[first]) / 60, (clock + 28800) / 3600 % 24,
        ((clock + 28800) // DAY + 3) % 7, np.minimum((clock - last_drop[pos]) / 60, 2880),
        by_hour / days, counts / days, np.cumsum(growth)[pos] / days,
        np.cumsum(delta < 0)[pos] / days, access(clock, metadata),
    ])
    return clock, x, labels


def dataset(db, start, end):
    schedules = {}
    for site, at, opens, closes in db.execute("""
        SELECT site, ceil(epoch(observed_at)), open_minute_sgt, close_minute_sgt
        FROM metadata ORDER BY site, observed_at
    """).fetchall():
        schedules.setdefault(site, []).append((at, opens, closes))
    query = db.execute("""
        SELECT site, list(ceil(epoch(observed_at))::BIGINT ORDER BY observed_at),
               list(fill_pct ORDER BY observed_at)
        FROM readings WHERE observed_at >= to_timestamp(?) AND observed_at < to_timestamp(?)
        GROUP BY site, compartment ORDER BY site, compartment
    """, [start - 3600, end])
    batches = []
    while rows := query.fetchmany(64):
        for site, times, values in rows:
            batches.append(windows(times, values, schedules.get(site, []), start, end))
    return tuple(np.concatenate(items) for items in zip(*batches))


def scores(y, p, threshold):
    alerts = p >= threshold
    hits = int(y[alerts].sum())
    count = int(alerts.sum())
    return {
        "threshold": float(threshold), "alerts": count, "hits": hits,
        "precision": hits / count if count else None, "recall": hits / int(y.sum()),
        "average_precision": average_precision_score(y, p), "roc_auc": roc_auc_score(y, p),
    }


def train(clock, x, y, validation, test):
    known = np.isfinite(y)
    # Keep the entire 90-minute label window before the next split.
    fit = known & (clock < validation - 5400)
    tune = known & (clock >= validation) & (clock < test - 5400)
    holdout = known & (clock >= test)
    if any(len(np.unique(y[mask])) < 2 for mask in (fit, tune, holdout)):
        raise ValueError("Each period needs both positive and negative outcomes")
    model = LGBMClassifier(n_estimators=90, num_leaves=23, min_child_samples=100,
                           learning_rate=.075, random_state=1, n_jobs=3, verbosity=-1,
                           deterministic=True, force_col_wise=True)
    model.fit(x[fit], y[fit], feature_name=FEATURES)
    def predict(mask):
        return model.booster_.predict(x[mask], num_threads=3)

    baseline = HistGradientBoostingClassifier(max_iter=90, max_leaf_nodes=23, min_samples_leaf=100,
                                              learning_rate=.075, random_state=1, early_stopping=False)
    baseline.fit(x[fit], y[fit])
    comparison = baseline.predict_proba(x[tune])[:, 1]
    baseline_threshold = np.quantile(comparison[y[tune] == 1], .59, method="lower")
    threshold = np.quantile(predict(tune)[y[tune] == 1], .59, method="lower")
    p = predict(holdout)
    result = {
        "training_windows": int(fit.sum()), "validation_windows": int(tune.sum()),
        "scored": int(holdout.sum()), "unknown": int(((clock >= test) & ~known).sum()),
        "positives": int(y[holdout].sum()), "model": scores(y[holdout], p, threshold),
        "sklearn": scores(y[holdout], baseline.predict_proba(x[holdout])[:, 1], baseline_threshold),
        "fill_only": scores(y[holdout], x[holdout, 0], 90),
        "brier": brier_score_loss(y[holdout], p),
    }
    return model, result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with duckdb.connect(config={"threads": "2", "memory_limit": "2GB"}) as db:
        end = int(load(db, args.dataset).timestamp())
        if ("metadata",) not in db.sql("show tables").fetchall():
            raise ValueError("The LightGBM example needs the v2 dataset")
        # Use the last 13 full days and the partial day at the cutoff.
        midnight = end // DAY * DAY
        start, validation, test = midnight - 13 * DAY, midnight - 5 * DAY, midnight - 2 * DAY
        clock, x, y = dataset(db, start, end)
    model, result = train(clock, x, y, validation, test)
    result["periods_utc"] = [datetime.fromtimestamp(t, UTC).isoformat()
                             for t in (start, validation, test, end)]
    result["manifest_sha256"] = hashlib.sha256((args.dataset / "manifest.json").read_bytes()).hexdigest()
    args.output.mkdir(parents=True, exist_ok=False)
    model.booster_.save_model(str(args.output / "lightgbm.txt"))
    (args.output / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
