"""Resource monitoring module for Cloud Thrift.

The default implementation runs against bundled demo data so the project works
without AWS credentials. Set source="aws" to use Boto3 read-only discovery.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_INVENTORY_PATH = BASE_DIR / "data" / "sample_inventory.json"


def _load_boto3():
    try:
        import boto3  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "Boto3 is required for source='aws'. Install boto3 or run with source='demo'."
        ) from exc
    return boto3


def load_demo_inventory(path: str | Path = DEFAULT_INVENTORY_PATH) -> dict[str, Any]:
    """Load deterministic sample AWS inventory used by the local demo."""

    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def list_ec2_instances(region: str = "ap-south-1", source: str = "demo") -> list[dict[str, Any]]:
    """Enumerate running EC2 instances."""

    if source == "demo":
        inventory = load_demo_inventory()
        return [
            {
                "InstanceId": item["InstanceId"],
                "Name": item.get("Name", item["InstanceId"]),
                "InstanceType": item.get("InstanceType", "unknown"),
                "LaunchTime": item.get("LaunchTime", ""),
                "AvailabilityZone": item.get("AvailabilityZone", region),
                "Region": region,
                "Environment": item.get("Environment", "unknown"),
                "Owner": item.get("Owner", "unknown"),
                "HourlyRate": item.get("HourlyRate"),
                "State": item.get("State", "running"),
                "Tags": item.get("Tags", {}),
            }
            for item in inventory.get("instances", [])
            if item.get("State") == "running"
        ]

    boto3 = _load_boto3()
    ec2 = boto3.client("ec2", region_name=region)
    response = ec2.describe_instances(
        Filters=[{"Name": "instance-state-name", "Values": ["running"]}]
    )
    instances: list[dict[str, Any]] = []
    for reservation in response.get("Reservations", []):
        for instance in reservation.get("Instances", []):
            tags = {tag["Key"]: tag["Value"] for tag in instance.get("Tags", [])}
            instances.append(
                {
                    "InstanceId": instance["InstanceId"],
                    "Name": tags.get("Name", instance["InstanceId"]),
                    "InstanceType": instance["InstanceType"],
                    "LaunchTime": instance["LaunchTime"].isoformat(),
                    "AvailabilityZone": instance["Placement"]["AvailabilityZone"],
                    "Region": region,
                    "Environment": tags.get("Environment", "unknown"),
                    "Owner": tags.get("Owner", "unknown"),
                    "State": instance["State"]["Name"],
                    "Tags": tags,
                }
            )
    logger.info("Discovered %s running EC2 instances", len(instances))
    return instances


def get_cpu_metrics(
    instance_id: str,
    lookback_days: int = 7,
    region: str = "ap-south-1",
    source: str = "demo",
) -> float:
    """Retrieve average EC2 CPU utilization for the configured lookback period."""

    if source == "demo":
        inventory = load_demo_inventory()
        for item in inventory.get("instances", []):
            if item.get("InstanceId") == instance_id:
                return round(float(item.get("AvgCPU", 0.0)), 2)
        return 0.0

    boto3 = _load_boto3()
    cloudwatch = boto3.client("cloudwatch", region_name=region)
    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(days=lookback_days)
    response = cloudwatch.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[{"Name": "InstanceId", "Value": instance_id}],
        StartTime=start_time,
        EndTime=end_time,
        Period=86400,
        Statistics=["Average"],
    )
    datapoints = response.get("Datapoints", [])
    if not datapoints:
        logger.warning("No CloudWatch CPU datapoints found for %s", instance_id)
        return 0.0
    return round(sum(float(point["Average"]) for point in datapoints) / len(datapoints), 2)


def collect_ec2_metrics(
    instances: list[dict[str, Any]],
    lookback_days: int = 7,
    region: str = "ap-south-1",
    source: str = "demo",
) -> dict[str, float]:
    """Collect average CPU metrics for discovered EC2 instances."""

    return {
        item["InstanceId"]: get_cpu_metrics(item["InstanceId"], lookback_days, region, source)
        for item in instances
    }


def list_unattached_ebs_volumes(
    region: str = "ap-south-1", source: str = "demo"
) -> list[dict[str, Any]]:
    """Identify EBS volumes in available/unattached state."""

    if source == "demo":
        inventory = load_demo_inventory()
        return [
            {
                "VolumeId": item["VolumeId"],
                "Name": item.get("Name", item["VolumeId"]),
                "Size": item.get("Size", 0),
                "VolumeType": item.get("VolumeType", "gp3"),
                "Status": item.get("Status", "available"),
                "CreateTime": item.get("CreateTime", ""),
                "Region": region,
                "MonthlyRatePerGb": item.get("MonthlyRatePerGb"),
                "Encrypted": item.get("Encrypted", False),
            }
            for item in inventory.get("ebs_volumes", [])
            if item.get("Status") == "available"
        ]

    boto3 = _load_boto3()
    ec2 = boto3.client("ec2", region_name=region)
    response = ec2.describe_volumes(Filters=[{"Name": "status", "Values": ["available"]}])
    volumes: list[dict[str, Any]] = []
    for volume in response.get("Volumes", []):
        tags = {tag["Key"]: tag["Value"] for tag in volume.get("Tags", [])}
        volumes.append(
            {
                "VolumeId": volume["VolumeId"],
                "Name": tags.get("Name", volume["VolumeId"]),
                "Size": volume["Size"],
                "VolumeType": volume["VolumeType"],
                "Status": volume["State"],
                "CreateTime": volume["CreateTime"].isoformat(),
                "Region": region,
                "Encrypted": volume.get("Encrypted", False),
            }
        )
    return volumes


def list_rds_instances(region: str = "ap-south-1", source: str = "demo") -> list[dict[str, Any]]:
    """Discover RDS instances and include CPU averages where available."""

    if source == "demo":
        return load_demo_inventory().get("rds_instances", [])

    boto3 = _load_boto3()
    client = boto3.client("rds", region_name=region)
    response = client.describe_db_instances()
    return [
        {
            "DBInstanceIdentifier": item["DBInstanceIdentifier"],
            "Engine": item.get("Engine", ""),
            "DBInstanceClass": item.get("DBInstanceClass", ""),
            "DBInstanceStatus": item.get("DBInstanceStatus", ""),
            "AllocatedStorage": item.get("AllocatedStorage", 0),
            "AvgCPU": 0.0,
        }
        for item in response.get("DBInstances", [])
    ]


def list_lambda_functions(region: str = "ap-south-1", source: str = "demo") -> list[dict[str, Any]]:
    """Discover Lambda functions and include invocation counts where available."""

    if source == "demo":
        return load_demo_inventory().get("lambda_functions", [])

    boto3 = _load_boto3()
    client = boto3.client("lambda", region_name=region)
    functions: list[dict[str, Any]] = []
    paginator = client.get_paginator("list_functions")
    for page in paginator.paginate():
        for item in page.get("Functions", []):
            functions.append(
                {
                    "FunctionName": item["FunctionName"],
                    "Runtime": item.get("Runtime", ""),
                    "MemorySize": item.get("MemorySize", 0),
                    "LastModified": item.get("LastModified", ""),
                    "Invocations": 0,
                    "MonthlyCost": 0,
                }
            )
    return functions


def get_cost_data(days: int = 30, region: str = "us-east-1", source: str = "demo") -> list[dict[str, Any]]:
    """Retrieve service-level billing data in Cost Explorer-like format."""

    if source == "demo":
        inventory = load_demo_inventory()
        end_date = datetime.now(timezone.utc).date()
        start_date = end_date - timedelta(days=days)
        return [
            {
                "TimePeriod": {"Start": start_date.isoformat(), "End": end_date.isoformat()},
                "Groups": [
                    {
                        "Keys": [item["Service"]],
                        "Metrics": {
                            "UnblendedCost": {
                                "Amount": str(item["Amount"]),
                                "Unit": item.get("Unit", "USD"),
                            }
                        },
                    }
                    for item in inventory.get("costs", [])
                ],
            }
        ]

    boto3 = _load_boto3()
    client = boto3.client("ce", region_name="us-east-1")
    end_date = datetime.now(timezone.utc).date()
    start_date = end_date - timedelta(days=days)
    response = client.get_cost_and_usage(
        TimePeriod={"Start": start_date.isoformat(), "End": end_date.isoformat()},
        Granularity="MONTHLY",
        Metrics=["UnblendedCost"],
        GroupBy=[{"Type": "DIMENSION", "Key": "SERVICE"}],
    )
    return response.get("ResultsByTime", [])
