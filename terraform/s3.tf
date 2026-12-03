# Bengeeb ma3loomat el AWS account el 7aly (zy el Account ID)
data "aws_caller_identity" "current" {}

# Ben7added esm el bucket (law msh maktoob byetkaryet bel Account ID) w esm el folders
locals {
  resolved_bucket_name = var.bucket_name != "" ? var.bucket_name : "${var.project}-${data.aws_caller_identity.current.account_id}"
  s3_folders           = ["faq/", "index/", "tickets/", "logs/"]
}

# Benkaryet el S3 bucket law create_bucket = true
resource "aws_s3_bucket" "data" {
  count         = var.create_bucket ? 1 : 0
  bucket        = local.resolved_bucket_name
  force_destroy = true

  tags = {
    Name = local.resolved_bucket_name
  }
}

# Benfa3al el Versioning 3ashan ne7faz nosakh men el files law et3addalet aw etmasa7et
resource "aws_s3_bucket_versioning" "data" {
  count  = var.create_bucket ? 1 : 0
  bucket = aws_s3_bucket.data[0].id

  versioning_configuration {
    status = "Enabled"
  }
}

# Benfa3al el Encryption (AES256) lel data elly metkhazzena gowa el bucket
resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  count  = var.create_bucket ? 1 : 0
  bucket = aws_s3_bucket.data[0].id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Ben2fel ay Public Access tamaman 3ashan el data teb2a ma7meyya
resource "aws_s3_bucket_public_access_block" "data" {
  count  = var.create_bucket ? 1 : 0
  bucket = aws_s3_bucket.data[0].id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Benkaryet el 4 folders el asaseya gowa el bucket
resource "aws_s3_object" "folders" {
  for_each = var.create_bucket ? toset(local.s3_folders) : toset([])
  bucket   = aws_s3_bucket.data[0].id
  key      = each.value
}