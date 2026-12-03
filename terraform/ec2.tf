# Bengeeb a7dath noskha men Ubuntu 24.04 LTS mn Canonical
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"] # Canonical

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

# Benkaryet server el EC2 gowa awel Private Subnet
resource "aws_instance" "app" {
  user_data_replace_on_change = true
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.private[0].id
  vpc_security_group_ids = [aws_security_group.app.id]
  iam_instance_profile   = local.instance_profile_name

  # Benfa3al IMDSv2 3ashan ne2ammen el metadata bta3et el server
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  # E3dadat el hard (20 GB gp3)
  root_block_device {
    volume_size           = var.root_volume_gb
    volume_type           = "gp3"
    delete_on_termination = true
  }

  # Benb3at el variables le script el user_data 3ashan yegahez el app awel ma yishtaghal
  user_data = templatefile("${path.module}/user_data.sh.tpl", {
    repo_url       = var.repo_url
    repo_branch    = var.repo_branch
    bucket_name    = local.resolved_bucket_name
    region         = var.region
    agent_password = var.agent_password
    extra_env      = var.extra_env
  })

  tags = {
    Name = "${var.project}-ec2"
  }

  # Laazem el NAT Gateway w folders el S3 yekoono gahzeen abl ma el server yebda2
  depends_on = [aws_nat_gateway.nat, aws_s3_object.folders]
}