"""
One-Time YouTube OAuth Authorization Helper
Run this script once to generate token.json.
After token.json is created, all future runs are 100% headless and automatic.
"""
import os
import sys
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]
CLIENT_SECRETS_FILE = "client_secret.json"
TOKEN_FILE = "token.json"

def main():
    if not os.path.exists(CLIENT_SECRETS_FILE):
        print("=" * 60, flush=True)
        print("ERROR: client_secret.json not found!", flush=True)
        print("=" * 60, flush=True)
        sys.exit(1)

    print("=" * 60, flush=True)
    print("Launching YouTube Authorization Flow...", flush=True)
    print("Please log in with the Google account that manages your YouTube channel.", flush=True)
    print("=" * 60, flush=True)

    flow = InstalledAppFlow.from_client_secrets_file(
        CLIENT_SECRETS_FILE,
        SCOPES
    )

    # run_local_server opens the browser and starts a local listener
    creds = flow.run_local_server(
        port=0,
        authorization_prompt_message="Please visit this URL in your browser to authorize this application:\n{url}",
        success_message="Authorization complete! You may close this browser tab.",
        open_browser=True
    )

    with open(TOKEN_FILE, "w", encoding="utf-8") as token:
        token.write(creds.to_json())

    print("=" * 60, flush=True)
    print(f"SUCCESS! Authorized credentials saved to {TOKEN_FILE}", flush=True)
    print("You can now run main.py or schedule automated runs without logging in again.", flush=True)
    print("=" * 60, flush=True)

if __name__ == "__main__":
    main()
