from google.oauth2 import service_account
from google.cloud import bigquery

credentials = service_account.Credentials.from_service_account_file(
    "/Users/kennyprtm/Downloads/instant-binder-339918-922f5bfd8b91.json",
    scopes=["https://www.googleapis.com/auth/bigquery"]
)
client = bigquery.Client(credentials=credentials, project="bigquery-public-data")
