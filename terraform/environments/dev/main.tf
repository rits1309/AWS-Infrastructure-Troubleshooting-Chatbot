terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "Terraform"
    }
  }
}

# 1. IAM Execution Role Module
module "iam" {
  source = "../../modules/iam"

  project_name       = var.project_name
  environment        = var.environment
  knowledge_base_arn = "arn:aws:bedrock:${var.aws_region}:*:knowledge-base/${var.knowledge_base_id}"
}

# 2. Lambda Function & Packaging Module
module "lambda" {
  source = "../../modules/lambda"

  project_name      = var.project_name
  environment       = var.environment
  lambda_role_arn   = module.iam.lambda_role_arn
  source_dir        = "${path.root}/../../../backend/src"
  knowledge_base_id = var.knowledge_base_id
  bedrock_model_arn = var.bedrock_model_arn
  aws_region        = var.aws_region

  depends_on = [module.iam]
}

# 3. Cognito User Pool & App Client Module (Phase 7)
module "cognito" {
  source = "../../modules/cognito"

  project_name = var.project_name
  environment  = var.environment
}

# 4. API Gateway HTTP API Module
module "api_gateway" {
  source = "../../modules/api_gateway"

  project_name         = var.project_name
  environment          = var.environment
  lambda_function_name = module.lambda.function_name
  lambda_invoke_arn    = module.lambda.invoke_arn
  rate_limit           = var.rate_limit
  burst_limit          = var.burst_limit

  enable_auth        = var.enable_auth
  cognito_issuer_url = module.cognito.issuer_url
  cognito_client_id  = module.cognito.client_id

  depends_on = [module.lambda, module.cognito]
}

# 5. AIOps Event-Driven Incident Pipeline Module (Phase 8)
module "incident_pipeline" {
  source = "../../modules/incident_pipeline"

  project_name      = var.project_name
  environment       = var.environment
  aws_region        = var.aws_region
  lambda_role_arn   = module.iam.lambda_role_arn
  lambda_zip_path   = module.lambda.zip_output_path
  lambda_zip_hash   = module.lambda.zip_output_base64sha256
  knowledge_base_id = var.knowledge_base_id
  bedrock_model_arn = var.bedrock_model_arn
  alert_email       = var.alert_email

  depends_on = [module.iam, module.lambda]
}
