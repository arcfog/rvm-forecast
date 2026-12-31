# Dataset schema v2

The real dataset is for non-commercial use only. The v1 synthetic demo uses mock IDs and omits metadata.

All four tables use the original public machine ID as the string `site`, for example `"2466"`. Treat it as a categorical identifier. Timestamps are UTC with microsecond precision and the end is exclusive. Convert to Asia/Singapore for local dates and hours.

| File | Columns | Meaning |
|---|---|---|
| readings.parquet | site, observed_at, compartment, fill_pct | Recorded compartment level, 0–100 or null if invalid. |
| status.parquet | site, observed_at, state | Normalised machine status. A status may repeat when another field changes. |
| lifecycle.parquet | site, observed_at, event | REMOVED or RETURNED in the listing. Removal differs from being offline. |
| metadata.parquet | site, observed_at, location_name, address, postal_code, latitude, longitude, opening_hours, open_minute_sgt, close_minute_sgt | First observed location and schedule, then a new row whenever a field changes. Coordinates are decimal degrees. Postal codes are text. |

### Using opening hours

Use the latest metadata observed at or before the forecast origin. A missing value in a newer record supersedes the older value. Leave metadata unknown before the first record. Listed hours may differ from actual access and can omit holiday closures.

The two minute arrays contain seven entries, Monday through Sunday, in Singapore local time. Each pair describes a half-open interval starting on that day. If the closing minute is earlier than the opening minute, closing is the following day. A pair of zeros denotes 24 hours. Both arrays are null when the schedule is missing or cannot be parsed as a complete weekly schedule. The original schedule remains available in `opening_hours`.

```sql
SELECT r.*, m.location_name, m.opening_hours
FROM read_parquet('readings.parquet') r
ASOF LEFT JOIN read_parquet('metadata.parquet') m
  ON r.site = m.site AND r.observed_at >= m.observed_at
```

### Interpretation

Compartment labels are CAN, PET, CAN_PET, BOTTLE_CAN and UNKNOWN. Preserve distinct compartments. States include OPERATIONAL, FULL, OFFLINE, TEMPORARILY_UNAVAILABLE, CLEANING and UNKNOWN.

The history is change-based. A quiet series may indicate a stable reading, missed polls or a source outage. A drop can reflect clearing or compaction. Poll frequency depends on previous conditions. The release excludes raw responses, serial numbers, internal logs and free-form remarks. It contains no individual visits, container counts, refunds or queue measurements.

The exporter merges archived and live records by original row ID, preferring live values, then removes duplicate projected rows. For model development see the [ArcFog forecasting starter](https://github.com/arcfog/rvm-forecast). Report missing outcomes and evaluate sensitivity to stale inputs.

The starter makes quarter-hour origins using only evidence at or before each origin. It uses the most recent bin observation in the preceding hour and the latest reported machine state within 24 hours. It treats removal as ending the known state. At the target time it uses the latest reported state, excluding unknown or stale targets. This is an approximation based on changes, not confirmation of a successful check at the target. Report coverage and repeat the evaluation with stricter age limits.
