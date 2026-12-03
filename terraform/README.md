# AWS Infrastructure Deployment (Terraform)

Provisions the AWS infrastructure for Fahiem using Terraform (vpc.tf, alb.tf, ec2.tf, s3.tf, iam.tf, security_groups.tf, user_data.sh.tpl).

## Quick Start
1. Copy terraform.tfvars.example to terraform.tfvars and set repo_url, agent_password (min 12 chars), and extra_env (GEMINI_API_KEY).
2. Run terraform init, terraform plan, and terraform apply.
3. Wait 3-4 minutes for EC2 bootstrap and FAISS index build, then check Target Group health and open alb_url.

## Cleanup
Empty the S3 bucket and run terraform destroy.