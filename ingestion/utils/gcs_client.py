import os
import json
import tempfile
from datetime import date
from google.cloud import storage, bigquery


def get_gcs_client():
    return storage.Client()


def get_bq_client():
    return bigquery.Client(project=os.environ["GCP_PROJECT_ID"])


def upload_df_to_gcs(df, endpoint_name: str, bucket_name: str = None) -> str:
    """Upload a DataFrame as JSON to GCS. Returns the GCS URI."""
    bucket_name = bucket_name or os.environ["GCS_BUCKET_NAME"]
    today = date.today().isoformat()
    blob_path = f"{endpoint_name}/{today}.json"

    records = df.to_dict(orient="records")
    payload = json.dumps(records, default=str)

    client = get_gcs_client()
    bucket = client.bucket(bucket_name)
    blob = bucket.blob(blob_path)
    blob.upload_from_string(payload, content_type="application/json")

    gcs_uri = f"gs://{bucket_name}/{blob_path}"
    print(f"Uploaded {len(records)} rows → {gcs_uri}")
    return gcs_uri


def load_gcs_to_bigquery(gcs_uri: str, table_id: str, dataset: str = None) -> None:
    """Load a JSON file from GCS into a BigQuery table (auto-detect schema, overwrite)."""
    dataset = dataset or os.environ["BQ_DATASET_RAW"]
    project = os.environ["GCP_PROJECT_ID"]
    full_table = f"{project}.{dataset}.{table_id}"

    client = get_bq_client()
    job_config = bigquery.LoadJobConfig(
        source_format=bigquery.SourceFormat.NEWLINE_DELIMITED_JSON,
        autodetect=True,
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    )

    # GCS JSON from to_dict is an array, not newline-delimited — convert inline
    # We re-download, explode array to NDJSON, and reload
    storage_client = get_gcs_client()
    bucket_name = gcs_uri.split("/")[2]
    blob_path = "/".join(gcs_uri.split("/")[3:])
    blob = storage_client.bucket(bucket_name).blob(blob_path)
    raw = json.loads(blob.download_as_text())

    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        for record in raw:
            f.write(json.dumps(record) + "\n")
        ndjson_path = f.name

    ndjson_uri = gcs_uri.replace(".json", "_ndjson.json")
    ndjson_blob_path = blob_path.replace(".json", "_ndjson.json")
    storage_client.bucket(bucket_name).blob(ndjson_blob_path).upload_from_filename(ndjson_path)
    os.unlink(ndjson_path)

    load_job = client.load_table_from_uri(ndjson_uri, full_table, job_config=job_config)
    load_job.result()
    print(f"Loaded → {full_table} ({client.get_table(full_table).num_rows} rows)")
