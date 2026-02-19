"""Client abstraction for Airtable data access.

Provides a Protocol interface with two implementations:
- MockAirtableClient: serves realistic sample data (no network)
- RealAirtableClient: connects to a real Airtable base via pyairtable

The get_client() factory returns the appropriate client based on env vars.
"""

from __future__ import annotations

import copy
import datetime
import logging
import os
import random
import re
import string
from typing import Any, Protocol

logger = logging.getLogger(__name__)


class AirtableClient(Protocol):
    """Interface for Airtable data access."""

    def list_tables(self) -> list[dict[str, Any]]: ...

    def list_records(
        self,
        table_name: str,
        *,
        max_records: int | None = None,
        view: str | None = None,
        formula: str | None = None,
        fields: list[str] | None = None,
    ) -> list[dict[str, Any]]: ...

    def get_record(self, table_name: str, record_id: str) -> dict[str, Any]: ...

    def search_records(self, table_name: str, formula: str) -> list[dict[str, Any]]: ...

    def create_record(self, table_name: str, fields: dict[str, Any]) -> dict[str, Any]: ...

    def update_record(
        self, table_name: str, record_id: str, fields: dict[str, Any]
    ) -> dict[str, Any]: ...

    def delete_record(self, table_name: str, record_id: str) -> dict[str, Any]: ...


# ---------------------------------------------------------------------------
# Mock Client
# ---------------------------------------------------------------------------

