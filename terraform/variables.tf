# Esm el mashroo3 el asasy 3ashan nsammy beh kol el 7agat
variable "project" {
  description = "Project prefix for naming AWS resources"
  type        = string
  default     = "depi-support-chat"
}

# El region bta3et AWS
variable "region" {
  description = "AWS region"
  type        = string
  default     = "us-east-1"
}

# Range el IP bta3 el VPC el gdeda
variable "vpc_cidr" {
  description = "CIDR block for the custom VPC"
  type        = string
  default     = "10.0.0.0/16"
}

# No3 server el EC2
variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.medium"
}

# Masahet el hard bta3 el server bel GB
variable "root_volume_gb" {
  description = "Root EBS volume size in GB"
  type        = number
  default     = 20
}

# Link repo el GitHub elly feh code el mashroo3
variable "repo_url" {
  description = "HTTPS URL of the GitHub repository containing the project code"
  type        = string
}

# Esm el branch elly hns7ab mno el code
variable "repo_branch" {
  description = "Git branch to deploy"
  type        = string
  default     = "main"
}

# Password saf7et el agent (may2elsh 3an 12 7arf)
variable "agent_password" {
  description = "Password for the agent dashboard (min 12 chars)"
  type        = string
  sensitive   = true

  validation {
    condition     = length(var.agent_password) >= 12 && can(regex("^[a-zA-Z0-9@!._-]+$", var.agent_password))
    error_message = "agent_password must be at least 12 characters and contain only letters, digits, and @!._-"
  }
}

# Mofateeh el API zy GEMINI_API_KEY w GROQ_API_KEY
variable "extra_env" {
  description = "Sensitive API keys and extra environment variables"
  type        = map(string)
  sensitive   = true
  default     = {}
}

# El IPs elly masmoo7 leha tefta7 el Load Balancer
variable "allowed_cidrs" {
  description = "CIDR blocks allowed to access the Application Load Balancer"
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

# Law true Terraform hyekaryet S3 bucket gded
variable "create_bucket" {
  description = "Whether Terraform should create a new S3 bucket"
  type        = bool
  default     = true
}

# Esm el bucket (law fady hyetkaryet bel account ID)
variable "bucket_name" {
  description = "Custom S3 bucket name (leave empty to auto-generate with account ID)"
  type        = string
  default     = ""
}

# True fe AWS Academy 3ashan yesta5dem LabInstanceProfile el gahez
variable "use_lab_role" {
  description = "Set to true in AWS Academy Learner Lab to use existing LabInstanceProfile"
  type        = bool
  default     = true
}

# Esm el Instance Profile el gahez fe el Lab
variable "lab_instance_profile" {
  description = "Name of the existing IAM Instance Profile in AWS Academy"
  type        = string
  default     = "LabInstanceProfile"
}