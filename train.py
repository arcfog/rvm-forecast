"""Time-split baseline for the reported machine state 30 minutes ahead."""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

import duckdb

STATES = ("OPERATIONAL", "FULL", "OFFLINE", "TEMPORARILY_UNAVAILABLE", "CLEANING")
HORIZON = timedelta(minutes=30)


def load(db, folder):
    manifest = json.loads((folder / "manifest.json").read_text())
    version = manifest["schema_version"]
    if version not in (1, 2):
        raise ValueError("Unsupported schema")
    tables = ["status", "readings", "lifecycle"]
    if version == 2:
        tables.append("metadata")
    for table in tables:
        name = table + ".parquet"
        path = folder / name
        with path.open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != manifest["files"][name]["sha256"]:
                raise ValueError(f"Checksum mismatch for {name}")
        db.read_parquet(str(path)).create_view(table)
    return datetime.fromisoformat(manifest["end_exclusive_utc"])


def examples(db, end):
    # Origins are fixed UTC quarter hours. State at the target is never an input.
    # A removal ends the known state until a new status observation arrives.
    db.execute("""
        CREATE TEMP TABLE states AS
        SELECT site, observed_at, state FROM status
        UNION ALL
        SELECT site, observed_at, 'UNKNOWN' FROM lifecycle WHERE event = 'REMOVED'
    """)
    db.execute("""
        CREATE TEMP TABLE origins AS
        SELECT sites.site, t, state, observed_at AS changed
        FROM (SELECT site, min(observed_at) AS first_seen FROM states GROUP BY site) sites
        CROSS JOIN LATERAL generate_series(
            time_bucket(INTERVAL '15 minutes', first_seen) + INTERVAL '15 minutes',
            ?::TIMESTAMPTZ - INTERVAL '30 minutes', INTERVAL '15 minutes'
        ) AS times(t)
        ASOF JOIN states s ON sites.site=s.site AND t>=s.observed_at
        WHERE t + INTERVAL '30 minutes' < ?::TIMESTAMPTZ
    """, [end, end])
    db.execute("""
        CREATE TEMP TABLE samples AS
        SELECT o.site, o.t, o.state, target.state AS outcome,
               CAST(floor(hour(o.t AT TIME ZONE 'Asia/Singapore') / 3) AS INTEGER) AS slot,
               CASE WHEN r.observed_at < o.t - INTERVAL '1 hour' OR r.fill_pct IS NULL THEN -1
                    WHEN r.fill_pct = 100 THEN 10 ELSE CAST(floor(r.fill_pct / 20) AS INTEGER) END AS level
        FROM origins o
        ASOF LEFT JOIN states target ON o.site=target.site AND o.t + INTERVAL '30 minutes'>=target.observed_at
        ASOF LEFT JOIN readings r ON o.site=r.site AND o.t>=r.observed_at
        WHERE o.state <> 'UNKNOWN' AND o.t - o.changed <= INTERVAL '24 hours'
          AND target.observed_at >= o.t + INTERVAL '30 minutes' - INTERVAL '24 hours'
          AND o.state IN ('OPERATIONAL','FULL','OFFLINE','TEMPORARILY_UNAVAILABLE','CLEANING')
    """)


def fit(db, end):
    split = end - timedelta(days=7)
    rows = db.execute("""
        SELECT t >= ? AS test, state, slot, level, outcome, count(*)
        FROM samples WHERE t >= ? OR t + INTERVAL '30 minutes' < ?
        GROUP BY ALL
    """, [split, split, split]).fetchall()
    groups, base = defaultdict(Counter), defaultdict(Counter)
    for test, state, slot, level, outcome, count in rows:
        if not test and outcome in STATES:
            base[state][outcome] += count
            groups[f"{state}:{slot}:{level}"][outcome] += count
    if not base:
        raise ValueError("No training examples")
    priors = {state: {s: counts[s] / sum(counts.values()) for s in STATES}
              for state, counts in base.items()}
    # Shrink small groups toward the distribution for the current status.
    weights = {}
    for key, counts in groups.items():
        prior = priors[key.split(":")[0]]
        weights[key] = {s: (counts[s] + 50 * prior[s]) / (sum(counts.values()) + 50) for s in STATES}
    scores = Counter()
    thresholds = {threshold: Counter() for threshold in (0.05, 0.10, 0.20, 0.30)}
    for test, state, slot, level, outcome, count in rows:
        if not test:
            continue
        if outcome not in STATES or state not in priors:
            scores["excluded"] += count
            continue
        p = weights.get(f"{state}:{slot}:{level}", priors[state])["FULL"]
        y = int(outcome == "FULL")
        scores["known"] += count
        scores["full"] += count * y
        scores["model"] += count * (p - y) ** 2
        scores["persistence"] += count * (int(state == "FULL") - y) ** 2
        scores["state_only"] += count * (priors[state]["FULL"] - y) ** 2
        if state != "FULL":
            scores["not_full_at_start"] += count
            scores["new_full"] += count * y
            scores["new_brier"] += count * (p - y) ** 2
            for threshold, tally in thresholds.items():
                tally["alerts"] += count * (p >= threshold)
                tally["hits"] += count * (p >= threshold and y)
            scores["new_alerts"] += count * (p >= .3)
            scores["new_hits"] += count * (p >= .3 and y)
        scores["alerts"] += count * (p >= .3)
        scores["hits"] += count * (p >= .3 and y)
    if not scores["known"]:
        raise ValueError("No known test outcomes")
    for key in ("model", "persistence", "state_only"):
        scores[key] /= scores["known"]
    metrics = dict(scores)
    metrics["new_brier"] = scores["new_brier"] / max(1, scores["not_full_at_start"])
    metrics["new_full_thresholds"] = {str(t): dict(v) for t, v in thresholds.items()}
    metrics["train_windows"] = sum(sum(counts.values()) for counts in base.values())
    metrics["train_end_exclusive"] = split.isoformat()
    metrics["test_end_exclusive"] = end.isoformat()
    return {"schema": "rvm-status-v1", "available_from": end.isoformat(),
            "priors": priors, "groups": weights}, metrics


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with duckdb.connect(config={"threads": "2", "memory_limit": "2GB"}) as db:
        db.execute("SET TimeZone='UTC'")
        end = load(db, args.dataset)
        examples(db, end)
        model, metrics = fit(db, end)
    metrics["dataset_manifest_sha256"] = hashlib.sha256(
        (args.dataset / "manifest.json").read_bytes()
    ).hexdigest()
    args.output.mkdir(parents=True, exist_ok=True)
    for name, value in (("model", model), ("metrics", metrics)):
        (args.output / (name + ".json")).write_text(json.dumps(value, indent=2) + "\n")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
