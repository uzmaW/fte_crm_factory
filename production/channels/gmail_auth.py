"""
Gmail OAuth2 token generation script.
Run this once to authorize the app and generate credentials/gmail_token.json.

Usage:
    python -m production.channels.gmail_auth
"""
from __future__ import annotations

import os
import sys

from production.config import get_settings

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
]


def generate_token() -> None:
    settings = get_settings()
    creds_file = settings.gmail_credentials_file
    token_file = settings.gmail_token_file

    if not os.path.exists(creds_file):
        print(f"ERROR: credentials file not found at '{creds_file}'")
        print("Follow integrations/gmail_setup.md to download credentials.json")
        sys.exit(1)

    try:
        from google_auth_oauthlib.flow import InstalledAppFlow
        from google.auth.transport.requests import Request
        import pickle
    except ImportError:
        print("ERROR: Google auth libraries not installed.")
        print("Run: pip install google-api-python-client google-auth-oauthlib google-auth-httplib2")
        sys.exit(1)

    creds = None

    # Load existing token if available
    if os.path.exists(token_file):
        with open(token_file, "rb") as f:
            creds = pickle.load(f)

    # Refresh or re-authorize
    if creds and creds.valid:
        print(f"✓ Token already valid. Saved at: {token_file}")
        return

    if creds and creds.expired and creds.refresh_token:
        print("Refreshing expired token...")
        creds.refresh(Request())
    else:
        print("Opening browser for OAuth2 authorization...")
        flow = InstalledAppFlow.from_client_secrets_file(creds_file, SCOPES)
        creds = flow.run_local_server(port=0)

    # Save token
    os.makedirs(os.path.dirname(token_file), exist_ok=True)
    with open(token_file, "wb") as f:
        pickle.dump(creds, f)

    print(f"✓ Token saved to: {token_file}")
    print("You can now start the application.")


if __name__ == "__main__":
    generate_token()
