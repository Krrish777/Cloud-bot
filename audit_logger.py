"""Audit logging module for Cloud Thrift."""

from __future__ import annotations

import json
import time
import uuid
from decimal import Decimal
from pathlib import Path
from typing import Any


def build_audit_record(
    action_result: dict[str, Any],
    lambda_request_id: str = "",
    ttl_days: int = 365,
) -> dict[str, Any]:
    """Create an audit record matching the DynamoDB table design."""

    resource_id = (
        action_result.get("ResourceId")
        or action_result.get("InstanceId")
        or action_result.get("VolumeId")
        or action_result.get("DBInstanceIdentifier")
        or action_result.get("FunctionName")
        or "Unknown"
    )
    return {
        "LogID": str(uuid.uuid4()),
        "ResourceID": resource_id,
        "ActionType": action_result.get("ActionType", "Unknown"),
        "ExecutionStatus": action_result.get("Status", "Unknown"),
        "ExecutionTimestamp": action_result.get("Timestamp", ""),
        "SavingsAchieved": float(action_result.get("EstimatedSavings", 0)),
        "LambdaRequestID": lambda_request_id,
        "SnapshotID": action_result.get("SnapshotId", "N/A"),
        "TTL": int(time.time()) + ttl_days * 24 * 60 * 60,
    }


def append_local_audit_record(record: dict[str, Any], audit_log_path: str | Path) -> str:
    """Append one audit record to a local JSONL ledger for demo mode."""

    path = Path(audit_log_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record) + "\n")
    return str(record["LogID"])


def write_dynamodb_record(record: dict[str, Any], table_name: str, region: str) -> str:
    """Write one audit record to DynamoDB."""

    try:
        import boto3  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Boto3 is required for DynamoDB audit logging.") from exc

    item = dict(record)
    item["SavingsAchieved"] = Decimal(str(item["SavingsAchieved"]))
    boto3.resource("dynamodb", region_name=region).Table(table_name).put_item(Item=item)
    return str(record["LogID"])


def log_to_dynamodb(
    action_result: dict[str, Any],
    lambda_request_id: str = "",
    region: str = "ap-south-1",
    audit_log_path: str | Path = "data/audit_log.jsonl",
    dynamodb_enabled: bool = False,
    table_name: str = "CloudThriftActionLogs",
    ttl_days: int = 365,
) -> str:
    """Persist an audit record locally or to DynamoDB depending on configuration."""

    record = build_audit_record(action_result, lambda_request_id, ttl_days)
    if dynamodb_enabled:
        return write_dynamodb_record(record, table_name, region)
    return append_local_audit_record(record, audit_log_path)


def read_recent_audit_records(audit_log_path: str | Path, limit: int = 20) -> list[dict[str, Any]]:
    """Read recent audit records from the local JSONL ledger."""

    path = Path(audit_log_path)
    if not path.exists():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows[-limit:]
