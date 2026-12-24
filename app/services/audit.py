import json
import sqlite3
from datetime import datetime, timezone
from app.core.config import get_settings

settings = get_settings()

def init_db() -> None:
    con = sqlite3.connect(settings.audit_db_path)

    con.execute(
        """CREATE TABLE IF NOT EXISTS query_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            question TEXT NOT NULL,
            source_used TEXT NOT NULL,
            trace_json TEXT NOT NULL,
            request_id TEXT,
            total_latency_ms REAL,
            node_timings_json TEXT,
            status TEXT
        )"""
    )

    existing_columns = {
        row[1] for row in con.execute("PRAGMA table_info(query_audit)")
    }

    new_columns = {
    "request_id": "TEXT",
    "total_latency_ms": "REAL",
    "node_timings_json": "TEXT",
    "status": "TEXT",
    "model": "TEXT",
    "input_tokens": "INTEGER",
    "output_tokens": "INTEGER",
    "total_tokens": "INTEGER",
    "estimated_cost_usd": "REAL",
    }

    for column, column_type in new_columns.items():
        if column not in existing_columns:
            con.execute(
                f"ALTER TABLE query_audit ADD COLUMN {column} {column_type}"
            )

    con.commit()
    con.close()

def write_audit(
    question: str,
    source_used: str,
    trace: list[str],
    request_id: str = None,
    total_latency_ms: float = None,
    node_timings: list[dict] = None,
    status: str = "success",
    model: str = None,
    input_tokens: int = None,
    output_tokens: int = None,
    total_tokens: int = None,
    estimated_cost_usd: float = None,
) -> None:

    con = sqlite3.connect(settings.audit_db_path)

    try:
        con.execute(
            """
            INSERT INTO query_audit (
                created_at,
                question,
                source_used,
                trace_json,
                request_id,
                total_latency_ms,
                node_timings_json,
                status,
                model,
                input_tokens,
                output_tokens,
                total_tokens,
                estimated_cost_usd
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now(timezone.utc).isoformat(),
                question,
                source_used,
                json.dumps(trace),
                request_id,
                total_latency_ms,
                json.dumps(node_timings or []),
                status,
                model,
                input_tokens,
                output_tokens,
                total_tokens,
                estimated_cost_usd,
            ),
        )
        con.commit()

    finally:
        con.close()