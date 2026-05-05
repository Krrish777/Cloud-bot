"""Policy engine module for Cloud Thrift."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

HOURS_PER_MONTH = 720
RESOURCE_PRIORITY = {"EC2": 1, "RDS": 2, "EBS": 3, "Lambda": 4, "S3": 5}


def load_policy(config_path: str | Path = "config.json") -> dict[str, Any]:
    """Load and parse the JSON policy configuration file."""

    with Path(config_path).open("r", encoding="utf-8") as handle:
        policy = json.load(handle)
    logger.info("Policy configuration loaded from %s", config_path)
    return policy


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _resource_id(resource: str | dict[str, Any], key: str) -> str:
    if isinstance(resource, str):
        return resource
    return str(resource.get(key, "unknown"))


def _resource_name(resource: str | dict[str, Any], fallback: str) -> str:
    if isinstance(resource, str):
        return resource
    return str(resource.get("Name") or resource.get("FunctionName") or fallback)


def _hourly_rate(resource: str | dict[str, Any], policy: dict[str, Any], default_key: str) -> float:
    resource_id = resource if isinstance(resource, str) else resource.get("InstanceId", "")
    specific_key = f"hourly_rate_{resource_id}"
    if specific_key in policy:
        return float(policy[specific_key])
    if isinstance(resource, dict) and resource.get("HourlyRate") is not None:
        return float(resource["HourlyRate"])
    return float(policy.get(default_key, policy.get("hourly_rate", 0.096)))


def evaluate_ec2(
    instance: str | dict[str, Any], avg_cpu: float, policy: dict[str, Any]
) -> dict[str, Any] | None:
    """Evaluate one EC2 instance against the idle CPU threshold."""

    threshold = float(policy.get("idle_cpu_threshold", 5.0))
    if float(avg_cpu) >= threshold:
        return None

    instance_id = _resource_id(instance, "InstanceId")
    hourly_rate = _hourly_rate(instance, policy, "hourly_rate")
    savings = round(hourly_rate * HOURS_PER_MONTH, 2)
    return {
        "ResourceID": instance_id,
        "ResourceType": "EC2",
        "ResourceName": _resource_name(instance, instance_id),
        "Reason": f"Average CPU utilization {avg_cpu}% is below idle threshold {threshold}%",
        "Action": policy.get("action_type", "STOP"),
        "Risk": "Low" if isinstance(instance, dict) and instance.get("Environment") != "prod" else "Medium",
        "EstimatedMonthlySavings": savings,
        "GeneratedTimestamp": _now(),
        "Metrics": {"AvgCPU": round(float(avg_cpu), 2), "Threshold": threshold},
    }


def evaluate_ebs(
    volume: str | dict[str, Any], volume_size_gb: int | float | None, policy: dict[str, Any]
) -> dict[str, Any]:
    """Recommend deleting an unattached EBS volume after safety snapshot."""

    volume_id = _resource_id(volume, "VolumeId")
    if volume_size_gb is None and isinstance(volume, dict):
        volume_size_gb = volume.get("Size", 0)
    size = float(volume_size_gb or 0)
    rate = (
        float(volume.get("MonthlyRatePerGb"))
        if isinstance(volume, dict) and volume.get("MonthlyRatePerGb") is not None
        else float(policy.get("ebs_rate_per_gb", 0.08))
    )
    savings = round(size * rate, 2)
    return {
        "ResourceID": volume_id,
        "ResourceType": "EBS",
        "ResourceName": _resource_name(volume, volume_id),
        "Reason": f"Volume is unattached and wasting {int(size)}GB of {volume.get('VolumeType', 'gp3') if isinstance(volume, dict) else 'gp3'} storage",
        "Action": "DELETE",
        "Risk": "Medium",
        "EstimatedMonthlySavings": savings,
        "GeneratedTimestamp": _now(),
        "Metrics": {"SizeGB": size, "MonthlyRatePerGb": rate},
    }


def evaluate_rds(db_instance: dict[str, Any], policy: dict[str, Any]) -> dict[str, Any] | None:
    """Evaluate RDS instances for stop recommendations in non-production environments."""

    avg_cpu = float(db_instance.get("AvgCPU", 0.0))
    threshold = float(policy.get("rds_cpu_threshold", 10.0))
    if avg_cpu >= threshold or db_instance.get("Environment") == "prod":
        return None

    identifier = str(db_instance.get("DBInstanceIdentifier", "unknown"))
    hourly_rate = float(db_instance.get("HourlyRate", policy.get("rds_hourly_rate", 0.24)))
    return {
        "ResourceID": identifier,
        "ResourceType": "RDS",
        "ResourceName": identifier,
        "Reason": f"Average CPU utilization {avg_cpu}% is below RDS threshold {threshold}% for a non-production database",
        "Action": "STOP_RDS",
        "Risk": "Medium",
        "EstimatedMonthlySavings": round(hourly_rate * HOURS_PER_MONTH, 2),
        "GeneratedTimestamp": _now(),
        "Metrics": {"AvgCPU": avg_cpu, "Threshold": threshold},
    }


def evaluate_lambda(function: dict[str, Any], policy: dict[str, Any]) -> dict[str, Any] | None:
    """Evaluate Lambda functions with no invocation activity."""

    invocations = int(function.get("Invocations", 0))
    threshold = int(policy.get("lambda_invocation_threshold", 1))
    if invocations >= threshold:
        return None

    name = str(function.get("FunctionName", "unknown"))
    savings = float(function.get("MonthlyCost", policy.get("lambda_idle_monthly_savings", 3.0)))
    return {
        "ResourceID": name,
        "ResourceType": "Lambda",
        "ResourceName": name,
        "Reason": f"Function has {invocations} invocations in the lookback window",
        "Action": "REVIEW_LAMBDA",
        "Risk": "Low",
        "EstimatedMonthlySavings": round(savings, 2),
        "GeneratedTimestamp": _now(),
        "Metrics": {"Invocations": invocations, "Threshold": threshold},
    }


def generate_recommendations(
    instances: list[dict[str, Any]],
    metrics: dict[str, float],
    ebs_volumes: list[dict[str, Any]],
    policy: dict[str, Any],
    rds_instances: list[dict[str, Any]] | None = None,
    lambda_functions: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    """Generate prioritized optimization recommendations."""

    enabled = set(policy.get("resource_types", ["EC2", "EBS", "RDS", "Lambda"]))
    recommendations: list[dict[str, Any]] = []

    if "EC2" in enabled:
        for instance in instances:
            avg_cpu = metrics.get(instance["InstanceId"], 0.0)
            recommendation = evaluate_ec2(instance, avg_cpu, policy)
            if recommendation:
                recommendations.append(recommendation)

    if "EBS" in enabled:
        for volume in ebs_volumes:
            recommendations.append(evaluate_ebs(volume, volume.get("Size", 0), policy))

    if "RDS" in enabled:
        for db_instance in rds_instances or []:
            recommendation = evaluate_rds(db_instance, policy)
            if recommendation:
                recommendations.append(recommendation)

    if "Lambda" in enabled:
        for function in lambda_functions or []:
            recommendation = evaluate_lambda(function, policy)
            if recommendation:
                recommendations.append(recommendation)

    recommendations.sort(
        key=lambda item: (
            -float(item.get("EstimatedMonthlySavings", 0)),
            RESOURCE_PRIORITY.get(item.get("ResourceType", ""), 99),
            item.get("ResourceID", ""),
        )
    )
    for index, item in enumerate(recommendations, start=1):
        item["Priority"] = index
    logger.info("Generated %s recommendations", len(recommendations))
    return recommendations


def build_utilization_summary(
    instances: list[dict[str, Any]],
    metrics: dict[str, float],
    ebs_volumes: list[dict[str, Any]],
    rds_instances: list[dict[str, Any]],
    lambda_functions: list[dict[str, Any]],
    policy: dict[str, Any],
) -> dict[str, int]:
    """Build dashboard-friendly resource state counts."""

    threshold = float(policy.get("idle_cpu_threshold", 5.0))
    rds_threshold = float(policy.get("rds_cpu_threshold", 10.0))
    summary = {"Active": 0, "Idle": 0, "Stopped": 0, "Unattached": 0}

    for instance in instances:
        if instance.get("State") == "stopped":
            summary["Stopped"] += 1
        elif metrics.get(instance["InstanceId"], 0.0) < threshold:
            summary["Idle"] += 1
        else:
            summary["Active"] += 1

    summary["Unattached"] += len(ebs_volumes)

    for db_instance in rds_instances:
        if db_instance.get("DBInstanceStatus") != "available":
            summary["Stopped"] += 1
        elif float(db_instance.get("AvgCPU", 0.0)) < rds_threshold and db_instance.get("Environment") != "prod":
            summary["Idle"] += 1
        else:
            summary["Active"] += 1

    for function in lambda_functions:
        if int(function.get("Invocations", 0)) < int(policy.get("lambda_invocation_threshold", 1)):
            summary["Idle"] += 1
        else:
            summary["Active"] += 1

    return summary
