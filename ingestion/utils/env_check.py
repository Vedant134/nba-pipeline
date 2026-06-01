"""
Validate required environment variables before any API calls or GCP operations.
Call validate() at the top of every entry-point script.
"""
import os
import sys

REQUIRED_VARS = [
    "GCP_PROJECT_ID",
    "GCS_BUCKET_NAME",
]


def validate():
    missing = [v for v in REQUIRED_VARS if not os.environ.get(v)]
    if missing:
        print(f"[env_check] ERROR: Missing required environment variables: {', '.join(missing)}")
        print("[env_check] Copy .env.example to .env and fill in the values.")
        sys.exit(1)

    # Warn if using OAuth (no key file) vs service account
    key_file = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
    if key_file and not os.path.exists(key_file):
        print(f"[env_check] WARNING: GOOGLE_APPLICATION_CREDENTIALS points to missing file: {key_file}")
        print("[env_check] Falling back to Application Default Credentials (OAuth).")

    print(f"[env_check] OK — project={os.environ['GCP_PROJECT_ID']} bucket={os.environ['GCS_BUCKET_NAME']}")
