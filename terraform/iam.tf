# Benkaryet IAM Role gded bas law mesh shaghaleen fe AWS Academy Lab
resource "aws_iam_role" "app_role" {
  count = var.use_lab_role ? 0 : 1
  name  = "${var.project}-ec2-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "ec2.amazonaws.com"
        }
      }
    ]
  })
}

# Sala7yat el S3 lel Role el gded (Get, Put, Delete, List)
resource "aws_iam_role_policy" "s3_access" {
  count = var.use_lab_role ? 0 : 1
  name  = "${var.project}-s3-policy"
  role  = aws_iam_role.app_role[0].id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:ListBucket"
        ]
        Resource = [
          "arn:aws:s3:::${local.resolved_bucket_name}",
          "arn:aws:s3:::${local.resolved_bucket_name}/*"
        ]
      }
    ]
  })
}

# Benrabot policy el SSM 3ashan neqdar nedkhol 3al server men gheir SSH port
resource "aws_iam_role_policy_attachment" "ssm_core" {
  count      = var.use_lab_role ? 0 : 1
  role       = aws_iam_role.app_role[0].name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

# Instance Profile lel Role el gded
resource "aws_iam_instance_profile" "app_profile" {
  count = var.use_lab_role ? 0 : 1
  name  = "${var.project}-instance-profile"
  role  = aws_iam_role.app_role[0].name
}

# Benekhtar esm el Instance Profile elly hyetrabat bel EC2 (LabInstanceProfile aw el gded)
locals {
  instance_profile_name = var.use_lab_role ? var.lab_instance_profile : aws_iam_instance_profile.app_profile[0].name
}