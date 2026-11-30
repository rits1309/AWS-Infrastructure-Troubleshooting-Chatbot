output "api_endpoint" {
  description = "Base URL of the API Gateway"
  value       = module.api_gateway.api_endpoint
}

output "chat_endpoint" {
  description = "Full URL for the POST /chat troubleshooting endpoint"
  value       = module.api_gateway.chat_endpoint
}

output "lambda_function_name" {
  description = "Name of the deployed Lambda function"
  value       = module.lambda.function_name
}

output "lambda_role_arn" {
  description = "ARN of the least-privilege IAM execution role"
  value       = module.iam.lambda_role_arn
}

output "cognito_user_pool_id" {
  description = "ID of the Cognito User Pool for CloudOps authentication"
  value       = module.cognito.user_pool_id
}

output "cognito_client_id" {
  description = "App Client ID for browser frontend authentication"
  value       = module.cognito.client_id
}

output "cognito_issuer_url" {
  description = "OIDC Issuer URL for JWT validation"
  value       = module.cognito.issuer_url
}

output "sns_incident_topic_arn" {
  description = "ARN of the AIOps proactive incident alerts SNS topic"
  value       = module.incident_pipeline.sns_topic_arn
}

output "aiops_diagnostics_lambda_arn" {
  description = "ARN of the Bedrock AIOps diagnostics Lambda"
  value       = module.incident_pipeline.aiops_lambda_arn
}

output "cloudwatch_incident_alarm_arn" {
  description = "ARN of the CloudWatch synthetic incident alarm"
  value       = module.incident_pipeline.alarm_arn
}

output "eventbridge_alarm_rule_arn" {
  description = "ARN of the EventBridge rule routing incident alarms to Bedrock"
  value       = module.incident_pipeline.eventbridge_rule_arn
}
