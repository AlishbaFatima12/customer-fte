"""Get Gmail OAuth refresh token."""

import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from google_auth_oauthlib.flow import InstalledAppFlow

# Gmail API scopes needed
SCOPES = [
    'https://www.googleapis.com/auth/gmail.readonly',
    'https://www.googleapis.com/auth/gmail.send',
    'https://www.googleapis.com/auth/gmail.modify',
]

# Your OAuth credentials
CLIENT_CONFIG = {
    "installed": {
        "client_id": "93511397967-hljg86cnprgj44222352a7gpho148bi6.apps.googleusercontent.com",
        "client_secret": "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",
        "redirect_uris": ["http://localhost:8085"],
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
    }
}

def main():
    print("=" * 60)
    print("Gmail OAuth Token Generator")
    print("=" * 60)
    print()
    print("A browser window will open. Sign in with your Google account")
    print("and authorize the app to access Gmail.")
    print()

    # Create flow
    flow = InstalledAppFlow.from_client_config(CLIENT_CONFIG, SCOPES)

    # Run local server to get authorization
    credentials = flow.run_local_server(port=8085)

    print()
    print("=" * 60)
    print("SUCCESS! Here is your refresh token:")
    print("=" * 60)
    print()
    print(f"GMAIL_REFRESH_TOKEN={credentials.refresh_token}")
    print()
    print("Add this to your .env file!")
    print("=" * 60)

if __name__ == "__main__":
    main()
