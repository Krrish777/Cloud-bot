"""Report generation module for Cloud Thrift."""

from __future__ import annotations

import csv
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def aggregate_service_costs(cost_data: list[dict[str, Any]]) -> dict[str, float]:
    """Aggregate Cost Explorer data by AWS service name."""

    service_totals: dict[str, float] = {}
    for result in cost_data:
        for group in result.get("Groups", []):
            service = group.get("Keys", ["Unknown"])[0]
            amount = float(group.get("Metrics", {}).get("UnblendedCost", {}).get("Amount", 0))
            service_totals[service] = round(service_totals.get(service, 0.0) + amount, 2)
    return dict(sorted(service_totals.items(), key=lambda item: item[1], reverse=True))


def build_summary(
    service_costs: dict[str, float],
    recommendations: list[dict[str, Any]],
    action_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build the executive summary section for dashboard and reports."""

    total_spend = round(sum(service_costs.values()), 2)
    total_savings = round(sum(float(item.get("EstimatedSavings", 0)) for item in action_results), 2)
    successful = sum(1 for item in action_results if item.get("Status") in {"Success", "Simulated", "DryRun"})
    failed = sum(1 for item in action_results if item.get("Status") == "Failed")
    return {
        "TotalSpend": total_spend,
        "TotalEstimatedSavings": total_savings,
        "RecommendationsCount": len(recommendations),
        "ActionsCount": len(action_results),
        "SuccessfulActions": successful,
        "FailedActions": failed,
        "TopCostDrivers": list(service_costs.items())[:3],
    }


def generate_csv_report(
    action_results: list[dict[str, Any]], output_path: str | Path | None = None
) -> str:
    """Generate a CSV report of all executed optimization actions."""

    if output_path is None:
        output_path = Path("reports") / f"cloudthrift_actions_{uuid.uuid4().hex[:8]}.csv"
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    fieldnames = [
        "ResourceId",
        "ResourceName",
        "ResourceType",
        "ActionType",
        "Status",
        "EstimatedSavings",
        "Timestamp",
        "SnapshotId",
        "Message",
    ]
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for result in action_results:
            writer.writerow(result)
    return str(output)


def generate_json_report(report: dict[str, Any], output_path: str | Path | None = None) -> str:
    """Persist a structured JSON cost analytics report."""

    if output_path is None:
        output_path = Path("reports") / f"cloudthrift_report_{uuid.uuid4().hex[:8]}.json"
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2)
    return str(output)


def build_report(
    account_id: str,
    region: str,
    execution_mode: str,
    request_id: str,
    service_costs: dict[str, float],
    utilization_summary: dict[str, int],
    recommendations: list[dict[str, Any]],
    action_results: list[dict[str, Any]],
    policy: dict[str, Any],
) -> dict[str, Any]:
    """Create the full cost analytics report structure described in the report."""

    summary = build_summary(service_costs, recommendations, action_results)
    generated_at = (
        datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    )
    return {
        "ReportID": str(uuid.uuid4()),
        "GeneratedAt": generated_at,
        "AccountID": account_id,
        "Region": region,
        "ExecutionMode": execution_mode,
        "RequestID": request_id,
        "Policy": {
            "idle_cpu_threshold": policy.get("idle_cpu_threshold"),
            "lookback_days": policy.get("lookback_days"),
            "resource_types": policy.get("resource_types"),
        },
        "Summary": summary,
        "ServiceCostBreakdown": service_costs,
        "ResourceUtilizationSummary": utilization_summary,
        "Recommendations": recommendations,
        "ActionResults": action_results,
    }


def upload_to_s3(
    file_path: str | Path,
    bucket: str,
    key: str,
    region: str = "ap-south-1",
    source: str = "demo",
) -> str | None:
    """Upload report to S3 or return a local demo report URL."""

    if source != "aws":
        return f"/reports/{Path(file_path).name}"

    try:
        import boto3  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Boto3 is required for S3 upload.") from exc

    s3 = boto3.client("s3", region_name=region)
    s3.upload_file(str(file_path), bucket, key)
    return s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=3600,
    )
