"""Airtable MCP Connector Server.

Provides tools for querying, searching, aggregating, and modifying Airtable
data via the Model Context Protocol. Supports a mock mode for development
and demonstration without real Airtable credentials.

IMPORTANT: This server uses STDIO transport. Never use print() -- it
corrupts the JSON-RPC protocol. All logging goes to stderr.
"""

import json
import logging
import sys
from typing import Any

from mcp.server.fastmcp import FastMCP

from airtable_client import get_client

# --- Logging (stderr only, NEVER stdout) ---
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stderr)],
)
logger = logging.getLogger("airtable-mcp")

# --- Server + Client ---
mcp = FastMCP("airtable-connector")
client = get_client()


# ---------------------------------------------------------------------------
# Aggregation helpers (not exposed as tools)
# ---------------------------------------------------------------------------

def _extract_numeric(records: list[dict[str, Any]], field: str) -> list[float]:
    """Extract numeric values from a field, skipping non-numeric entries."""
    values = []
    for r in records:
        val = r["fields"].get(field)
        if val is not None:
            try:
                values.append(float(val))
            except (ValueError, TypeError):
                continue
    return values


def _compute(values: list[float], op: str) -> float | int:
    if not values:
        return 0
    if op == "sum":
        return sum(values)
    elif op == "average":
        return round(sum(values) / len(values), 2)
    elif op == "count":
        return len(values)
    elif op == "min":
        return min(values)
    elif op == "max":
        return max(values)
    return 0


def _aggregate_flat(
    records: list[dict[str, Any]], field: str, op: str
) -> dict[str, Any]:
    values = _extract_numeric(records, field)
    return {
        "field": field,
        "operation": op,
        "value": _compute(values, op),
        "record_count": len(records),
        "values_found": len(values),
    }


def _aggregate_grouped(
    records: list[dict[str, Any]], field: str, op: str, group_by: str
) -> dict[str, Any]:
    groups: dict[str, list[float]] = {}
    for r in records:
        group_key = str(r["fields"].get(group_by, "(empty)"))
        val = r["fields"].get(field)
        if val is not None:
            try:
                groups.setdefault(group_key, []).append(float(val))
            except (ValueError, TypeError):
                pass

    return {
        "field": field,
        "operation": op,
        "grouped_by": group_by,
        "groups": {
            k: {"value": _compute(v, op), "count": len(v)}
            for k, v in sorted(groups.items())
        },
    }


# ---------------------------------------------------------------------------
# Tools
# ---------------------------------------------------------------------------

@mcp.tool()
def list_tables() -> str:
    """List all available tables in the connected Airtable base.

    Returns table names, field definitions (name + type), and views.
    In mock mode, returns sample tables: Sales Deals, Contacts.
    """
    try:
        tables = client.list_tables()
        summary = []
        for t in tables:
            field_info = [f"{f['name']} ({f['type']})" for f in t["fields"]]
            view_info = [v["name"] for v in t.get("views", [])]
            summary.append(
                {
                    "table_name": t["name"],
                    "table_id": t["id"],
                    "fields": field_info,
                    "views": view_info,
                }
            )
        return json.dumps(summary, indent=2)
    except Exception as e:
        logger.error(f"list_tables error: {e}")
        return f"Error listing tables: {e}"


@mcp.tool()
def list_records(
    table_name: str,
    max_records: int | None = None,
    view: str | None = None,
    formula: str | None = None,
    fields: str | None = None,
) -> str:
    """Fetch records from an Airtable table.

    Args:
        table_name: Name of the table (e.g. "Sales Deals", "Contacts").
        max_records: Maximum number of records to return. Omit for all.
        view: Optional view name to filter by (e.g. "Pipeline").
        formula: Optional Airtable filterByFormula string (e.g. "{Stage}='Closed Won'").
        fields: Optional comma-separated field names to include (e.g. "Deal Name,Amount").
    """
    try:
        field_list = [f.strip() for f in fields.split(",")] if fields else None
        records = client.list_records(
            table_name,
            max_records=max_records,
            view=view,
            formula=formula,
            fields=field_list,
        )
        return json.dumps(
            {"total_records": len(records), "records": records},
            indent=2,
            default=str,
        )
    except Exception as e:
        logger.error(f"list_records error: {e}")
        return f"Error listing records: {e}"


