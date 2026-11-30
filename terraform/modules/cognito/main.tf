# 1. Amazon Cognito User Pool for CloudOps Engineers
resource "aws_cognito_user_pool" "user_pool" {
  name = var.user_pool_name != "" ? var.user_pool_name : "${var.project_name}-${var.environment}-user-pool"

  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]

  mfa_configuration = var.mfa_configuration

  password_policy {
    minimum_length    = 8
    require_lowercase = true
    require_numbers   = true
    require_symbols   = true
    require_uppercase = true
  }

  account_recovery_setting {
    recovery_mechanism {
      name     = "verified_email"
      priority = 1
    }
  }

  admin_create_user_config {
    allow_admin_create_user_only = false
  }

  verification_message_template {
    default_email_option = "CONFIRM_WITH_CODE"
    email_subject        = "CloudOps AI Assistant — Verification Code"
    email_message        = "Your verification code for CloudOps AI Assistant is {####}. This code expires in 24 hours."
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# 2. Public App Client for Single-Page Application (SPA)
resource "aws_cognito_user_pool_client" "app_client" {
  name         = "${var.project_name}-${var.environment}-web-client"
  user_pool_id = aws_cognito_user_pool.user_pool.id

  # Public client (browser SPA) must not use client secrets
  generate_secret = false

  explicit_auth_flows = [
    "ALLOW_USER_PASSWORD_AUTH",
    "ALLOW_USER_SRP_AUTH",
    "ALLOW_REFRESH_TOKEN_AUTH"
  ]

  prevent_user_existence_errors = "ENABLED"
  supported_identity_providers  = ["COGNITO"]

  token_validity_units {
    access_token  = "hours"
    id_token      = "hours"
    refresh_token = "days"
  }

  access_token_validity  = 1
  id_token_validity      = 1
  refresh_token_validity = 30
}

# 3. Default User Group for Authorized CloudOps Engineers
resource "aws_cognito_user_group" "cloudops_group" {
  name         = "CloudOps-Engineers"
  user_pool_id = aws_cognito_user_pool.user_pool.id
  description  = "Engineers authorized to invoke Bedrock troubleshooting assistant"
  precedence   = 1
}
