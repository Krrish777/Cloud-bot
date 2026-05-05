"""Notification module for Cloud Thrift."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SENDER = "cloudthrift@yourdomain.com"
SES_REGION = "us-east-1"


def compose_email_body(
    action_results: list[dict[str, Any]], report_url: str | None, total_savings: float
) -> str:
    """Compose a structured plain-text email notification."""

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    actions_summary = "\n".join(
        [
            f"- {item.get('ResourceId', 'N/A')} | {item.get('ActionType')} | "
            f"{item.get('Status')} | ${float(item.get('EstimatedSavings', 0)):.2f}/mo"
            for item in action_results
        ]
    )
    return f"""Cloud Thrift - Autonomous Cost Optimization Report

Execution Time: {timestamp}

SUMMARY
Total Actions Processed: {len(action_results)}
Total Estimated Monthly Savings: ${total_savings:.2f}

OPTIMIZATION ACTIONS
{actions_summary or 'No optimization actions generated.'}

FULL REPORT DOWNLOAD
{report_url or 'Report upload skipped.'}
"""


def write_local_email(subject: str, body: str, to_email: str, outbox_dir: str | Path) -> str:
    """Write an email notification to a local outbox for demo mode."""

    outbox = Path(outbox_dir)
    outbox.mkdir(parents=True, exist_ok=True)
    path = outbox / f"cloudthrift_email_{uuid.uuid4().hex[:8]}.txt"
    with path.open("w", encoding="utf-8") as handle:
        handle.write(f"To: {to_email}\n")
        handle.write(f"From: {SENDER}\n")
        handle.write(f"Subject: {subject}\n\n")
        handle.write(body)
    return str(path)


def send_email(
    subject: str,
    body: str,
    to_email: str,
    send_real_email: bool = False,
    outbox_dir: str | Path = "reports/outbox",
) -> str | None:
    """Send optimization notification through SES or local outbox."""

    if not to_email:
        return None
    if not send_real_email:
        return write_local_email(subject, body, to_email, outbox_dir)

    try:
        import boto3  # type: ignore
    except ImportError as exc:
        raise RuntimeError("Boto3 is required for SES email delivery.") from exc

    response = boto3.client("ses", region_name=SES_REGION).send_email(
        Source=SENDER,
        Destination={"ToAddresses": [to_email]},
        Message={
            "Subject": {"Data": subject, "Charset": "UTF-8"},
            "Body": {"Text": {"Data": body, "Charset": "UTF-8"}},
        },
    )
    return str(response["MessageId"])
