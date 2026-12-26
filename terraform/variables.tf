variable "project_id" {
  description = "Synthetic GCP project ID for TripCraft deployment."
  type        = string
}

variable "region" {
  description = "GCP region for Vertex AI Agent Engine and Secret Manager."
  type        = string
  default     = "us-central1"
}

variable "environment" {
  description = "Deployment environment label (dev, staging, prod)."
  type        = string
  default     = "dev"
}
