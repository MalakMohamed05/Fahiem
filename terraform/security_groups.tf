# Security Group bta3 el Load Balancer (ALB)
resource "aws_security_group" "alb" {
  name        = "${var.project}-alb-sg"
  description = "Allow HTTP inbound traffic to ALB"
  vpc_id      = aws_vpc.main.id

  # Benfta7 port 80 lel nas elly masmooh leha tefta7 el mawqe3
  ingress {
    description = "HTTP from allowed CIDRs"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = var.allowed_cidrs
  }

  # Benesma7 le ay traffic khareg men el ALB
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.project}-alb-sg"
  }
}

# Security Group bta3 server el EC2 (ma3zool tamaman)
resource "aws_security_group" "app" {
  name        = "${var.project}-app-sg"
  description = " port 8501 only from ALB"
  vpc_id      = aws_vpc.main.id

  # Port 8501 maftooh bas lel traffic elly gay men el ALB (Security Group Chaining)
  ingress {
    description     = "from ALB only"
    from_port       = 8501
    to_port         = 8501
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }

  # El server yeqdar ye5rog 3al net 3an tareeq el NAT 3ashan ynazel el packages
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name = "${var.project}-app-sg"
  }
}