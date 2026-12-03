# El link el sabet bta3 el Load Balancer elly hnesta5demo 3ashan nefta7 el chat
output "alb_url" {
  description = "Stable public URL for the Streamlit Customer Support Chat"
  value       = "http://${aws_lb.app.dns_name}"
}

# Esm el S3 bucket elly metkhazzen feh el FAQ w el FAISS index w el tickets
output "s3_bucket_name" {
  description = "Name of the S3 bucket storing FAQs, index, tickets, and logs"
  value       = local.resolved_bucket_name
}

# El ID bta3 server el EC2 el ma3zool fe el Private Subnet
output "ec2_instance_id" {
  description = "ID of the private EC2 instance running the app"
  value       = aws_instance.app.id
}

# El ID bta3 el Custom VPC
output "vpc_id" {
  description = "ID of the custom VPC"
  value       = aws_vpc.main.id
}