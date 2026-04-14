"""
BigQuery MCP Server
-------------------
Connects Claude (via MCP) to BigQuery so stakeholders can ask
plain-language questions without writing SQL.

Setup:
  pip install mcp google-cloud-bigquery
  python server.py

Then add to Claude desktop config (see README.md).
"""

import json
import re
import asyncio
from typing import Any

from google.cloud import bigquery
from google.oauth2 import service_account
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import TextContent, Tool

# ---------------------------------------------------------------------------
# CONFIG — replace these placeholders before running
# ---------------------------------------------------------------------------

GCP_PROJECT_ID   = "bigquery-public-data"        # e.g. "my-analytics-project"
BQ_DATASET       = "austin_bikeshare"           # e.g. "reporting"
SERVICE_ACCOUNT_KEY_PATH = "/Users/kennyprtm/Documents/instant-binder-339918-567de0b384a1.json"  # path to your SA key file

# Safety limits
MAX_ROWS         = 500      # max rows returned per query
MAX_BYTES_BILLED = 1 * 1024 ** 3  # 1 GB scan cap — raises error if exceeded

# ---------------------------------------------------------------------------
# BigQuery client
# ---------------------------------------------------------------------------

def get_bq_client() -> bigquery.Client:
    credentials = service_account.Credentials.from_service_account_file(
        SERVICE_ACCOUNT_KEY_PATH,
        scopes=["https://www.googleapis.com/auth/bigquery.readonly"],
    )
    return bigquery.Client(project=GCP_PROJECT_ID, credentials=credentials)


# ---------------------------------------------------------------------------
# SQL safety validator
# Only SELECT statements are allowed. No INSERT / UPDATE / DELETE / DROP / etc.
# ---------------------------------------------------------------------------

_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|TRUNCATE|MERGE|CALL|EXEC)\b",
    re.IGNORECASE,
)

def validate_sql(sql: str) -> None:
    """Raise ValueError if the SQL is not a safe SELECT-only query."""
    stripped = sql.strip().lstrip("(").strip()
    if not re.match(r"^\s*(WITH|SELECT)", stripped, re.IGNORECASE):
        raise ValueError("Only SELECT (or WITH … SELECT) queries are allowed.")
    if _FORBIDDEN.search(sql):
        raise ValueError(
            "Query contains a forbidden keyword (INSERT/UPDATE/DELETE/etc.)."
        )


# ---------------------------------------------------------------------------
# MCP server + tools
# ---------------------------------------------------------------------------

app = Server("bigquery-analyst")


@app.list_tools()
async def list_tools() -> list[Tool]:
    return [
        Tool(
            name="list_tables",
            description=(
                "List all tables available in the BigQuery dataset. "
                "Call this first when you are unsure which tables exist."
            ),
            inputSchema={"type": "object", "properties": {}, "required": []},
        ),
        Tool(
            name="get_schema",
            description=(
                "Get the schema (columns, types, descriptions) for a specific table. "
                "Always call this before writing a query against an unfamiliar table."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "table_name": {
                        "type": "string",
                        "description": "Unqualified table name, e.g. 'orders'",
                    }
                },
                "required": ["table_name"],
            },
        ),
        Tool(
            name="run_query",
            description=(
                "Execute a BigQuery SQL query and return results as JSON. "
                "Only SELECT statements are permitted. "
                f"Results are capped at {MAX_ROWS} rows."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "sql": {
                        "type": "string",
                        "description": "A valid GoogleSQL SELECT statement.",
                    }
                },
                "required": ["sql"],
            },
        ),
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    client = get_bq_client()

    # ── list_tables ──────────────────────────────────────────────────────────
    if name == "list_tables":
        tables = client.list_tables(f"{GCP_PROJECT_ID}.{BQ_DATASET}")
        result = [
            {"table_id": t.table_id, "full_id": t.full_table_id}
            for t in tables
        ]
        return [TextContent(type="text", text=json.dumps(result, indent=2))]

    # ── get_schema ───────────────────────────────────────────────────────────
    elif name == "get_schema":
        table_name = arguments["table_name"]
        table_ref  = f"{GCP_PROJECT_ID}.{BQ_DATASET}.{table_name}"
        table      = client.get_table(table_ref)

        schema = [
            {
                "column":      field.name,
                "type":        field.field_type,
                "mode":        field.mode,
                "description": field.description or "",
            }
            for field in table.schema
        ]

        meta = {
            "table":       table_ref,
            "num_rows":    table.num_rows,
            "description": table.description or "",
            "schema":      schema,
        }
        return [TextContent(type="text", text=json.dumps(meta, indent=2))]

    # ── run_query ────────────────────────────────────────────────────────────
    elif name == "run_query":
        sql = arguments["sql"]

        # Safety check
        try:
            validate_sql(sql)
        except ValueError as e:
            return [TextContent(type="text", text=f"BLOCKED: {e}")]

        job_config = bigquery.QueryJobConfig(
            maximum_bytes_billed=MAX_BYTES_BILLED,
            use_query_cache=True,
        )

        try:
            query_job = client.query(sql, job_config=job_config)
            rows      = list(query_job.result(max_results=MAX_ROWS))
        except Exception as e:
            return [TextContent(type="text", text=f"Query error: {e}")]

        # Serialize rows (BigQuery Row objects aren't JSON-serialisable by default)
        data = [dict(row.items()) for row in rows]

        # Convert any non-serialisable types (Decimal, Date, etc.) to strings
        def safe(v: Any) -> Any:
            try:
                json.dumps(v)
                return v
            except TypeError:
                return str(v)

        data = [{k: safe(v) for k, v in row.items()} for row in data]

        output = {
            "row_count": len(data),
            "capped":    len(data) == MAX_ROWS,
            "rows":      data,
        }
        return [TextContent(type="text", text=json.dumps(output, indent=2))]

    else:
        return [TextContent(type="text", text=f"Unknown tool: {name}")]


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

async def main():
    # Use 'async with' to handle the setup and teardown of the streams
    async with stdio_server() as (read_stream, write_stream):
        # Now run the app using those streams
        await app.run(
            read_stream,
            write_stream,
            app.create_initialization_options()
        )

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())