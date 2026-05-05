"""Main Lambda-style orchestrator for Cloud Thrift."""

from __future__ import annotations

import json
import logging
import uuid
from pathlib import Path
from typing import Any

from action_executor import execute_recommendations
from audit_logger import log_to_dynamodb, read_recent_audit_records
from monitor import (
    collect_ec2_metrics,
    get_cost_data,
    list_ec2_instances,
    list_lambda_functions,
    list_rds_instances,
    list_unattached_ebs_volumes,
    load_demo_inventory,
)
from notifier import compose_email_body, send_email
from policy_engine import build_utilization_summary, generate_recommendations, load_policy
from report_generator import (
    aggregate_service_costs,
    build_report,
    generate_csv_report,
    generate_json_report,
    upload_to_s3,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class LocalContext:
    """Small context object that mimics AWS Lambda context for local runs."""

    def __init__(self) -> None:
        self.aws_request_id = "local-" + uuid.uuid4().hex[:12]
        self.function_name = "cloud-thrift-local"


def _deep_merge(base: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def _response(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    return {"statusCode": status_code, "body": json.dumps(body)}


def run_cloud_thrift(event: dict[str, Any] | None = None, context: Any | None = None) -> dict[str, Any]:
    """Execute one complete Cloud Thrift monitoring cycle."""

    event = event or {}
    context = context or LocalContext()
    request_id = getattr(context, "aws_request_id", "local-" + uuid.uuid4().hex[:12])

    config_path = Path(event.get("config_path", "config.json"))
    policy = load_policy(config_path)
    policy = _deep_merge(policy, event.get("policy_overrides", {}))

    mode = event.get("mode", "dry-run")
    dry_run = bool(event.get("dry_run", mode != "live"))
    source = event.get("source", policy.get("source", "demo"))
    region = event.get("region", policy.get("region", "ap-south-1"))
    policy["resource_types"] = event.get("resource_types", policy.get("resource_types", []))

    logger.info("Cloud Thrift run started: request=%s mode=%s source=%s", request_id, mode, source)

    instances = list_ec2_instances(region, source)
    ebs_volumes = list_unattached_ebs_volumes(region, source)
    rds_instances = list_rds_instances(region, source)
    lambda_functions = list_lambda_functions(region, source)
    cost_data = get_cost_data(days=int(policy.get("lookback_days", 7)) * 4, source=source)
    metrics = collect_ec2_metrics(instances, int(policy.get("lookback_days", 7)), region, source)

    recommendations = generate_recommendations(
        instances,
        metrics,
        ebs_volumes,
        policy,
        rds_instances=rds_instances,
        lambda_functions=lambda_functions,
    )
    action_results = execute_recommendations(
        recommendations,
        dry_run=dry_run,
        region=region,
        source=source,
        allow_aws_mutations=bool(policy.get("allow_aws_mutations", False)),
    )

    dynamodb_config = policy.get("dynamodb", {})
    for result in action_results:
        log_to_dynamodb(
            result,
            lambda_request_id=request_id,
            region=region,
            audit_log_path=policy.get("audit_log_path", "data/audit_log.jsonl"),
            dynamodb_enabled=bool(dynamodb_config.get("enabled", False)),
            table_name=dynamodb_config.get("table_name", "CloudThriftActionLogs"),
            ttl_days=int(dynamodb_config.get("ttl_days", 365)),
        )

    service_costs = aggregate_service_costs(cost_data)
    utilization_summary = build_utilization_summary(
        instances, metrics, ebs_volumes, rds_instances, lambda_functions, policy
    )
    account_id = load_demo_inventory().get("account_id", "unknown") if source == "demo" else "aws-account"
    report = build_report(
        account_id=account_id,
        region=region,
        execution_mode="Dry-Run" if dry_run else ("Live AWS" if source == "aws" else "Live Demo"),
        request_id=request_id,
        service_costs=service_costs,
        utilization_summary=utilization_summary,
        recommendations=recommendations,
        action_results=action_results,
        policy=policy,
    )

    reports_dir = Path(policy.get("reports_dir", "reports"))
    json_path = generate_json_report(report, reports_dir / f"cloudthrift_report_{request_id}.json")
    csv_path = generate_csv_report(action_results, reports_dir / f"cloudthrift_actions_{request_id}.csv")
    report_url = upload_to_s3(
        csv_path,
        policy.get("report_bucket", "cloud-thrift-reports"),
        f"reports/{Path(csv_path).name}",
        region,
        source,
    )

    notification_result = None
    notification = policy.get("notification", {})
    total_savings = report["Summary"]["TotalEstimatedSavings"]
    if notification.get("enabled", True):
        subject = (
            f"[Cloud Thrift] Optimization Complete - {len(action_results)} Actions | "
            f"${total_savings:.2f} Saved"
        )
        body = compose_email_body(action_results, report_url, total_savings)
        notification_result = send_email(
            subject,
            body,
            policy.get("admin_email", ""),
            send_real_email=bool(notification.get("send_real_email", False)),
            outbox_dir=policy.get("outbox_dir", "reports/outbox"),
        )

    return {
        "ExecutionMode": report["ExecutionMode"],
        "Source": source,
        "RequestId": request_id,
        "ReportPath": json_path,
        "CsvReportPath": csv_path,
        "ReportURL": report_url,
        "NotificationResult": notification_result,
        "summary": report["Summary"],
        "service_costs": service_costs,
        "utilization_summary": utilization_summary,
        "recommendations": recommendations,
        "action_results": action_results,
        "audit_records": read_recent_audit_records(policy.get("audit_log_path", "data/audit_log.jsonl")),
        "policy": {
            "idle_cpu_threshold": policy.get("idle_cpu_threshold"),
            "rds_cpu_threshold": policy.get("rds_cpu_threshold"),
            "lookback_days": policy.get("lookback_days"),
            "resource_types": policy.get("resource_types"),
        },
    }


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """AWS Lambda entry point."""

    try:
        return _response(200, run_cloud_thrift(event, context))
    except Exception as exc:  # pragma: no cover - defensive Lambda boundary
        logger.exception("Cloud Thrift execution failed")
        return _response(500, {"Error": str(exc)})


if __name__ == "__main__":
    print(json.dumps(run_cloud_thrift({"mode": "dry-run"}, LocalContext()), indent=2))
