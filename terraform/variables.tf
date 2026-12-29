variable "project_id" {
  description = "GCP Project ID where resources will be deployed."
  type        = string
}

variable "region" {
  description = "GCP region for Cloud Run and Secret Manager."
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Name of the Cloud Run service and associated resources."
  type        = string
  default     = "study-coach-agent"
}

variable "container_image" {
  description = "Artifact Registry container image URI."
  type        = string
}

variable "planner_model" {
  description = "Reasoning model for coordinator and curriculum planner."
  type        = string
  default     = "gemini-2.5-pro"
}

variable "fast_model" {
  description = "Low-latency model for quiz turns and event compaction."
  type        = string
  default     = "gemini-3-flash-preview"
}

variable "max_instances" {
  description = "Maximum number of Cloud Run container instances."
  type        = number
  default     = 5
}
