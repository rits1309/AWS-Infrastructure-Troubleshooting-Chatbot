"""
backend/tests/test_aiops_handler.py - Unit tests for AIOps Proactive Incident Pipeline
"""

import json
from unittest.mock import patch, MagicMock
from src.aiops_handler import (
    parse_alarm_event,
    build_incident_prompt,
    format_rca_dispatch,
    lambda_handler
)


def test_parse_alarm_event_eventbridge():
    """Verify parsing of AWS EventBridge CloudWatch Alarm State Change schema."""
    event = {
        "id": "event-12345",
        "detail-type": "CloudWatch Alarm State Change",
        "time": "2026-11-30T10:00:00Z",
        "detail": {
            "alarmName": "eks-pod-crashloopbackoff-alarm",
            "state": {
                "value": "ALARM",
                "reason": "Threshold Crossed: 1 datapoint was greater than threshold (0.0).",
                "timestamp": "2026-11-30T10:00:00.000+0000"
            },
            "configuration": {
                "description": "Alarm when EKS pods experience crash restarts",
                "metrics": [
                    {
                        "metricStat": {
                            "metric": {
                                "dimensions": {
                                    "ClusterName": "prod-cluster",
                                    "Namespace": "payments"
                                }
                            }
                        }
                    }
                ]
            }
        }
    }

    result = parse_alarm_event(event)
    assert result["alarmName"] == "eks-pod-crashloopbackoff-alarm"
    assert result["state"] == "ALARM"
    assert "Threshold Crossed" in result["reason"]
    assert result["dimensions"]["ClusterName"] == "prod-cluster"
    assert result["dimensions"]["Namespace"] == "payments"
    assert result["source"] == "EventBridge"


def test_parse_alarm_event_direct():
    """Verify parsing of direct/manual test payload."""
    event = {
        "alarmName": "alb-504-timeout-spike",
        "state": "ALARM",
        "reason": "Target response time exceeded 15s",
        "dimensions": {"LoadBalancer": "app/prod-alb/1234"}
    }

    result = parse_alarm_event(event)
    assert result["alarmName"] == "alb-504-timeout-spike"
    assert result["state"] == "ALARM"
    assert result["dimensions"]["LoadBalancer"] == "app/prod-alb/1234"
    assert result["source"] == "DirectPayload"


def test_lambda_handler_skips_ok_state():
    """Verify handler gracefully skips RCA generation when alarm recovers to OK."""
    event = {
        "detail": {
            "alarmName": "eks-pod-crashloopbackoff-alarm",
            "state": {"value": "OK"}
        }
    }

    response = lambda_handler(event, None)
    assert response["statusCode"] == 200
    assert response["status"] == "Skipped"
    assert "no RCA required" in response["message"]


@patch("src.aiops_handler.kb_service.query")
@patch("src.aiops_handler.sns_client.publish")
def test_lambda_handler_processes_alarm_and_publishes_sns(mock_sns, mock_kb):
    """Verify complete proactive AIOps flow: Alarm -> Bedrock RCA -> SNS publish."""
    mock_kb.return_value = {
        "answer": "CrashLoopBackOff Exit Code 137 indicates OOMKilled. Check memory limits via kubectl describe pod.",
        "citations": [
            {
                "retrievedReferences": [
                    {
                        "location": {"s3Location": {"uri": "s3://cloudops-runbooks/docs/eks/crashloopbackoff.md"}},
                        "content": {"text": "OOMKilled happens when pod breaches memory limit."}
                    }
                ]
            }
        ]
    }
    mock_sns.return_value = {"MessageId": "sns-msg-9999"}

    event = {
        "detail": {
            "alarmName": "eks-pod-crashloopbackoff-alarm",
            "state": {
                "value": "ALARM",
                "reason": "1 pod in CrashLoopBackOff",
                "timestamp": "2026-11-30T10:00:00Z"
            },
            "configuration": {
                "description": "EKS CrashLoop Monitor",
                "metrics": []
            }
        }
    }

    with patch.dict("os.environ", {"SNS_TOPIC_ARN": "arn:aws:sns:ap-south-1:713881796636:cloudops-alerts"}):
        response = lambda_handler(event, None)

    assert response["statusCode"] == 200
    assert response["status"] == "Processed"
    assert response["alarmName"] == "eks-pod-crashloopbackoff-alarm"
    assert "OOMKilled" in response["answer"]
    assert len(response["sources"]) == 1
    assert response["snsMessageId"] == "sns-msg-9999"
    assert mock_sns.called


@patch("src.aiops_handler.kb_service.query")
def test_lambda_handler_handles_bedrock_exception(mock_kb):
    """Verify resilience when Bedrock call fails during incident analysis."""
    mock_kb.side_effect = RuntimeError("Bedrock service throttled")

    event = {
        "detail": {
            "alarmName": "iam-access-denied-alarm",
            "state": {
                "value": "ALARM",
                "reason": "IAM 403 spike detected"
            }
        }
    }

    response = lambda_handler(event, None)
    assert response["statusCode"] == 200
    assert response["status"] == "Processed"
    assert "could not be generated due to error" in response["answer"]
