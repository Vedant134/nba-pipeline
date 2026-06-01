# deploy.ps1 — One-time GCP setup: Artifact Registry, Cloud Run Job, Cloud Scheduler
# Run once from the project root:
#   .\deploy.ps1
#
# After changes to code, use refresh.ps1 to rebuild and redeploy.

$PROJECT      = "nba-pipeline-49722"
$REGION       = "us-central1"
$REPO         = "nba-pipeline"
$IMAGE        = "$REGION-docker.pkg.dev/$PROJECT/$REPO/pipeline:latest"
$JOB_NAME     = "nba-pipeline-job"
$SA_NAME      = "nba-pipeline-sa"
$SA_EMAIL     = "$SA_NAME@$PROJECT.iam.gserviceaccount.com"
$SCHEDULER_JOB = "nba-pipeline-daily"

Write-Host "`n=== Step 1: Enable required GCP APIs ===" -ForegroundColor Cyan
gcloud services enable `
    run.googleapis.com `
    cloudbuild.googleapis.com `
    artifactregistry.googleapis.com `
    cloudscheduler.googleapis.com `
    --project $PROJECT

Write-Host "`n=== Step 2: Create Artifact Registry repository ===" -ForegroundColor Cyan
$repoExists = gcloud artifacts repositories describe $REPO --location=$REGION --project=$PROJECT 2>$null
if (-not $repoExists) {
    gcloud artifacts repositories create $REPO `
        --repository-format=docker `
        --location=$REGION `
        --project=$PROJECT `
        --description="NBA pipeline Docker images"
    Write-Host "Repository created." -ForegroundColor Green
} else {
    Write-Host "Repository already exists, skipping." -ForegroundColor Yellow
}

Write-Host "`n=== Step 3: Create service account (if not exists) ===" -ForegroundColor Cyan
$saExists = gcloud iam service-accounts describe $SA_EMAIL --project=$PROJECT 2>$null
if (-not $saExists) {
    gcloud iam service-accounts create $SA_NAME `
        --display-name="NBA Pipeline Service Account" `
        --project=$PROJECT

    # Grant required roles
    foreach ($role in @(
        "roles/bigquery.dataEditor",
        "roles/bigquery.jobUser",
        "roles/storage.objectCreator",
        "roles/storage.objectViewer",
        "roles/run.invoker"
    )) {
        gcloud projects add-iam-policy-binding $PROJECT `
            --member="serviceAccount:$SA_EMAIL" `
            --role=$role `
            --quiet
    }
    Write-Host "Service account created and roles granted." -ForegroundColor Green
} else {
    Write-Host "Service account already exists, skipping." -ForegroundColor Yellow
}

Write-Host "`n=== Step 4: Build and push Docker image ===" -ForegroundColor Cyan
gcloud builds submit . `
    --tag $IMAGE `
    --project $PROJECT
Write-Host "Image pushed: $IMAGE" -ForegroundColor Green

Write-Host "`n=== Step 5: Create Cloud Run Job ===" -ForegroundColor Cyan
$jobExists = gcloud run jobs describe $JOB_NAME --region=$REGION --project=$PROJECT 2>$null
if ($jobExists) {
    Write-Host "Updating existing Cloud Run Job..." -ForegroundColor Yellow
    gcloud run jobs update $JOB_NAME `
        --image $IMAGE `
        --region $REGION `
        --project $PROJECT
} else {
    gcloud run jobs create $JOB_NAME `
        --image $IMAGE `
        --region $REGION `
        --project $PROJECT `
        --service-account $SA_EMAIL `
        --memory 2Gi `
        --cpu 2 `
        --max-retries 1 `
        --task-timeout 30m `
        --set-env-vars "GCP_PROJECT_ID=$PROJECT,GCS_BUCKET_NAME=nba-pipeline-raw,BQ_DATASET_RAW=nba_raw,SEASON=2024-25,SEASON_TYPE=Regular Season"
    Write-Host "Cloud Run Job created." -ForegroundColor Green
}

Write-Host "`n=== Step 6: Create Cloud Scheduler job (daily at 8am ET) ===" -ForegroundColor Cyan
# 8am ET = 13:00 UTC
$JOB_URI = "https://run.googleapis.com/v2/projects/$PROJECT/locations/$REGION/jobs/$($JOB_NAME):run"

$schedulerExists = gcloud scheduler jobs describe $SCHEDULER_JOB --location=$REGION --project=$PROJECT 2>$null
if ($schedulerExists) {
    Write-Host "Scheduler job already exists, skipping." -ForegroundColor Yellow
} else {
    gcloud scheduler jobs create http $SCHEDULER_JOB `
        --location $REGION `
        --project $PROJECT `
        --schedule "0 13 * * *" `
        --uri $JOB_URI `
        --http-method POST `
        --oauth-service-account-email $SA_EMAIL `
        --description "Runs NBA pipeline daily at 8am ET"
    Write-Host "Cloud Scheduler job created." -ForegroundColor Green
}

Write-Host "`n========================================" -ForegroundColor Green
Write-Host "  Deployment complete!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "  Cloud Run Job:    $JOB_NAME"
Write-Host "  Schedule:         Daily at 8am ET (13:00 UTC)"
Write-Host "  Image:            $IMAGE"
Write-Host ""
Write-Host "  Run manually now:" -ForegroundColor Cyan
Write-Host "  gcloud run jobs execute $JOB_NAME --region $REGION --project $PROJECT"
Write-Host ""
Write-Host "  View logs:" -ForegroundColor Cyan
Write-Host "  gcloud logging read 'resource.type=cloud_run_job AND resource.labels.job_name=$JOB_NAME' --project $PROJECT --limit 50"
