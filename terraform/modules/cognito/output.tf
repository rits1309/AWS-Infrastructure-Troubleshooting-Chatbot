output "user_pool_id" {
  description = "ID of the Cognito User Pool"
  value       = aws_cognito_user_pool.user_pool.id
}

output "user_pool_arn" {
  description = "ARN of the Cognito User Pool"
  value       = aws_cognito_user_pool.user_pool.arn
}

output "user_pool_endpoint" {
  description = "Endpoint of the Cognito User Pool"
  value       = aws_cognito_user_pool.user_pool.endpoint
}

output "client_id" {
  description = "Client ID for the Web SPA App Client"
  value       = aws_cognito_user_pool_client.app_client.id
}

output "issuer_url" {
  description = "OIDC Issuer URL for JWT verification"
  value       = "https://${aws_cognito_user_pool.user_pool.endpoint}"
}
