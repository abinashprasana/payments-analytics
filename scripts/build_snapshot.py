"""Parse the source CSVs once into a DuckDB file that a small server can load fast.

Usage: python scripts/build_snapshot.py data/snapshot.duckdb
Point SETTLEMENT_GAP_SNAPSHOT at the file. The engine checks it was made from the
CSVs beside it, and reads the CSVs itself if it wasn't.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.analytics_engine import RAW_DATA_DIR, create_source_tables, source_fingerprint  # noqa: E402


def build(path: Path) -> None:
    path.unlink(missing_ok=True)
    with duckdb.connect(str(path)) as target:
        create_source_tables(target, RAW_DATA_DIR)
        target.execute("CREATE TABLE source AS SELECT ? AS fingerprint", [source_fingerprint(RAW_DATA_DIR)])


if __name__ == "__main__":
    output = Path(sys.argv[1])
    build(output)
    print(f"Wrote {output} ({output.stat().st_size / 1e6:.0f} MB)")
