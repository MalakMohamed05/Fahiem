## AWS Infrastructure Deployment (Terraform)

Provisions the AWS infrastructure for Fahiem using Terraform (`vpc.tf`, `alb.tf`, `ec2.tf`, `s3.tf`, `iam.tf`, `security.tf`, `variables.tf`, `outputs.tf`, `versions.tf`, `user_data.sh.tpl`).

### Quick Start
1. Copy `terraform.tfvars.example` to `terraform.tfvars` and set `repo_url`, `agent_password` (min 12 chars), and `extra_env` (`GROQ_API_KEY`).
2. Run `terraform init`, `terraform plan`, and `terraform apply`.
3. Wait 3–4 minutes for EC2 bootstrap, embedding model download, and hybrid FAISS index build, then check Target Group health and open `alb_url`.

### Cleanup
Run `terraform destroy` (the S3 bucket is configured with `force_destroy = true` and cleans up automatically).
