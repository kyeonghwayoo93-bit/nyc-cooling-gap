"""Step 2b: build the DuckDB database from the SQL files and run the quality checks."""

from __future__ import annotations

import re

import duckdb

from nyc_cooling import config

SQL = config.ROOT / "sql"
DATABASE = config.CACHE / "cooling.duckdb"


def connect(read_only: bool = True) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(DATABASE), read_only=read_only)


def failed_checks(connection) -> dict[str, int]:
    text = (SQL / "03_quality_checks.sql").read_text(encoding="utf-8")
    checks = re.findall(r"-- check: (.+?)\n(.+?);", text, flags=re.S)
    counts = {name: len(connection.execute(query).fetchall()) for name, query in checks}
    print(f"quality checks: {sum(n == 0 for n in counts.values())} of {len(counts)} passed")
    return {name: n for name, n in counts.items() if n}


def run() -> None:
    config.ensure_folders()
    with connect(read_only=False) as connection:
        connection.execute("set variable raw = ?", [config.RAW.as_posix()])
        connection.execute("set variable reference = ?",
                           [(config.ROOT / "data" / "reference").as_posix()])
        for name in ("01_staging.sql", "02_marts.sql"):
            connection.execute((SQL / name).read_text(encoding="utf-8"))
        failures = failed_checks(connection)
    if failures:
        raise SystemExit(f"Failed quality checks (offending rows): {failures}")
