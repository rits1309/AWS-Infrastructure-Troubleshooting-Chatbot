output "function_name" {
  description = "Name of the Lambda function"
  value       = aws_lambda_function.chat_api.function_name
}

output "function_arn" {
  description = "ARN of the Lambda function"
  value       = aws_lambda_function.chat_api.arn
}

output "invoke_arn" {
  description = "API Gateway invocation ARN of the Lambda function"
  value       = aws_lambda_function.chat_api.invoke_arn
}

output "zip_output_path" {
  description = "Path to the generated zip archive"
  value       = data.archive_file.lambda_zip.output_path
}

output "zip_output_base64sha256" {
  description = "Base64 sha256 checksum of the generated zip"
  value       = data.archive_file.lambda_zip.output_base64sha256
}