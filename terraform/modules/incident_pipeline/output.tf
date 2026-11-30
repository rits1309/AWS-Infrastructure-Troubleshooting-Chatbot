output "sns_topic_arn" {
  description = "ARN of the AIOps incident dispatch SNS topic"
  value       = aws_sns_topic.incident_alerts.arn
}

output "aiops_lambda_arn" {
  description = "ARN of the AIOps root cause analysis Lambda function"
  value       = aws_lambda_function.aiops_diagnostics.arn
}

output "aiops_lambda_function_name" {
  description = "Name of the AIOps root cause analysis Lambda function"
  value       = aws_lambda_function.aiops_diagnostics.function_name
}

output "alarm_arn" {
  description = "ARN of the CloudWatch incident metric alarm"
  value       = aws_cloudwatch_metric_alarm.synthetic_incident_alarm.arn
}

output "eventbridge_rule_arn" {
  description = "ARN of the EventBridge rule routing alarms to Bedrock"
  value       = aws_cloudwatch_event_rule.alarm_rule.arn
}