class MockAirtableClient:
    """Mock client that serves realistic sample data without network calls.

    Data is deep-copied on init so create/update/delete work within a session
    but reset on server restart.
    """

    def __init__(self) -> None:
        from mock_data import MOCK_RECORDS, MOCK_TABLES

        self._tables = copy.deepcopy(MOCK_TABLES)
        self._records = copy.deepcopy(MOCK_RECORDS)
        logger.info("Mock mode active - using sample data")

    def _resolve_table(self, table_name: str) -> str:
        """Resolve table name case-insensitively. Returns the canonical name."""
        for name in self._records:
            if name.lower() == table_name.lower():
                return name
        available = list(self._records.keys())
        raise ValueError(f"Table '{table_name}' not found. Available tables: {available}")

    def _get_records(self, table_name: str) -> list[dict[str, Any]]:
        return self._records[self._resolve_table(table_name)]

    def list_tables(self) -> list[dict[str, Any]]:
        return [
            {
                "id": t["id"],
                "name": t["name"],
                "fields": t["fields"],
                "views": t["views"],
            }
            for t in self._tables.values()
        ]

    def list_records(
        self,
        table_name: str,
        *,
        max_records: int | None = None,
        view: str | None = None,
        formula: str | None = None,
        fields: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        records = self._get_records(table_name)

        if formula:
            records = self._apply_formula(records, formula)

        if fields:
            records = [
                {**r, "fields": {k: v for k, v in r["fields"].items() if k in fields}}
                for r in records
            ]

        if max_records is not None:
            records = records[:max_records]

        return records

    def get_record(self, table_name: str, record_id: str) -> dict[str, Any]:
        for r in self._get_records(table_name):
            if r["id"] == record_id:
                return r
        raise ValueError(f"Record '{record_id}' not found in table '{table_name}'")

    def search_records(self, table_name: str, formula: str) -> list[dict[str, Any]]:
        return self.list_records(table_name, formula=formula)

    def create_record(self, table_name: str, fields: dict[str, Any]) -> dict[str, Any]:
        records = self._get_records(table_name)
        new_id = "rec" + "".join(random.choices(string.ascii_letters + string.digits, k=14))
        new_record = {
            "id": new_id,
            "createdTime": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "fields": fields,
        }
        records.append(new_record)
        return new_record

    def update_record(
        self, table_name: str, record_id: str, fields: dict[str, Any]
    ) -> dict[str, Any]:
        record = self.get_record(table_name, record_id)
        record["fields"].update(fields)
        return record

    def delete_record(self, table_name: str, record_id: str) -> dict[str, Any]:
        records = self._get_records(table_name)
        for i, r in enumerate(records):
            if r["id"] == record_id:
                deleted = records.pop(i)
                return {"id": deleted["id"], "deleted": True}
        raise ValueError(f"Record '{record_id}' not found in table '{table_name}'")

    def _apply_formula(
        self, records: list[dict[str, Any]], formula: str
    ) -> list[dict[str, Any]]:
        """Simple formula parser for mock mode.

        Supports:
        - {Field}='value' (string equality)
        - {Field}=number (numeric equality)
        - {Field}!='value' (string inequality)
        - {Field}>number, {Field}<number, {Field}>=number, {Field}<=number
        """
        # String equality: {Field}='value' or {Field}="value"
        match = re.search(r"\{(.+?)\}\s*=\s*['\"](.+?)['\"]", formula)
        if match:
            field_name, value = match.group(1), match.group(2)
            return [r for r in records if str(r["fields"].get(field_name, "")) == value]

        # String inequality: {Field}!='value'
        match = re.search(r"\{(.+?)\}\s*!=\s*['\"](.+?)['\"]", formula)
        if match:
            field_name, value = match.group(1), match.group(2)
            return [r for r in records if str(r["fields"].get(field_name, "")) != value]

        # Numeric comparisons: {Field}>number, {Field}>=number, etc.
        match = re.search(r"\{(.+?)\}\s*(>=|<=|>|<|=)\s*(\d+(?:\.\d+)?)", formula)
        if match:
            field_name, op, value_str = match.group(1), match.group(2), match.group(3)
            value = float(value_str)
            ops = {
                "=": lambda a, b: a == b,
                ">": lambda a, b: a > b,
                "<": lambda a, b: a < b,
                ">=": lambda a, b: a >= b,
                "<=": lambda a, b: a <= b,
            }
            compare = ops[op]
            return [
                r
                for r in records
                if isinstance(r["fields"].get(field_name), (int, float))
                and compare(r["fields"][field_name], value)
            ]

        logger.warning(
            f"Mock mode: could not parse formula '{formula}', returning all records"
        )
        return records


# ---------------------------------------------------------------------------
# Real Client
# ---------------------------------------------------------------------------

class RealAirtableClient:
    """Client that connects to a real Airtable base via pyairtable."""

    def __init__(self, api_key: str, base_id: str) -> None:
        from pyairtable import Api

        self._api = Api(api_key)
        self._base_id = base_id
        self._base = self._api.base(base_id)
        logger.info(f"Connected to Airtable base: {base_id}")

    def _table(self, table_name: str):
        return self._api.table(self._base_id, table_name)

    def list_tables(self) -> list[dict[str, Any]]:
        result = []
        for t in self._base.tables():
            schema = t.schema()
            result.append(
                {
                    "id": schema.id,
                    "name": schema.name,
                    "fields": [
                        {"id": f.id, "name": f.name, "type": f.type}
                        for f in schema.fields
                    ],
                    "views": [
                        {"id": v.id, "name": v.name, "type": v.type}
                        for v in schema.views
                    ],
                }
            )
        return result

    def list_records(
        self,
        table_name: str,
        *,
        max_records: int | None = None,
        view: str | None = None,
        formula: str | None = None,
        fields: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        table = self._table(table_name)
        kwargs: dict[str, Any] = {}
        if max_records is not None:
            kwargs["max_records"] = max_records
        if view:
            kwargs["view"] = view
        if formula:
            kwargs["formula"] = formula
        if fields:
            kwargs["fields"] = fields

        records = table.all(**kwargs)
        return [
            {
                "id": r["id"],
                "createdTime": r.get("createdTime", ""),
                "fields": dict(r["fields"]),
            }
            for r in records
        ]

    def get_record(self, table_name: str, record_id: str) -> dict[str, Any]:
        r = self._table(table_name).get(record_id)
        return {
            "id": r["id"],
            "createdTime": r.get("createdTime", ""),
            "fields": dict(r["fields"]),
        }

    def search_records(self, table_name: str, formula: str) -> list[dict[str, Any]]:
        return self.list_records(table_name, formula=formula)

    def create_record(self, table_name: str, fields: dict[str, Any]) -> dict[str, Any]:
        r = self._table(table_name).create(fields)
        return {
            "id": r["id"],
            "createdTime": r.get("createdTime", ""),
            "fields": dict(r["fields"]),
        }

    def update_record(
        self, table_name: str, record_id: str, fields: dict[str, Any]
    ) -> dict[str, Any]:
        r = self._table(table_name).update(record_id, fields)
        return {
            "id": r["id"],
            "createdTime": r.get("createdTime", ""),
            "fields": dict(r["fields"]),
        }

    def delete_record(self, table_name: str, record_id: str) -> dict[str, Any]:
        r = self._table(table_name).delete(record_id)
        return {"id": r["id"], "deleted": r.get("deleted", True)}


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------

def get_client() -> MockAirtableClient | RealAirtableClient:
    """Return the appropriate client based on environment variables.

    Mock mode activates when:
      - MOCK_MODE=true is set, OR
      - AIRTABLE_PAT is not set

    Real mode requires:
      - AIRTABLE_PAT (personal access token)
      - AIRTABLE_BASE_ID (the base to connect to)
    """
    mock_mode = os.environ.get("MOCK_MODE", "").lower() == "true"
    api_key = os.environ.get("AIRTABLE_PAT", "")

    if mock_mode or not api_key:
        if not api_key and not mock_mode:
            logger.info("AIRTABLE_PAT not set - falling back to mock mode")
        return MockAirtableClient()

    base_id = os.environ.get("AIRTABLE_BASE_ID", "")
    if not base_id:
        raise ValueError(
            "AIRTABLE_BASE_ID must be set when using real Airtable mode. "
            "Set MOCK_MODE=true to use mock data instead."
        )
    return RealAirtableClient(api_key, base_id)
