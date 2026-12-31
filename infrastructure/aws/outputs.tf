output "alb_dns_name" {
  value = aws_lb.main.dns_name
}

output "ecs_cluster_name" {
  value = aws_ecs_cluster.main.name
}

output "documents_bucket" {
  value = aws_s3_bucket.documents.bucket
}
