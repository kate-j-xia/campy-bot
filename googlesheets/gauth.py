import os

from google.oauth2 import service_account

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]

def authenticate():
    if os.path.exists("key.json"):
        return service_account.Credentials.from_service_account_file("key.json", scopes=SCOPES)
    return None
