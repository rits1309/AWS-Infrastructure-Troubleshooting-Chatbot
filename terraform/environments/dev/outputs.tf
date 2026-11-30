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
