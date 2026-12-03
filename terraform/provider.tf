# Ta3reef esdar el Terraform w maktabet AWS
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

# E3dadat AWS Provider w el region
provider "aws" {
  region = var.region
}