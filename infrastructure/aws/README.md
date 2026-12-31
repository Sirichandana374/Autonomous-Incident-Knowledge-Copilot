# AWS Deployment Guide (Terraform + ECS Fargate)

This directory contains deployment-ready Terraform configuration for AWS ECS Fargate, ECR, ALB, S3, CloudWatch, and AWS Secrets Manager.

## Cost Notice
Running ALB, NAT/Fargate tasks, RDS PostgreSQL, and ElastiCache Redis incurs AWS charges. **No cloud resources have been provisioned automatically.**

## Manual Deployment Steps
1. Configure AWS CLI / OIDC credentials.
2. Run:
   ```bash
   cd infrastructure/aws
   terraform init
   terraform plan
   terraform apply
   ```
3. Populate secrets in AWS Secrets Manager (`GEMINI_API_KEY`, `JWT_SECRET_KEY`, `DATABASE_URL`).
4. Trigger `.github/workflows/ci-cd.yml` on `main` to push ECR images and deploy ECS services.
