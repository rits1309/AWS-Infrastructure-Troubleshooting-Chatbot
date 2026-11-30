variable "project_name" {
  description = "Project name prefix"
  type        = string
  default     = "cloudops-ai-assistant"
}

variable "environment" {
  description = "Deployment environment (dev/prod)"
  type        = string
  default     = "dev"
}

variable "aws_region" {
  description = "AWS region"
  type        = string
  default     = "ap-south-1"
}

variable "lambda_role_arn" {
  description = "ARN of the IAM role for Lambda execution"
  type        = string
}

variable "lambda_zip_path" {
  description = "Path to the pre-built Lambda deployment package"
  type        = string
}

variable "lambda_zip_hash" {
  description = "Base64 sha256 hash of the Lambda deployment package"
  type        = string
}

variable "knowledge_base_id" {
  description = "Amazon Bedrock Knowledge Base ID"
  type        = string
}

variable "bedrock_model_arn" {
  description = "Bedrock Foundation Model or Inference Profile ARN"
  type        = string
}

variable "alert_email" {
  description = "Optional email address for SNS alert subscription"
  type        = string
  default     = ""
}
