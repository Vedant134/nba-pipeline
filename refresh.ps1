# refresh.ps1 — Rebuild image and redeploy to Cloud Run after code changes.
# Run this any time you update ingestion scripts, dbt models, or dashboard.py:
#   .\refresh.ps1

$PROJECT  = "nba-pipeline-49722"
$REGION   = "us-central1"
$REPO     = "nba-pipeline"
$IMAGE    = "$REGION-docker.pkg.dev/$PROJECT/$REPO/pipeline:latest"
$JOB_NAME = "nba-pipeline-job"

Write-Host "`n=== Rebuilding and pushing image ===" -ForegroundColor Cyan
gcloud builds submit . --tag $IMAGE --project $PROJECT

Write-Host "`n=== Updating Cloud Run Job ===" -ForegroundColor Cyan
gcloud run jobs update $JOB_NAME `
    --image $IMAGE `
    --region $REGION `
    --project $PROJECT

Write-Host "`n=== Done. Run it now? ===" -ForegroundColor Green
Write-Host "  gcloud run jobs execute $JOB_NAME --region $REGION --project $PROJECT --wait"
