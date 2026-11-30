"""
backend/src/aiops_handler.py - Automated Incident Diagnostics & Root Cause Analysis

Triggered by: Amazon EventBridge (CloudWatch Alarm State Change)
Actions:
  1. Parses the alarm event and extracts metric thresholds and affected dimensions.
  2. Queries Amazon Bedrock Knowledge Base with an automated incident prompt.
  3. Extracts grounded runbook citations and diagnostic commands.
  4. Publishes a structured Root Cause Analysis (RCA) dispatch to Amazon SNS.
"""

import json
import logging
import os
from typing import Dict, Any, Optional

import boto3
from botocore.exceptions import ClientError

try:
    from src.kb_service import BedrockKBService
    from src.response_formatter import format_citations
except ImportError:
    from kb_service import BedrockKBService
    from response_formatter import format_citations

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialized once during cold start
kb_service = BedrockKBService(
    region=os.environ.get("BEDROCK_REGION") or os.environ.get("AWS_REGION", "ap-south-1"),
    kb_id=os.environ.get("KNOWLEDGE_BASE_ID", ""),
    model_arn=os.environ.get(
        "BEDROCK_MODEL_ARN",
        "arn:aws:bedrock:ap-south-1:713881796636:inference-profile/apac.amazon.nova-lite-v1:0"
    )
)

sns_client = boto3.client(
    "sns",
    region_name=os.environ.get("BEDROCK_REGION") or os.environ.get("AWS_REGION", "ap-south-1")
)


def parse_alarm_event(event: Dict[str, Any]) -> Dict[str, Any]:
    """
    Parses EventBridge CloudWatch Alarm State Change event or direct payload.
    """
    detail = event.get("detail", {})

    # Check if this is an EventBridge CloudWatch event
    if "alarmName" in detail:
        alarm_name = detail.get("alarmName", "UnknownAlarm")
        state_info = detail.get("state", {})
        state = state_info.get("value", "ALARM")
        reason = state_info.get("reason", "Threshold breached")
        timestamp = state_info.get("timestamp", event.get("time", "N/A"))
        config = detail.get("configuration", {})
        description = config.get("description", "No description provided")
        
        # Extract metrics and dimensions if available
        dimensions = {}
        for metric_obj in config.get("metrics", []):
            metric_stat = metric_obj.get("metricStat", {})
            metric_data = metric_stat.get("metric", {})
            if "dimensions" in metric_data:
                dimensions.update(metric_data["dimensions"])

        return {
            "alarmName": alarm_name,
            "state": state,
            "reason": reason,
            "timestamp": timestamp,
            "description": description,
            "dimensions": dimensions,
            "source": "EventBridge"
        }

    # Direct test payload or SNS unwrapped event
    alarm_name = event.get("alarmName") or event.get("AlarmName", "Manual-Trigger-Alarm")
    reason = event.get("reason") or event.get("NewStateReason", "Manual simulated incident")
    description = event.get("description", "AIOps automated incident assessment")
    dimensions = event.get("dimensions", {})
    timestamp = event.get("timestamp", "N/A")

    return {
        "alarmName": alarm_name,
        "state": event.get("state", "ALARM"),
        "reason": reason,
        "timestamp": timestamp,
        "description": description,
        "dimensions": dimensions,
        "source": "DirectPayload"
    }


def build_incident_prompt(parsed_alarm: Dict[str, Any]) -> str:
    """
    Constructs an incident-specific troubleshooting prompt for Bedrock Knowledge Base.
    """
    dim_str = ", ".join(f"{k}={v}" for k, v in parsed_alarm["dimensions"].items()) or "Cluster wide"
    prompt = (
        f"Incident Alert: CloudWatch Alarm '{parsed_alarm['alarmName']}' triggered with state {parsed_alarm['state']}. "
        f"Reason: {parsed_alarm['reason']}. "
        f"Alarm Description: {parsed_alarm['description']}. "
        f"Affected Context: {dim_str}. "
        f"Analyze this incident, identify the probable root cause, and provide exact diagnostic commands and runbook steps."
    )
    return prompt


