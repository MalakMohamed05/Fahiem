# Benkaryet el Application Load Balancer fe el Public Subnets
resource "aws_lb" "app" {
  name               = "${var.project}-alb"
  internal           = false
  load_balancer_type = "application"
  security_groups    = [aws_security_group.alb.id]
  subnets            = aws_subnet.public[*].id
  idle_timeout       = 300

  tags = {
    Name = "${var.project}-alb"
  }
}

# Target Group 3ashan yewaggeh el traffic lel EC2 3ala port 8501
resource "aws_lb_target_group" "app" {
  name     = "${var.project}-tg"
  port     = 8501
  protocol = "HTTP"
  vpc_id   = aws_vpc.main.id

  # Health check 3ashan el ALB yeta2aked en Streamlit shaghal tamam
  health_check {
    path                = "/_stcore/health"
    protocol            = "HTTP"
    matcher             = "200"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }

  # Stickiness mohemma gedan lel Streamlit 3ashan el session matfsolsh
  stickiness {
    type            = "lb_cookie"
    cookie_duration = 86400
    enabled         = true
  }

  tags = {
    Name = "${var.project}-tg"
  }
}

# Listener byesta2bel el requests 3ala port 80 w yeb3atha lel Target Group
resource "aws_lb_listener" "http" {
  load_balancer_arn = aws_lb.app.arn
  port              = 80
  protocol          = "HTTP"

  default_action {
    type             = "forward"
    target_group_arn = aws_lb_target_group.app.arn
  }
}

# Benrabot server el EC2 bel Target Group 3ala port 8501
resource "aws_lb_target_group_attachment" "app" {
  target_group_arn = aws_lb_target_group.app.arn
  target_id        = aws_instance.app.id
  port             = 8501
}