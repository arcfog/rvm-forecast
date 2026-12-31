"""Generate a small synthetic fixture for exercising the pipeline."""
import hashlib
import json
from pathlib import Path

import duckdb


def generate(folder):
    folder.mkdir(parents=True, exist_ok=False)
    db = duckdb.connect()
    db.execute("SET TimeZone='UTC'")
    db.execute("""
        CREATE TABLE mock AS
        SELECT md5(site::VARCHAR) AS site,
               TIMESTAMPTZ '2026-01-01 00:00:00+00' + n * INTERVAL '15 minutes' AS observed_at,
               ((n + site * 3) % 12) * 10 AS level
        FROM range(6) a(site), range(21 * 96) b(n)
    """)
    tables = {
        "readings": """SELECT site, observed_at, 'CAN_PET' AS compartment,
                       least(level,100)::UTINYINT AS fill_pct FROM mock""",
        "status": """SELECT site, observed_at,
                     CASE WHEN level >= 100 THEN 'FULL' ELSE 'OPERATIONAL' END AS state
                     FROM mock WHERE level IN (0, 100) OR observed_at = TIMESTAMPTZ '2026-01-01 00:00:00+00'""",
        "lifecycle": "SELECT site, observed_at, 'REMOVED' AS event FROM mock WHERE false",
    }
    files = {}
    for name, query in tables.items():
        path = folder / f"{name}.parquet"
        db.execute(f"COPY ({query}) TO ? (FORMAT PARQUET)", [str(path)])
        files[path.name] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    manifest = {"schema_version": 1, "synthetic": True, "end_exclusive_utc": "2026-01-22T00:00:00+00:00",
                "files": files}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    generate(Path("data/demo"))