def format_rca_dispatch(parsed_alarm: Dict[str, Any], answer: str, sources: list) -> str:
    """
    Formats an incident dispatch report suitable for Amazon SNS email / Slack.
    """
    dim_str = ", ".join(f"{k}={v}" for k, v in parsed_alarm["dimensions"].items()) or "General / Cluster"
    source_lines = "\n".join(f"  • {s.get('title', 'Runbook')}: {s.get('location', '')}" for s in sources) or "  • Internal Bedrock Runbook Corpus"

    dispatch = (
        f"======================================================================\n"
        f"🚨 [CLOUDOPS AIOPS PROACTIVE INCIDENT DISPATCH]\n"
        f"======================================================================\n"
        f"Alarm Name       : {parsed_alarm['alarmName']}\n"
        f"Incident State   : {parsed_alarm['state']}\n"
        f"Trigger Time     : {parsed_alarm['timestamp']}\n"
        f"Affected Context : {dim_str}\n"
        f"Breach Reason    : {parsed_alarm['reason']}\n\n"
        f"----------------------------------------------------------------------\n"
        f"🔍 AI ROOT CAUSE ANALYSIS & DIAGNOSTICS (Powered by Amazon Bedrock):\n"
        f"----------------------------------------------------------------------\n"
        f"{answer}\n\n"
        f"----------------------------------------------------------------------\n"
        f"📖 RELEVANT S3 RUNBOOK SOURCES:\n"
        f"----------------------------------------------------------------------\n"
        f"{source_lines}\n\n"
        f"======================================================================\n"
        f"Action Required: Execute recommended diagnostic commands above to verify\n"
        f"pod and node status before applying cluster configuration changes.\n"
        f"======================================================================\n"
    )
    return dispatch


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    AIOps EventBridge handler for automated incident root cause analysis.
    """
    logger.info("Received AIOps trigger event: %s", json.dumps(event))

    # 1. Parse Alarm Details
    alarm_info = parse_alarm_event(event)
    logger.info("Parsed alarm: %s (State: %s)", alarm_info["alarmName"], alarm_info["state"])

    # Only process ALARM states (ignore OK transitions if desired)
    if alarm_info["state"] != "ALARM":
        logger.info("Alarm state is %s (not ALARM). Skipping RCA.", alarm_info["state"])
        return {
            "statusCode": 200,
            "status": "Skipped",
            "message": f"Alarm state is {alarm_info['state']}, no RCA required."
        }

    # 2. Query Bedrock Knowledge Base for RCA
    prompt = build_incident_prompt(alarm_info)
    try:
        kb_result = kb_service.query(question=prompt)
        answer = kb_result.get("answer", "No automated analysis generated.")
        raw_citations = kb_result.get("citations", [])
        sources = format_citations(raw_citations)
    except Exception as e:
        logger.exception("Bedrock RCA query failed: %s", str(e))
        answer = f"Automated Bedrock RCA could not be generated due to error: {str(e)}"
        sources = []

    # 3. Format Dispatch Report
    dispatch_text = format_rca_dispatch(alarm_info, answer, sources)
    subject = f"🚨 [AIOps Alert] {alarm_info['alarmName']} Triggered"

    # 4. Publish to Amazon SNS Topic if configured
    sns_topic_arn = os.environ.get("SNS_TOPIC_ARN", "")
    message_id = None
    if sns_topic_arn:
        try:
            sns_response = sns_client.publish(
                TopicArn=sns_topic_arn,
                Subject=subject[:100],  # SNS subject max length 100 chars
                Message=dispatch_text
            )
            message_id = sns_response.get("MessageId")
            logger.info("Published RCA dispatch to SNS topic %s, MessageId: %s", sns_topic_arn, message_id)
        except ClientError as ce:
            logger.error("Failed to publish to SNS: %s", str(ce))

    return {
        "statusCode": 200,
        "status": "Processed",
        "alarmName": alarm_info["alarmName"],
        "answer": answer,
        "sources": sources,
        "snsMessageId": message_id,
        "dispatchSummary": dispatch_text
    }
