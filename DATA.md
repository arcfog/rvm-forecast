# Dataset schema v1

All timestamps are UTC with microsecond precision. Convert to Asia/Singapore for local hour and weekday. The end in the manifest is exclusive. A site is a stable pseudonymous machine key across the three tables. It does not represent a shop or a customer. Do not use it as a numerical feature.

| Parquet file | Columns | Meaning |
|---|---|---|
| readings | site, observed_at, compartment, fill_pct | Recorded compartment observation. Fill is an integer from 0 to 100, or null if invalid. |
| status | site, observed_at, state | Normalised status at a recorded location observation. The same state can recur if another field changed. |
| lifecycle | site, observed_at, event | REMOVED or RETURNED from the source listing. A removal is different from an offline machine. |

Compartment labels are CAN, PET, CAN_PET, BOTTLE_CAN and UNKNOWN. Preserve distinct compartments and do not infer material acceptance from the label alone. States include OPERATIONAL, FULL, OFFLINE, TEMPORARILY_UNAVAILABLE, CLEANING and UNKNOWN.

The history is change-based. A quiet series may indicate a stable reading, a missed poll or a source outage. An absent reading does not establish that a bin was empty. A drop can indicate clearing or compaction. Reading frequency depends on previous conditions. The files contain no poll log, opening hours, individual visit, container count, refund, address or queue measure.

The exporter merges archived and live records by source row ID, preferring live values, then removes duplicate projected rows. The release omits original identifiers and private metadata. Pseudonyms do not prevent matching distinct time series to external observations. Keep the private key outside the release.

The starter makes quarter-hour origins using only evidence at or before each origin. It uses the most recent bin observation in the preceding hour and the latest reported machine state within 24 hours. It treats removal as ending the known state. At the target time it uses the latest reported state, excluding unknown or stale targets. This is an approximation based on changes, not confirmation of a successful check at the target. Report coverage and repeat the evaluation with stricter age limits.
