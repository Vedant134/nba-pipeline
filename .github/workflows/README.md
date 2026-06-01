# GitHub Actions Workflows

## `deploy.yml` — Auto-Deploy to Cloud Run on Push to Main

### What it does

Every time you push a commit to the `main` branch, this workflow automatically:

1. Checks out your code
2. Authenticates to Google Cloud using a service account key stored as a GitHub secret
3. Builds a new Docker image tagged with the Git commit SHA and `latest`
4. Pushes both tags to Artifact Registry (`us-central1-docker.pkg.dev/nba-pipeline-49722/nba-pipeline/nba-pipeline-job`)
5. Updates the Cloud Run Job (`nba-pipeline-job`) to use the newly built image

This replaces the manual `refresh.ps1` script for production deployments.

---

## Required GitHub Secret

You must add the following secret to your GitHub repository before the workflow can run.

### `GCP_SA_KEY`

This is the JSON content of a GCP service account key that has permission to push to Artifact Registry and update the Cloud Run Job.

**How to get it:**

1. Go to [GCP Console](https://console.cloud.google.com/) and select project `nba-pipeline-49722`
2. Navigate to **IAM & Admin** → **Service Accounts**
3. Find the service account used by the pipeline (the one with `bigquery.dataEditor`, `bigquery.jobUser`, `storage.objectAdmin`, and `run.invoker` roles)
4. Click the service account → **Keys** tab → **Add Key** → **Create new key** → **JSON**
5. A `.json` file will download — open it and copy the entire contents

**How to add it to GitHub:**

1. Go to your GitHub repository
2. Navigate to **Settings** → **Secrets and variables** → **Actions**
3. Click **New repository secret**
4. Name: `GCP_SA_KEY`
5. Value: paste the full JSON content of the key file
6. Click **Add secret**

> Keep the downloaded JSON file secure and do not commit it to the repository. It is already covered by `.gitignore`.

---

## How to Verify It Worked

### GitHub Actions tab
1. Go to your GitHub repository
2. Click the **Actions** tab
3. You should see a workflow run called `Deploy NBA Pipeline to Cloud Run`
4. Click into it to see the logs for each step — all steps should show a green checkmark

### GCP Console — Cloud Run Job
1. Go to [Cloud Run](https://console.cloud.google.com/run/jobs) in GCP Console
2. Select project `nba-pipeline-49722`
3. Click on `nba-pipeline-job`
4. Under **Configuration**, the container image URI should end with the Git commit SHA from your latest push

### Artifact Registry
1. Go to [Artifact Registry](https://console.cloud.google.com/artifacts) in GCP Console
2. Navigate to `nba-pipeline-49722` → `us-central1` → `nba-pipeline`
3. You should see both a `latest` tag and a tag matching the commit SHA
