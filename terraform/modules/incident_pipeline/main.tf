# 1. Amazon SNS Topic for Incident Dispatch Alerts
resource "aws_sns_topic" "incident_alerts" {
  name = "${var.project_name}-${var.environment}-incident-alerts"

  tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Component   = "AIOps"
  }
}

# Optional Email Subscription for On-Call Engineer
resource "aws_sns_topic_subscription" "email_subscription" {
  count     = var.alert_email != "" ? 1 : 0
  topic_arn = aws_sns_topic.incident_alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

# 2. AIOps Diagnostics Lambda Function (Powered by Bedrock RCA)
resource "aws_lambda_function" "aiops_diagnostics" {
  function_name    = "${var.project_name}-${var.environment}-aiops-diagnostics"
  role             = var.lambda_role_arn
  handler          = "aiops_handler.lambda_handler"
  runtime          = "python3.12"
  filename         = var.lambda_zip_path
  source_code_hash = var.lambda_zip_hash

  memory_size = 256
  timeout     = 60

  environment {
    variables = {
      SNS_TOPIC_ARN     = aws_sns_topic.incident_alerts.arn
      KNOWLEDGE_BASE_ID = var.knowledge_base_id
      BEDROCK_MODEL_ARN = var.bedrock_model_arn
      BEDROCK_REGION    = var.aws_region
    }
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Component   = "AIOps"
  }
}

# 3. CloudWatch Metric Alarm for Automated Detection
resource "aws_cloudwatch_metric_alarm" "synthetic_incident_alarm" {
  alarm_name          = "${var.project_name}-${var.environment}-eks-crashloop-alarm"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  metric_name         = "ContainerRestarts"
  namespace           = "CloudOps/EKS"
  period              = 60
  statistic           = "Sum"
  threshold           = 0
  alarm_description   = "AIOps incident monitor: triggers Bedrock automated root cause analysis on EKS container crash restarts"

  dimensions = {
    ClusterName = "cloudops-demo-cluster"
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Component   = "AIOps"
  }
}

# 4. Amazon EventBridge Rule: Filter ALARM State Changes
resource "aws_cloudwatch_event_rule" "alarm_rule" {
  name        = "${var.project_name}-${var.environment}-alarm-aiops-rule"
  description = "Routes CloudWatch Alarm state changes in ALARM state to Bedrock AIOps diagnostics"

  event_pattern = jsonencode({
    source        = ["aws.cloudwatch"],
    "detail-type" = ["CloudWatch Alarm State Change"],
    detail = {
      state = {
        value = ["ALARM"]
      }
    }
  })

  tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Component   = "AIOps"
  }
}

# 5. EventBridge Target pointing to AIOps Lambda
resource "aws_cloudwatch_event_target" "lambda_target" {
  rule      = aws_cloudwatch_event_rule.alarm_rule.name
  target_id = "AIOpsDiagnosticsLambdaTarget"
  arn       = aws_lambda_function.aiops_diagnostics.arn
}

# 6. Lambda Permission allowing EventBridge invocation
resource "aws_lambda_permission" "allow_eventbridge" {
  statement_id  = "AllowEventBridgeInvokeAIOpsLambda"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.aiops_diagnostics.function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.alarm_rule.arn
}
