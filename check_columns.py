from google.cloud import bigquery
import os
from dotenv import load_dotenv
load_dotenv()

client = bigquery.Client(project=os.environ["GCP_PROJECT_ID"])

for table in ["player_stats", "drive_stats", "lineups"]:
    t = client.get_table(f"{os.environ['GCP_PROJECT_ID']}.nba_raw.{table}")
    print(f"\n=== {table} ===")
    print([f.name for f in t.schema])