@mcp.tool()
def get_record(table_name: str, record_id: str) -> str:
    """Get a single record by its Airtable record ID.

    Args:
        table_name: Name of the table.
        record_id: Airtable record ID (starts with "rec").
    """
    try:
        record = client.get_record(table_name, record_id)
        return json.dumps(record, indent=2, default=str)
    except Exception as e:
        logger.error(f"get_record error: {e}")
        return f"Error getting record: {e}"


@mcp.tool()
def search_records(table_name: str, formula: str) -> str:
    """Search records using an Airtable filterByFormula expression.

    Args:
        table_name: Name of the table.
        formula: Airtable formula string. Examples:
            {Stage}='Closed Won'
            {Amount}>50000
            {Sales Rep}='Alice Chen'
            {Status}!='Inactive'
    """
    try:
        records = client.search_records(table_name, formula)
        return json.dumps(
            {
                "total_records": len(records),
                "formula": formula,
                "records": records,
            },
            indent=2,
            default=str,
        )
    except Exception as e:
        logger.error(f"search_records error: {e}")
        return f"Error searching records: {e}"


@mcp.tool()
def aggregate_records(
    table_name: str,
    field: str,
    operation: str,
    group_by: str | None = None,
    formula: str | None = None,
) -> str:
    """Aggregate numeric field data from a table (sum, average, count, min, max).

    Optionally group results by another field for breakdowns like
    "total Amount by Stage" or "average Amount per Sales Rep".

    Args:
        table_name: Name of the table.
        field: Name of the numeric field to aggregate (e.g. "Amount", "Probability").
        operation: One of: sum, average, count, min, max.
        group_by: Optional field name to group results by (e.g. "Stage", "Sales Rep").
        formula: Optional filterByFormula to narrow records before aggregating.
    """
    try:
        valid_ops = {"sum", "average", "count", "min", "max"}
        op = operation.lower()
        if op not in valid_ops:
            return f"Invalid operation '{operation}'. Must be one of: {', '.join(sorted(valid_ops))}"

        records = client.list_records(table_name, formula=formula)

        if group_by:
            result = _aggregate_grouped(records, field, op, group_by)
        else:
            result = _aggregate_flat(records, field, op)

        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"aggregate_records error: {e}")
        return f"Error aggregating records: {e}"


@mcp.tool()
def create_record(table_name: str, fields_json: str) -> str:
    """Create a new record in a table.

    Args:
        table_name: Name of the table.
        fields_json: JSON string of field values.
            Example: {"Deal Name": "New Deal", "Amount": 50000, "Stage": "Prospecting"}
    """
    try:
        fields = json.loads(fields_json)
        record = client.create_record(table_name, fields)
        return json.dumps(record, indent=2, default=str)
    except json.JSONDecodeError as e:
        return f"Invalid JSON in fields_json: {e}"
    except Exception as e:
        logger.error(f"create_record error: {e}")
        return f"Error creating record: {e}"


@mcp.tool()
def update_record(table_name: str, record_id: str, fields_json: str) -> str:
    """Update an existing record's fields.

    Args:
        table_name: Name of the table.
        record_id: Airtable record ID (starts with "rec").
        fields_json: JSON string of fields to update.
            Example: {"Amount": 75000, "Stage": "Negotiation"}
    """
    try:
        fields = json.loads(fields_json)
        record = client.update_record(table_name, record_id, fields)
        return json.dumps(record, indent=2, default=str)
    except json.JSONDecodeError as e:
        return f"Invalid JSON in fields_json: {e}"
    except Exception as e:
        logger.error(f"update_record error: {e}")
        return f"Error updating record: {e}"


@mcp.tool()
def delete_record(table_name: str, record_id: str) -> str:
    """Delete a record from a table.

    Args:
        table_name: Name of the table.
        record_id: Airtable record ID (starts with "rec").
    """
    try:
        result = client.delete_record(table_name, record_id)
        return json.dumps(result, indent=2)
    except Exception as e:
        logger.error(f"delete_record error: {e}")
        return f"Error deleting record: {e}"


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    logger.info("Starting Airtable MCP Connector")
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
