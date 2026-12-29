output "service_url" {
  description = "Deployed Cloud Run service URL."
  value       = google_cloud_run_v2_service.study_coach.uri
}

output "service_account_email" {
  description = "Least-privilege runtime service account email."
  value       = google_service_account.agent_sa.email
}

output "secret_id" {
  description = "Secret Manager secret ID storing GEMINI_API_KEY."
  value       = google_secret_manager_secret.gemini_api_key.secret_id
}
