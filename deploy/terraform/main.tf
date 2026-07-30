terraform {
  required_version = ">= 1.6.0"
}

variable "environment" {
  type        = string
  description = "Deployment environment; no resources are applied by this repository."
  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "environment must be staging or production"
  }
}

variable "region" {
  type    = string
  default = "replace-me"
}

output "deployment_contract" {
  value = {
    environment = var.environment
    region      = var.region
    note        = "Provider-specific modules must be supplied and reviewed before apply."
  }
}
