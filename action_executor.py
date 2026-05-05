"""Action executor module for Cloud Thrift."""

from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)


def _timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _load_boto3():
    try:
        import boto3  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Boto3 is required for real AWS action execution.") from exc
    return boto3


def _mutation_allowed(allow_aws_mutations: bool) -> bool:
    env_flag = os.getenv("CLOUD_THRIFT_ALLOW_MUTATIONS", "").lower() == "true"
    return bool(allow_aws_mutations and env_flag)


def stop_instance(
    instance_id: str,
    dry_run: bool = True,
    region: str = "ap-south-1",
    source: str = "demo",
    allow_aws_mutations: bool = False,
) -> dict[str, Any]:
    """Stop an idle EC2 instance or simulate the operation safely."""

    if dry_run:
        status = "DryRun"
        message = f"Would stop EC2 instance {instance_id}"
    elif source != "aws":
        status = "Simulated"
        message = f"Simulated stop for EC2 instance {instance_id}"
    elif not _mutation_allowed(allow_aws_mutations):
        status = "Blocked"
        message = "Real AWS stop blocked; set config allow_aws_mutations and CLOUD_THRIFT_ALLOW_MUTATIONS=true"
    else:
        boto3 = _load_boto3()
        response = boto3.client("ec2", region_name=region).stop_instances(InstanceIds=[instance_id])
        status = "Success"
        message = response["StoppingInstances"][0]["CurrentState"]["Name"]

    return {
        "ResourceId": instance_id,
        "InstanceId": instance_id,
        "ResourceType": "EC2",
        "ActionType": "STOP",
        "Status": status,
        "Message": message,
        "Timestamp": _timestamp(),
    }


def create_ebs_snapshot(
    volume_id: str,
    region: str = "ap-south-1",
    source: str = "demo",
    allow_aws_mutations: bool = False,
) -> str:
    """Create a safety snapshot or return a deterministic demo snapshot id."""

    if source != "aws" or not _mutation_allowed(allow_aws_mutations):
        return "snap-demo-" + uuid.uuid5(uuid.NAMESPACE_DNS, volume_id).hex[:12]

    boto3 = _load_boto3()
    response = boto3.client("ec2", region_name=region).create_snapshot(
        VolumeId=volume_id,
        Description=f"CloudThrift safety snapshot - {volume_id} - {datetime.now(timezone.utc).date()}",
    )
    return str(response["SnapshotId"])


def delete_ebs_volume(
    volume_id: str,
    dry_run: bool = True,
    region: str = "ap-south-1",
    source: str = "demo",
    allow_aws_mutations: bool = False,
) -> dict[str, Any]:
    """Delete an unattached EBS volume after snapshot protection."""

    if dry_run:
        return {
            "ResourceId": volume_id,
            "VolumeId": volume_id,
            "ResourceType": "EBS",
            "ActionType": "DELETE",
            "Status": "DryRun",
            "Message": f"Would snapshot and delete EBS volume {volume_id}",
            "SnapshotId": "N/A",
            "Timestamp": _timestamp(),
        }

    snapshot_id = create_ebs_snapshot(volume_id, region, source, allow_aws_mutations)
    if source != "aws":
        status = "Simulated"
        message = f"Simulated EBS delete after safety snapshot {snapshot_id}"
    elif not _mutation_allowed(allow_aws_mutations):
        status = "Blocked"
        message = "Real AWS delete blocked; mutation safety flag is not enabled"
    else:
        boto3 = _load_boto3()
        boto3.client("ec2", region_name=region).delete_volume(VolumeId=volume_id)
        status = "Success"
        message = f"Deleted volume after snapshot {snapshot_id}"

    return {
        "ResourceId": volume_id,
        "VolumeId": volume_id,
        "ResourceType": "EBS",
        "ActionType": "DELETE",
        "Status": status,
        "Message": message,
        "SnapshotId": snapshot_id,
        "Timestamp": _timestamp(),
    }


def stop_rds_instance(db_identifier: str, dry_run: bool = True) -> dict[str, Any]:
    """Return a safe RDS stop result for the local project demo."""

    return {
        "ResourceId": db_identifier,
        "DBInstanceIdentifier": db_identifier,
        "ResourceType": "RDS",
        "ActionType": "STOP_RDS",
        "Status": "DryRun" if dry_run else "Simulated",
        "Message": (
            f"Would stop RDS instance {db_identifier}"
            if dry_run
            else f"Simulated stop for RDS instance {db_identifier}"
        ),
        "Timestamp": _timestamp(),
    }


def review_lambda_function(function_name: str, dry_run: bool = True) -> dict[str, Any]:
    """Return a Lambda review action result."""

    return {
        "ResourceId": function_name,
        "FunctionName": function_name,
        "ResourceType": "Lambda",
        "ActionType": "REVIEW_LAMBDA",
        "Status": "DryRun" if dry_run else "Simulated",
        "Message": (
            f"Would mark Lambda function {function_name} for cleanup review"
            if dry_run
            else f"Simulated cleanup review for Lambda function {function_name}"
        ),
        "Timestamp": _timestamp(),
    }


def execute_recommendations(
    recommendations: list[dict[str, Any]],
    dry_run: bool = True,
    region: str = "ap-south-1",
    source: str = "demo",
    allow_aws_mutations: bool = False,
) -> list[dict[str, Any]]:
    """Execute recommendations in priority order."""

    results: list[dict[str, Any]] = []
    for recommendation in recommendations:
        action = recommendation.get("Action")
        resource_id = str(recommendation.get("ResourceID"))

        if action == "STOP":
            result = stop_instance(resource_id, dry_run, region, source, allow_aws_mutations)
        elif action == "DELETE":
            result = delete_ebs_volume(resource_id, dry_run, region, source, allow_aws_mutations)
        elif action == "STOP_RDS":
            result = stop_rds_instance(resource_id, dry_run)
        elif action == "REVIEW_LAMBDA":
            result = review_lambda_function(resource_id, dry_run)
        else:
            result = {
                "ResourceId": resource_id,
                "ResourceType": recommendation.get("ResourceType", "Unknown"),
                "ActionType": str(action),
                "Status": "Skipped",
                "Message": f"Unsupported action {action}",
                "Timestamp": _timestamp(),
            }

        result["EstimatedSavings"] = float(recommendation.get("EstimatedMonthlySavings", 0))
        result["ResourceName"] = recommendation.get("ResourceName", resource_id)
        result["Reason"] = recommendation.get("Reason", "")
        result["Priority"] = recommendation.get("Priority")
        results.append(result)

    logger.info("Processed %s recommendation actions", len(results))
    return results
